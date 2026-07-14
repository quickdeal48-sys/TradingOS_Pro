from __future__ import annotations

import base64
import json
import keyword
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?$")
NSE_DATE_RE = re.compile(r"^\d{2}-[A-Za-z]{3}-\d{4}(?: \d{2}:\d{2}(?::\d{2})?)?$")


def snake_case(name: str) -> str:
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    name = re.sub(r"[^0-9A-Za-z]+", "_", name).strip("_").lower()
    if not name:
        name = "field"
    if name[0].isdigit():
        name = f"field_{name}"
    if keyword.iskeyword(name):
        name += "_"
    return name


def pascal_case(name: str) -> str:
    parts = [p for p in re.split(r"[^0-9A-Za-z]+", name) if p]
    if not parts:
        return "Model"
    out = "".join(p[:1].upper() + p[1:] for p in parts)
    if out[0].isdigit():
        out = "Model" + out
    return out


@dataclass
class SchemaNode:
    kinds: set[str] = field(default_factory=set)
    nullable: bool = False
    optional: bool = False
    properties: dict[str, "SchemaNode"] = field(default_factory=dict)
    items: "SchemaNode | None" = None
    examples: list[Any] = field(default_factory=list)

    def add_example(self, value: Any, limit: int = 3) -> None:
        if len(self.examples) >= limit:
            return
        try:
            if value not in self.examples:
                self.examples.append(value)
        except Exception:
            pass

    def to_dict(self) -> dict[str, Any]:
        return {
            "kinds": sorted(self.kinds),
            "nullable": self.nullable,
            "optional": self.optional,
            "properties": {k: v.to_dict() for k, v in sorted(self.properties.items())},
            "items": self.items.to_dict() if self.items else None,
            "examples": self.examples,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SchemaNode":
        node = cls(
            kinds=set(data.get("kinds", [])),
            nullable=bool(data.get("nullable", False)),
            optional=bool(data.get("optional", False)),
            examples=list(data.get("examples", [])),
        )
        node.properties = {k: cls.from_dict(v) for k, v in data.get("properties", {}).items()}
        if data.get("items"):
            node.items = cls.from_dict(data["items"])
        return node


def _string_kind(value: str) -> str:
    if ISO_DATETIME_RE.match(value) or (NSE_DATE_RE.match(value) and " " in value):
        return "datetime"
    if ISO_DATE_RE.match(value) or NSE_DATE_RE.match(value):
        return "date"
    return "string"


def infer_schema(value: Any) -> SchemaNode:
    node = SchemaNode()
    if value is None:
        node.nullable = True
        node.kinds.add("null")
        return node
    if isinstance(value, bool):
        node.kinds.add("boolean")
    elif isinstance(value, int) and not isinstance(value, bool):
        node.kinds.add("integer")
    elif isinstance(value, float):
        node.kinds.add("number")
    elif isinstance(value, str):
        node.kinds.add(_string_kind(value))
    elif isinstance(value, dict):
        node.kinds.add("object")
        for key, child in value.items():
            node.properties[key] = infer_schema(child)
    elif isinstance(value, list):
        node.kinds.add("array")
        if value:
            merged = infer_schema(value[0])
            for item in value[1:]:
                merged = merge_schema(merged, infer_schema(item))
            node.items = merged
        else:
            node.items = SchemaNode(kinds={"any"})
    else:
        node.kinds.add("any")
    node.add_example(value)
    return node


def merge_schema(a: SchemaNode, b: SchemaNode) -> SchemaNode:
    out = SchemaNode(
        kinds=set(a.kinds) | set(b.kinds),
        nullable=a.nullable or b.nullable,
        optional=a.optional or b.optional,
        examples=list(a.examples),
    )
    for example in b.examples:
        out.add_example(example)

    all_keys = set(a.properties) | set(b.properties)
    for key in all_keys:
        if key in a.properties and key in b.properties:
            out.properties[key] = merge_schema(a.properties[key], b.properties[key])
        elif key in a.properties:
            child = SchemaNode.from_dict(a.properties[key].to_dict())
            child.optional = True
            out.properties[key] = child
        else:
            child = SchemaNode.from_dict(b.properties[key].to_dict())
            child.optional = True
            out.properties[key] = child

    if a.items and b.items:
        out.items = merge_schema(a.items, b.items)
    elif a.items:
        out.items = SchemaNode.from_dict(a.items.to_dict())
    elif b.items:
        out.items = SchemaNode.from_dict(b.items.to_dict())
    return out


def infer_many(values: Iterable[Any]) -> SchemaNode:
    iterator = iter(values)
    try:
        schema = infer_schema(next(iterator))
    except StopIteration:
        return SchemaNode(kinds={"any"})
    for value in iterator:
        schema = merge_schema(schema, infer_schema(value))
    return schema


def endpoint_model_name(path: str) -> str:
    tail = path.rstrip("/").split("/")[-1] or "response"
    tail = re.sub(r"^(live-|historicalOR-)", "", tail)
    return pascal_case(tail) + "Response"


def _pydantic_type(node: SchemaNode, nested_name: str, models: list[str], seen: set[str]) -> str:
    kinds = set(node.kinds) - {"null"}
    if "integer" in kinds and "number" in kinds:
        kinds.discard("integer")
    if len(kinds) > 1:
        primitive = {
            "integer": "int", "number": "float", "boolean": "bool", "string": "str",
            "date": "date", "datetime": "datetime", "any": "Any"
        }
        values = [primitive.get(k, "Any") for k in sorted(kinds) if k not in {"object", "array"}]
        if "object" in kinds:
            values.append("dict[str, Any]")
        if "array" in kinds:
            values.append("list[Any]")
        typ = " | ".join(dict.fromkeys(values)) or "Any"
    elif "object" in kinds:
        class_name = nested_name
        if class_name not in seen:
            seen.add(class_name)
            fields = []
            validators = []

            for raw_key, child in node.properties.items():
                field_name = snake_case(raw_key)
                child_name = class_name + pascal_case(raw_key)
                child_type = _pydantic_type(child, child_name, models, seen)


                base_type = child_type.replace(" | None", "")


                if "datetime" in base_type:
                    validators.append(
                        (
                            field_name,
                            "parse_nse_datetime",
                        )
                    )
                elif "date" in base_type:
                    validators.append(
                        (
                            field_name,
                            "parse_nse_date",
                        )
                    )

                nullable = child.nullable or child.optional
                annotation = f"{child_type} | None" if nullable and "None" not in child_type else child_type
                default = " = None" if nullable else ""
                alias = f", alias={raw_key!r}" if field_name != raw_key else ""
                fields.append(f"    {field_name}: {annotation} = Field({default[3:] if default else '...'}{alias})")
            body = "\n".join(fields) if fields else "    pass"

            if validators:
                body += "\n\n"

                for field_name, parser_name in validators:
                    body += (
                        f"    @field_validator({field_name!r}, mode='before')\n"
                        f"    @classmethod\n"
                        f"    def _parse_{field_name}(cls, v):\n"
                        f"        return {parser_name}(v)\n\n"
                    )

            models.append(f"class {class_name}(BaseModel):\n    model_config = ConfigDict(populate_by_name=True, extra='allow')\n{body}\n")
        typ = class_name
    elif "array" in kinds:
        child = node.items or SchemaNode(kinds={"any"})
        typ = f"list[{_pydantic_type(child, nested_name + 'Item', models, seen)}]"
    elif "integer" in kinds:
        typ = "int"
    elif "number" in kinds:
        typ = "float"
    elif "boolean" in kinds:
        typ = "bool"
    elif "date" in kinds:
        typ = "date"
    elif "datetime" in kinds:
        typ = "datetime"
    elif "string" in kinds:
        typ = "str"
    else:
        typ = "Any"
    return typ


def generate_pydantic_module(schema: SchemaNode, root_name: str, module_doc: str = "Generated response models.") -> str:
    models: list[str] = []
    seen: set[str] = set()
    root_type = _pydantic_type(schema, root_name, models, seen)
    if root_type != root_name:
        models.append(
            f"class {root_name}(RootModel[{root_type}]):\n    root: {root_type}\n"
        )
    header = (
        "from __future__ import annotations\n\n"
        "from datetime import date, datetime\n"
        "from typing import Any\n\n"
        "from pydantic import BaseModel, ConfigDict, Field, RootModel, field_validator\n"
        "from nsedatasdk.utils.datetime_parser import (\n"
        "    parse_nse_date,\n"
        "    parse_nse_datetime,\n"
        ")\n\n"
        f"\"\"\"{module_doc}\"\"\"\n\n"
    )

    # Child classes must appear before parents that reference them.
    return header + "\n\n".join(reversed(models)) + "\n"


def schema_diff(old: SchemaNode, new: SchemaNode, path: str = "$") -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    if old.kinds != new.kinds:
        changes.append({"path": path, "change": "types", "old": sorted(old.kinds), "new": sorted(new.kinds)})
    if old.nullable != new.nullable:
        changes.append({"path": path, "change": "nullable", "old": old.nullable, "new": new.nullable})
    old_keys, new_keys = set(old.properties), set(new.properties)
    for key in sorted(new_keys - old_keys):
        changes.append({"path": f"{path}.{key}", "change": "added"})
    for key in sorted(old_keys - new_keys):
        changes.append({"path": f"{path}.{key}", "change": "removed"})
    for key in sorted(old_keys & new_keys):
        changes.extend(schema_diff(old.properties[key], new.properties[key], f"{path}.{key}"))
    if old.items and new.items:
        changes.extend(schema_diff(old.items, new.items, f"{path}[]"))
    elif bool(old.items) != bool(new.items):
        changes.append({"path": f"{path}[]", "change": "array_items"})
    return changes


def decode_har_response(content: dict[str, Any]) -> Any | None:
    text = content.get("text")
    if not isinstance(text, str):
        return None
    if content.get("encoding") == "base64":
        try:
            text = base64.b64decode(text).decode("utf-8", errors="replace")
        except Exception:
            return None
    mime = str(content.get("mimeType", "")).lower()
    if "json" not in mime and not text.lstrip().startswith(("{", "[")):
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_schema(schema: SchemaNode, path: str | Path, *, metadata: dict[str, Any] | None = None) -> None:
    payload = {
        "schema_version": 1,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "metadata": metadata or {},
        "schema": schema.to_dict(),
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
