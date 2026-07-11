from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import parse_qs, urlparse

SENSITIVE_HEADERS = {"cookie", "authorization", "proxy-authorization", "set-cookie", "x-api-key"}


@dataclass
class ParameterProfile:
    name: str
    locations: list[str] = field(default_factory=list)
    observed_count: int = 0
    request_count: int = 0
    required_likelihood: float = 0.0
    inferred_types: list[str] = field(default_factory=list)
    sample_values: list[Any] = field(default_factory=list)


@dataclass
class EndpointIntelligence:
    endpoint_id: str
    host: str
    path: str
    category: str
    methods: list[str]
    calls: int
    success_rate: float
    stability_score: float
    stability_label: str
    schema_variants: int
    schema_stability: float
    first_seen_index: int | None
    source_file_count: int
    content_types: dict[str, int]
    status_codes: dict[str, int]
    request_headers_observed: list[str]
    cookies_observed: bool
    referer_observed: bool
    user_agent_observed: bool
    xhr_observed: bool
    latency_ms_p50: float | None
    latency_ms_p95: float | None
    response_bytes_median: int | None
    cache_ttl_seconds: int
    cadence: str
    session_policy: str
    retry_policy: str
    parameters: list[ParameterProfile]
    response_model_hint: str | None
    notes: list[str] = field(default_factory=list)


@dataclass
class IntelligenceReport:
    version: str
    registry_path: str
    generated_from_hars: int
    endpoints: list[EndpointIntelligence]
    summary: dict[str, Any]
    warnings: list[str]


def _infer_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    text = str(value).strip()
    if text.lower() in {"true", "false"}:
        return "boolean"
    try:
        int(text)
        return "integer"
    except Exception:
        pass
    try:
        float(text)
        return "number"
    except Exception:
        return "string"


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    if len(values) == 1:
        return round(values[0], 2)
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return round(values[lo], 2)
    return round(values[lo] + (values[hi] - values[lo]) * (pos - lo), 2)


def _cache_policy(category: str, path: str) -> tuple[int, str]:
    p = path.lower()
    if any(x in p for x in ("marketstatus", "live-analysis", "snapshot", "option-chain", "master-quote", "pre-open")):
        return (5 if "marketstatus" in p else 30), "live"
    if any(x in p for x in ("historical", "monthly", "reports", "zipem")):
        return (86400 if "historical" in p or "monthly" in p else 3600), "daily"
    if category in {"reports", "historical"}:
        return 3600, "daily"
    if category in {"reference", "metadata"}:
        return 86400, "reference"
    return 300, "periodic"


def _session_policy(cookies: bool, referer: bool) -> str:
    if cookies and referer:
        return "warm_session_with_referer"
    if cookies:
        return "warm_session"
    if referer:
        return "referer_recommended"
    return "standard_session"


def _retry_policy(success_rate: float, p95: float | None) -> str:
    if success_rate >= 0.98 and (p95 is None or p95 < 2000):
        return "3_attempts_exponential_backoff"
    if success_rate >= 0.90:
        return "4_attempts_refresh_session_on_401_403_429_5xx"
    return "5_attempts_circuit_breaker_and_session_refresh"


def _stability(success_rate: float, schema_stability: float, observations: int, status_variety: int) -> tuple[float, str]:
    confidence = min(1.0, math.log10(max(observations, 1) + 1) / 1.7)
    penalty = min(0.25, max(0, status_variety - 1) * 0.05)
    score = 100 * (0.55 * success_rate + 0.30 * schema_stability + 0.15 * confidence - penalty)
    score = round(max(0.0, min(100.0, score)), 1)
    if score >= 90:
        label = "stable"
    elif score >= 75:
        label = "generally_stable"
    elif score >= 55:
        label = "experimental"
    else:
        label = "fragile"
    return score, label


def _iter_har_entries(paths: Iterable[str | Path], warnings: list[str]):
    import zipfile

    for raw in paths:
        path = Path(raw)
        if not path.exists():
            warnings.append(f"Missing HAR input: {path}")
            continue
        if path.is_dir():
            for child in path.rglob("*.har"):
                yield from _read_har(child, warnings, str(child))
        elif path.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(path) as zf:
                    for name in zf.namelist():
                        if name.lower().endswith(".har"):
                            try:
                                payload = json.loads(zf.read(name))
                                for entry in payload.get("log", {}).get("entries", []):
                                    yield entry, f"{path}!{name}"
                            except Exception as exc:
                                warnings.append(f"Cannot parse {path}!{name}: {exc}")
            except Exception as exc:
                warnings.append(f"Cannot open ZIP {path}: {exc}")
        elif path.suffix.lower() == ".har":
            yield from _read_har(path, warnings, str(path))
        else:
            warnings.append(f"Unsupported input: {path}")


def _read_har(path: Path, warnings: list[str], source: str):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for entry in payload.get("log", {}).get("entries", []):
            yield entry, source
    except Exception as exc:
        warnings.append(f"Cannot parse HAR {path}: {exc}")


def _header_names(headers: list[dict[str, Any]]) -> set[str]:
    return {str(h.get("name", "")).lower() for h in headers if h.get("name")}


def _endpoint_key(url: str) -> tuple[str, str]:
    parsed = urlparse(url)
    return parsed.netloc.lower(), parsed.path


def build_intelligence(
    registry_path: str | Path,
    har_paths: Iterable[str | Path] = (),
    version: str = "1.5.0",
) -> IntelligenceReport:
    registry_path = Path(registry_path)
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    endpoints = registry.get("endpoints", registry if isinstance(registry, list) else [])
    warnings: list[str] = []

    runtime: dict[tuple[str, str], dict[str, Any]] = defaultdict(lambda: {
        "headers": Counter(), "latencies": [], "sizes": [], "requests": 0,
        "cookies": False, "referer": False, "ua": False, "xhr": False,
        "params": defaultdict(lambda: {"count": 0, "values": [], "types": Counter(), "locations": set()}),
        "sources": set(),
    })

    har_count = 0
    seen_sources = set()
    for entry, source in _iter_har_entries(har_paths, warnings):
        seen_sources.add(source)
        request = entry.get("request", {})
        url = request.get("url", "")
        host, path = _endpoint_key(url)
        if "nseindia.com" not in host or not path.startswith("/api/"):
            continue
        rec = runtime[(host, path)]
        rec["requests"] += 1
        rec["sources"].add(source)
        names = _header_names(request.get("headers", []))
        for name in names:
            rec["headers"][name] += 1
        rec["cookies"] |= "cookie" in names or bool(request.get("cookies"))
        rec["referer"] |= "referer" in names
        rec["ua"] |= "user-agent" in names
        rec["xhr"] |= "x-requested-with" in names
        t = entry.get("time")
        if isinstance(t, (int, float)) and t >= 0:
            rec["latencies"].append(float(t))
        size = entry.get("response", {}).get("content", {}).get("size")
        if isinstance(size, int) and size >= 0:
            rec["sizes"].append(size)
        parsed = urlparse(url)
        for name, values in parse_qs(parsed.query, keep_blank_values=True).items():
            p = rec["params"][name]
            p["count"] += 1
            p["locations"].add("query")
            for val in values[:5]:
                p["types"][_infer_scalar(val)] += 1
                if len(p["values"]) < 5 and val not in p["values"]:
                    p["values"].append(val)
        post = request.get("postData", {})
        for item in post.get("params", []) or []:
            name, val = item.get("name"), item.get("value")
            if name:
                p = rec["params"][name]
                p["count"] += 1
                p["locations"].add("body")
                p["types"][_infer_scalar(val)] += 1
                if len(p["values"]) < 5 and val not in p["values"]:
                    p["values"].append(val)
    har_count = len(seen_sources)

    result: list[EndpointIntelligence] = []
    for ep in endpoints:
        host, path = ep.get("host", "www.nseindia.com"), ep["path"]
        rec = runtime.get((host.lower(), path), {})
        calls = int(ep.get("calls", 0))
        statuses = {str(k): int(v) for k, v in ep.get("statuses", {}).items()}
        total_status = sum(statuses.values()) or calls or 1
        successes = sum(v for k, v in statuses.items() if 200 <= int(k) < 400)
        success_rate = round(successes / total_status, 4)
        variants = max(1, len(ep.get("response_shapes", [])))
        schema_stability = round(1.0 / variants, 4)
        stability_score, stability_label = _stability(success_rate, schema_stability, calls, len(statuses))
        ttl, cadence = _cache_policy(ep.get("category", "misc"), path)

        parameters: list[ParameterProfile] = []
        all_param_names = set()
        for p in ep.get("parameters", []):
            if isinstance(p, dict):
                all_param_names.add(p.get("name"))
            elif isinstance(p, str):
                all_param_names.add(p)
        all_param_names.update((rec.get("params") or {}).keys())
        for name in sorted(x for x in all_param_names if x):
            rp = (rec.get("params") or {}).get(name, {})
            observed = int(rp.get("count", 0))
            request_count = int(rec.get("requests", 0))
            types = sorted((rp.get("types") or {}).keys())
            if not types:
                types = ["string"]
            parameters.append(ParameterProfile(
                name=name,
                locations=sorted(rp.get("locations", [])) or ["query"],
                observed_count=observed,
                request_count=request_count,
                required_likelihood=round(observed / request_count, 4) if request_count else 0.0,
                inferred_types=types,
                sample_values=list(rp.get("values", []))[:5],
            ))

        headers = sorted(h for h in (rec.get("headers") or {}) if h not in SENSITIVE_HEADERS)
        cookies = bool(rec.get("cookies"))
        referer = bool(rec.get("referer"))
        p50 = _percentile(list(rec.get("latencies", [])), 0.50)
        p95 = _percentile(list(rec.get("latencies", [])), 0.95)
        sizes = list(rec.get("sizes", []))
        median_size = int(statistics.median(sizes)) if sizes else None
        module = path.rsplit("/", 1)[-1].replace("-", "_").replace("Status", "status").lower()
        model_hint = "".join(part.capitalize() for part in module.split("_")) + "Response"
        notes = list(ep.get("notes", []))
        if calls < 3:
            notes.append("Low observation count; treat inferred behavior as provisional.")
        if variants > 1:
            notes.append(f"Observed {variants} response schema variants.")
        if success_rate < 0.95:
            notes.append("Non-success responses observed; use stronger retry/session refresh policy.")

        result.append(EndpointIntelligence(
            endpoint_id=ep.get("endpoint_id") or hashlib.sha1(f"{host}{path}".encode()).hexdigest()[:12],
            host=host,
            path=path,
            category=ep.get("category", "misc"),
            methods=list(ep.get("methods", ["GET"])),
            calls=calls,
            success_rate=success_rate,
            stability_score=stability_score,
            stability_label=stability_label,
            schema_variants=variants,
            schema_stability=schema_stability,
            first_seen_index=ep.get("first_seen_index"),
            source_file_count=len(ep.get("source_files", [])),
            content_types={str(k): int(v) for k, v in ep.get("content_types", {}).items()},
            status_codes=statuses,
            request_headers_observed=headers,
            cookies_observed=cookies,
            referer_observed=referer,
            user_agent_observed=bool(rec.get("ua")),
            xhr_observed=bool(rec.get("xhr")),
            latency_ms_p50=p50,
            latency_ms_p95=p95,
            response_bytes_median=median_size,
            cache_ttl_seconds=ttl,
            cadence=cadence,
            session_policy=_session_policy(cookies, referer),
            retry_policy=_retry_policy(success_rate, p95),
            parameters=parameters,
            response_model_hint=model_hint,
            notes=notes,
        ))

    labels = Counter(e.stability_label for e in result)
    categories = Counter(e.category for e in result)
    summary = {
        "endpoint_count": len(result),
        "stable": labels.get("stable", 0),
        "generally_stable": labels.get("generally_stable", 0),
        "experimental": labels.get("experimental", 0),
        "fragile": labels.get("fragile", 0),
        "typed_model_hints": sum(bool(e.response_model_hint) for e in result),
        "cookie_observed": sum(e.cookies_observed for e in result),
        "referer_observed": sum(e.referer_observed for e in result),
        "categories": dict(sorted(categories.items())),
    }
    return IntelligenceReport(version, str(registry_path), har_count, result, summary, warnings)


def write_intelligence(report: IntelligenceReport, output_dir: str | Path) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "endpoint_intelligence.json"
    csv_path = output / "endpoint_intelligence.csv"
    md_path = output / "ENDPOINT_INTELLIGENCE.md"

    payload = asdict(report)
    json_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    fields = [
        "endpoint_id", "category", "path", "methods", "calls", "success_rate",
        "stability_score", "stability_label", "schema_variants", "cookies_observed",
        "referer_observed", "latency_ms_p50", "latency_ms_p95", "response_bytes_median",
        "cache_ttl_seconds", "cadence", "session_policy", "retry_policy", "response_model_hint",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for e in report.endpoints:
            row = asdict(e)
            row["methods"] = ";".join(e.methods)
            writer.writerow({k: row.get(k) for k in fields})

    lines = [
        "# NSE Endpoint Intelligence Report", "", f"Version: **{report.version}**", "",
        f"Endpoints profiled: **{report.summary['endpoint_count']}**", "",
        "## Stability summary", "",
        f"- Stable: {report.summary['stable']}",
        f"- Generally stable: {report.summary['generally_stable']}",
        f"- Experimental: {report.summary['experimental']}",
        f"- Fragile: {report.summary['fragile']}", "",
        "## Endpoint matrix", "",
        "| Category | Endpoint | Calls | Success | Stability | Cache | Session |", 
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for e in sorted(report.endpoints, key=lambda x: (x.category, x.path)):
        lines.append(
            f"| {e.category} | `{e.path}` | {e.calls} | {e.success_rate:.1%} | "
            f"{e.stability_score:.1f} ({e.stability_label}) | {e.cache_ttl_seconds}s | {e.session_policy} |"
        )
    if report.warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in report.warnings]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": str(json_path), "csv": str(csv_path), "markdown": str(md_path)}


def load_intelligence(path: str | Path) -> IntelligenceReport:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    eps = []
    for e in raw["endpoints"]:
        e["parameters"] = [ParameterProfile(**p) for p in e.get("parameters", [])]
        eps.append(EndpointIntelligence(**e))
    return IntelligenceReport(
        version=raw["version"], registry_path=raw["registry_path"],
        generated_from_hars=raw.get("generated_from_hars", 0), endpoints=eps,
        summary=raw.get("summary", {}), warnings=raw.get("warnings", []),
    )
