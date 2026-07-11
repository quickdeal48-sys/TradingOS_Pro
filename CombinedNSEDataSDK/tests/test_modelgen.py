from nsedatasdk.modelgen import generate_pydantic_module, infer_many, schema_diff


def test_merge_optional_nullable_and_numeric():
    schema = infer_many([
        {"id": 1, "name": "A", "value": 12},
        {"id": 2, "value": 12.5, "extra": None},
    ])
    assert schema.properties["name"].optional is True
    assert schema.properties["extra"].nullable is True
    assert schema.properties["value"].kinds == {"integer", "number"}


def test_array_object_merging():
    schema = infer_many([[{"id": 1}, {"name": "Alice"}]])
    assert schema.items is not None
    assert schema.items.properties["id"].optional is True
    assert schema.items.properties["name"].optional is True


def test_generate_pydantic_module_compiles():
    schema = infer_many([{"marketState": [{"market": "Capital Market", "last": 100.5}]}])
    code = generate_pydantic_module(schema, "MarketStatusResponse")
    compile(code, "<generated>", "exec")
    assert "class MarketStatusResponse" in code


def test_schema_diff_detects_add_remove_type():
    old = infer_many([{"a": 1, "b": "x"}])
    new = infer_many([{"a": 1.5, "c": True}])
    changes = schema_diff(old, new)
    kinds = {(c["path"], c["change"]) for c in changes}
    assert ("$.a", "types") in kinds
    assert ("$.b", "removed") in kinds
    assert ("$.c", "added") in kinds
