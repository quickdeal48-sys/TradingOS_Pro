"""HAR-based endpoint discovery for NSEDataSDK.

The discovery engine scans HAR files directly or inside ZIP archives, extracts
NSE API requests, deduplicates endpoint shapes, infers parameters and response
schemas, and writes machine-readable registries plus human-readable reports.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping
from urllib.parse import parse_qsl, urlparse

NSE_HOSTS = {"www.nseindia.com", "nseindia.com", "nsearchives.nseindia.com"}
API_PREFIXES = ("/api/",)
SENSITIVE_HEADERS = {"cookie", "authorization", "proxy-authorization", "set-cookie"}


@dataclass(slots=True)
class ParameterObservation:
    name: str
    locations: list[str] = field(default_factory=list)
    values: list[str] = field(default_factory=list)
    inferred_type: str = "string"
    required_in_samples: bool = False


@dataclass(slots=True)
class EndpointRecord:
    endpoint_id: str
    host: str
    path: str
    methods: list[str]
    category: str
    calls: int
    statuses: dict[str, int]
    content_types: dict[str, int]
    parameters: list[ParameterObservation]
    response_shapes: list[str]
    response_top_level_keys: list[str]
    sample_urls: list[str]
    source_files: list[str]
    first_seen_index: int
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DiscoverySummary:
    files_scanned: int
    har_files_scanned: int
    total_requests: int
    nse_requests: int
    api_requests: int
    endpoints: list[EndpointRecord]
    failures: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "files_scanned": self.files_scanned,
            "har_files_scanned": self.har_files_scanned,
            "total_requests": self.total_requests,
            "nse_requests": self.nse_requests,
            "api_requests": self.api_requests,
            "failures": self.failures,
            "endpoints": [asdict(endpoint) for endpoint in self.endpoints],
        }


class EndpointDiscoveryEngine:
    """Discover and document NSE endpoints from HAR files and ZIP archives."""

    def __init__(
        self,
        *,
        include_archive_urls: bool = False,
        max_sample_urls: int = 3,
        max_parameter_values: int = 8,
        max_response_bytes: int = 2_000_000,
    ) -> None:
        self.include_archive_urls = include_archive_urls
        self.max_sample_urls = max_sample_urls
        self.max_parameter_values = max_parameter_values
        self.max_response_bytes = max_response_bytes

    def scan(self, inputs: Iterable[str | Path]) -> DiscoverySummary:
        sources = [Path(item).expanduser() for item in inputs]
        aggregate: dict[tuple[str, str], dict[str, Any]] = {}
        failures: list[str] = []
        counters = Counter()
        sequence = 0

        for source in sources:
            counters["files_scanned"] += 1
            try:
                for label, har in self._iter_hars(source):
                    counters["har_files_scanned"] += 1
                    entries = har.get("log", {}).get("entries", [])
                    if not isinstance(entries, list):
                        failures.append(f"{label}: log.entries is not a list")
                        continue
                    for entry in entries:
                        sequence += 1
                        counters["total_requests"] += 1
                        request = entry.get("request") or {}
                        url = str(request.get("url") or "")
                        parsed = urlparse(url)
                        host = parsed.hostname or ""
                        if host not in NSE_HOSTS:
                            continue
                        counters["nse_requests"] += 1
                        is_api = parsed.path.startswith(API_PREFIXES)
                        if not is_api and not self.include_archive_urls:
                            continue
                        if is_api:
                            counters["api_requests"] += 1
                        key = (host, parsed.path)
                        bucket = aggregate.setdefault(
                            key,
                            self._new_bucket(host, parsed.path, sequence),
                        )
                        self._consume_entry(bucket, entry, label, url)
            except Exception as exc:  # robust batch processing
                failures.append(f"{source}: {type(exc).__name__}: {exc}")

        endpoints = [self._finalize_bucket(bucket) for bucket in aggregate.values()]
        endpoints.sort(key=lambda item: (item.category, item.path, item.host))
        return DiscoverySummary(
            files_scanned=counters["files_scanned"],
            har_files_scanned=counters["har_files_scanned"],
            total_requests=counters["total_requests"],
            nse_requests=counters["nse_requests"],
            api_requests=counters["api_requests"],
            endpoints=endpoints,
            failures=failures,
        )

    def write_outputs(self, summary: DiscoverySummary, output_dir: str | Path) -> dict[str, Path]:
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        paths = {
            "json": output / "endpoint_registry.json",
            "csv": output / "endpoint_registry.csv",
            "markdown": output / "ENDPOINT_DISCOVERY.md",
        }
        paths["json"].write_text(json.dumps(summary.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        self._write_csv(summary, paths["csv"])
        paths["markdown"].write_text(self._render_markdown(summary), encoding="utf-8")
        return paths

    @staticmethod
    def diff(old: DiscoverySummary | Mapping[str, Any], new: DiscoverySummary | Mapping[str, Any]) -> dict[str, Any]:
        old_data = old.to_dict() if isinstance(old, DiscoverySummary) else dict(old)
        new_data = new.to_dict() if isinstance(new, DiscoverySummary) else dict(new)
        old_map = {(row["host"], row["path"]): row for row in old_data.get("endpoints", [])}
        new_map = {(row["host"], row["path"]): row for row in new_data.get("endpoints", [])}
        added = sorted(new_map.keys() - old_map.keys())
        removed = sorted(old_map.keys() - new_map.keys())
        changed: list[dict[str, Any]] = []
        for key in sorted(old_map.keys() & new_map.keys()):
            before, after = old_map[key], new_map[key]
            deltas = {}
            for field_name in ("methods", "response_shapes", "response_top_level_keys", "parameters"):
                if before.get(field_name) != after.get(field_name):
                    deltas[field_name] = {"before": before.get(field_name), "after": after.get(field_name)}
            if deltas:
                changed.append({"host": key[0], "path": key[1], "changes": deltas})
        return {
            "added": [{"host": host, "path": path} for host, path in added],
            "removed": [{"host": host, "path": path} for host, path in removed],
            "changed": changed,
        }

    def _iter_hars(self, source: Path) -> Iterator[tuple[str, dict[str, Any]]]:
        if not source.exists():
            raise FileNotFoundError(source)
        if source.is_dir():
            for child in sorted(source.rglob("*")):
                if child.is_file() and child.suffix.lower() in {".har", ".zip"}:
                    yield from self._iter_hars(child)
            return
        if source.suffix.lower() == ".har":
            yield str(source), json.loads(source.read_text(encoding="utf-8-sig"))
            return
        if source.suffix.lower() == ".zip":
            with zipfile.ZipFile(source) as archive:
                for member in sorted(archive.namelist()):
                    if not member.lower().endswith(".har"):
                        continue
                    raw = archive.read(member)
                    yield f"{source}!{member}", json.loads(raw.decode("utf-8-sig"))
            return
        raise ValueError(f"Unsupported input: {source}")

    @staticmethod
    def _new_bucket(host: str, path: str, sequence: int) -> dict[str, Any]:
        return {
            "host": host,
            "path": path,
            "methods": Counter(),
            "statuses": Counter(),
            "content_types": Counter(),
            "params": defaultdict(lambda: {"locations": Counter(), "values": Counter(), "present": 0}),
            "response_shapes": Counter(),
            "response_keys": Counter(),
            "sample_urls": [],
            "sources": Counter(),
            "calls": 0,
            "first_seen_index": sequence,
            "notes": set(),
        }

    def _consume_entry(self, bucket: dict[str, Any], entry: Mapping[str, Any], source: str, url: str) -> None:
        request = entry.get("request") or {}
        response = entry.get("response") or {}
        bucket["calls"] += 1
        bucket["methods"][str(request.get("method") or "GET").upper()] += 1
        bucket["statuses"][str(response.get("status") or 0)] += 1
        bucket["sources"][source] += 1
        if url not in bucket["sample_urls"] and len(bucket["sample_urls"]) < self.max_sample_urls:
            bucket["sample_urls"].append(self._redact_url(url))

        headers = {str(item.get("name", "")).lower(): str(item.get("value", "")) for item in response.get("headers", [])}
        content_type = headers.get("content-type", "unknown").split(";", 1)[0].strip().lower() or "unknown"
        bucket["content_types"][content_type] += 1

        parsed = urlparse(url)
        for name, value in parse_qsl(parsed.query, keep_blank_values=True):
            self._observe_param(bucket, name, value, "query")
        post_data = request.get("postData") or {}
        for item in post_data.get("params", []) or []:
            self._observe_param(bucket, str(item.get("name", "")), str(item.get("value", "")), "body")
        mime = str(post_data.get("mimeType") or "").lower()
        body_text = post_data.get("text")
        if body_text and "json" in mime:
            try:
                body_obj = json.loads(body_text)
                if isinstance(body_obj, dict):
                    for name, value in body_obj.items():
                        self._observe_param(bucket, str(name), self._safe_value(value), "json_body")
            except json.JSONDecodeError:
                bucket["notes"].add("Observed malformed JSON request body")

        content = response.get("content") or {}
        raw_text = content.get("text")
        if not raw_text:
            return
        if content.get("encoding") == "base64":
            try:
                raw_bytes = base64.b64decode(raw_text)
                if len(raw_bytes) > self.max_response_bytes:
                    bucket["notes"].add("Large response skipped during schema inference")
                    return
                raw_text = raw_bytes.decode("utf-8", errors="replace")
            except Exception:
                bucket["notes"].add("Base64 response could not be decoded")
                return
        elif len(raw_text.encode("utf-8", errors="ignore")) > self.max_response_bytes:
            bucket["notes"].add("Large response skipped during schema inference")
            return

        if "json" in content_type or raw_text.lstrip().startswith(("{", "[")):
            try:
                payload = json.loads(raw_text)
                shape = self._shape(payload)
                bucket["response_shapes"][shape] += 1
                if isinstance(payload, dict):
                    for key in payload.keys():
                        bucket["response_keys"][str(key)] += 1
            except json.JSONDecodeError:
                bucket["notes"].add("JSON-like response could not be parsed")
        else:
            bucket["response_shapes"][self._non_json_shape(content_type)] += 1

    def _observe_param(self, bucket: dict[str, Any], name: str, value: str, location: str) -> None:
        if not name or name.lower() in SENSITIVE_HEADERS:
            return
        info = bucket["params"][name]
        info["locations"][location] += 1
        info["present"] += 1
        if len(info["values"]) < self.max_parameter_values:
            info["values"][self._truncate(value, 160)] += 1

    def _finalize_bucket(self, bucket: dict[str, Any]) -> EndpointRecord:
        params: list[ParameterObservation] = []
        for name, info in sorted(bucket["params"].items()):
            values = list(info["values"].keys())[: self.max_parameter_values]
            params.append(
                ParameterObservation(
                    name=name,
                    locations=sorted(info["locations"]),
                    values=values,
                    inferred_type=self._infer_type(values),
                    required_in_samples=info["present"] == bucket["calls"],
                )
            )
        host, path = bucket["host"], bucket["path"]
        endpoint_id = hashlib.sha1(f"{host}{path}".encode()).hexdigest()[:12]
        return EndpointRecord(
            endpoint_id=endpoint_id,
            host=host,
            path=path,
            methods=sorted(bucket["methods"]),
            category=self._classify(path, host),
            calls=bucket["calls"],
            statuses=dict(sorted(bucket["statuses"].items())),
            content_types=dict(sorted(bucket["content_types"].items())),
            parameters=params,
            response_shapes=[item for item, _ in bucket["response_shapes"].most_common()],
            response_top_level_keys=[item for item, _ in bucket["response_keys"].most_common()],
            sample_urls=bucket["sample_urls"],
            source_files=sorted(bucket["sources"]),
            first_seen_index=bucket["first_seen_index"],
            notes=sorted(bucket["notes"]),
        )

    @staticmethod
    def _classify(path: str, host: str) -> str:
        low = path.lower()
        if host == "nsearchives.nseindia.com":
            return "archive"
        rules = [
            ("option", ("option-chain", "fo/derivatives", "focpv")),
            ("reports", ("reports", "zipem", "daily-reports", "monthly-reports")),
            ("historical", ("historical", "history", "monthly-sett")),
            ("analysis", ("live-analysis", "snapshot")),
            ("preopen", ("pre-open", "preopen")),
            ("derivatives", ("derivatives", "commodity-futures", "currency-derivatives", "irf")),
            ("market", ("marketstatus", "master-quote", "allmarketstatus", "refrates")),
            ("reference", ("symbols", "contract-info", "notes", "notification", "regulatory")),
        ]
        for category, needles in rules:
            if any(needle in low for needle in needles):
                return category
        return "other"

    @classmethod
    def _shape(cls, value: Any, depth: int = 0) -> str:
        if depth >= 3:
            return type(value).__name__
        if isinstance(value, dict):
            pairs = [f"{key}:{cls._shape(val, depth + 1)}" for key, val in sorted(value.items())[:20]]
            suffix = ",…" if len(value) > 20 else ""
            return "{" + ",".join(pairs) + suffix + "}"
        if isinstance(value, list):
            if not value:
                return "[]"
            shapes = []
            for item in value[:5]:
                shape = cls._shape(item, depth + 1)
                if shape not in shapes:
                    shapes.append(shape)
            return "[" + "|".join(shapes) + "]"
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "bool"
        if isinstance(value, int):
            return "int"
        if isinstance(value, float):
            return "float"
        return "string"

    @staticmethod
    def _non_json_shape(content_type: str) -> str:
        if "zip" in content_type:
            return "binary:zip"
        if "csv" in content_type:
            return "text:csv"
        if "pdf" in content_type:
            return "binary:pdf"
        return f"content:{content_type}"

    @staticmethod
    def _infer_type(values: list[str]) -> str:
        if not values:
            return "unknown"
        if all(re.fullmatch(r"-?\d+", value or "") for value in values):
            return "integer"
        if all(re.fullmatch(r"-?(?:\d+\.\d+|\d+)", value or "") for value in values):
            return "number"
        if all(value.lower() in {"true", "false"} for value in values):
            return "boolean"
        date_patterns = [r"\d{2}-\d{2}-\d{4}", r"\d{2}-[A-Za-z]{3}-\d{4}", r"\d{4}-\d{2}-\d{2}"]
        if all(any(re.fullmatch(pattern, value) for pattern in date_patterns) for value in values):
            return "date"
        return "string"

    @staticmethod
    def _redact_url(url: str) -> str:
        parsed = urlparse(url)
        safe_pairs = []
        for name, value in parse_qsl(parsed.query, keep_blank_values=True):
            if name.lower() in {"token", "authorization", "cookie", "apikey", "api_key"}:
                value = "<redacted>"
            safe_pairs.append((name, value))
        query = "&".join(f"{name}={value}" for name, value in safe_pairs)
        return parsed._replace(query=query).geturl()

    @staticmethod
    def _safe_value(value: Any) -> str:
        if isinstance(value, (dict, list)):
            return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        return str(value)

    @staticmethod
    def _truncate(value: str, limit: int) -> str:
        return value if len(value) <= limit else value[: limit - 1] + "…"

    @staticmethod
    def _write_csv(summary: DiscoverySummary, path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "endpoint_id", "category", "host", "path", "methods", "calls",
                    "statuses", "content_types", "parameters", "response_top_level_keys",
                    "response_shapes", "source_files",
                ],
            )
            writer.writeheader()
            for endpoint in summary.endpoints:
                writer.writerow({
                    "endpoint_id": endpoint.endpoint_id,
                    "category": endpoint.category,
                    "host": endpoint.host,
                    "path": endpoint.path,
                    "methods": ",".join(endpoint.methods),
                    "calls": endpoint.calls,
                    "statuses": json.dumps(endpoint.statuses, separators=(",", ":")),
                    "content_types": json.dumps(endpoint.content_types, separators=(",", ":")),
                    "parameters": ",".join(param.name for param in endpoint.parameters),
                    "response_top_level_keys": ",".join(endpoint.response_top_level_keys),
                    "response_shapes": " | ".join(endpoint.response_shapes),
                    "source_files": " | ".join(endpoint.source_files),
                })

    @staticmethod
    def _render_markdown(summary: DiscoverySummary) -> str:
        categories = Counter(endpoint.category for endpoint in summary.endpoints)
        lines = [
            "# NSE Endpoint Discovery Report",
            "",
            f"- Input files: **{summary.files_scanned}**",
            f"- HAR files: **{summary.har_files_scanned}**",
            f"- Total requests: **{summary.total_requests}**",
            f"- NSE requests: **{summary.nse_requests}**",
            f"- NSE API requests: **{summary.api_requests}**",
            f"- Unique endpoints: **{len(summary.endpoints)}**",
            "",
            "## Categories",
            "",
        ]
        for category, count in sorted(categories.items()):
            lines.append(f"- `{category}`: {count}")
        lines.extend(["", "## Endpoint registry", "", "| Category | Method | Path | Calls | Status | Parameters |", "|---|---|---|---:|---|---|"])
        for endpoint in summary.endpoints:
            params = ", ".join(param.name for param in endpoint.parameters) or "—"
            statuses = ", ".join(f"{code}:{count}" for code, count in endpoint.statuses.items())
            lines.append(
                f"| {endpoint.category} | {','.join(endpoint.methods)} | `{endpoint.path}` | {endpoint.calls} | {statuses} | {params} |"
            )
        if summary.failures:
            lines.extend(["", "## Scan failures", ""])
            lines.extend(f"- {failure}" for failure in summary.failures)
        lines.append("")
        return "\n".join(lines)


def load_registry(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
