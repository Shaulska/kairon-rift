"""Export deterministic schemas from canonical models and verify generated drift."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/python"))
sys.path.insert(0, str(ROOT / "backend"))

from pydantic.json_schema import models_json_schema
from rift_contracts.models import CORE_CONTRACTS


def collection(models: dict, title: str) -> dict:
    _, schema = models_json_schema([(model, "validation") for model in models.values()], title=title)
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    # Reference the published roots so generators retain every declared entrypoint.
    schema["anyOf"] = [{"$ref": f"#/$defs/{name}"} for name in models]
    return schema


def outputs() -> dict[str, dict]:
    result = {"core.schema.json": collection(CORE_CONTRACTS, "RiftOracleCoreContract")}
    for name, model in CORE_CONTRACTS.items():
        schema = model.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        result[f"{name}.schema.json"] = schema
    http_source = ROOT / "backend/rift_oracle/http_models.py"
    if http_source.exists():
        from rift_oracle.http_models import HTTP_CONTRACTS
        result["http.schema.json"] = collection(HTTP_CONTRACTS, "RiftOracleHttpContract")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    directory = ROOT / "contracts/generated"
    directory.mkdir(parents=True, exist_ok=True)
    stale = []
    generated = outputs()
    for name, schema in generated.items():
        content = json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
        target = directory / name
        if args.check:
            if not target.exists() or target.read_text() != content:
                stale.append(name)
        else:
            target.write_text(content)
    if stale:
        print("Stale generated schemas: " + ", ".join(stale), file=sys.stderr)
        return 1
    print(f"{'Verified' if args.check else 'Generated'} {len(generated)} JSON schemas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
