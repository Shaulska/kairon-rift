"""Bind the v3 protocol to the immutable v1/v2 evidence and exact early frame."""
from datetime import UTC, datetime
import json
import os
from pathlib import Path

import sys

# The pinned v2 registrar imports its sibling as a standalone script.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage01_remediation_register as v2

src = v2.src
RUN = src.PREFLIGHT / "kr-grid-01-v3"
PROTOCOL = src.ROOT / "docs/STAGE01B_PROTOCOL.md"
DRAFT = src.ROOT / "docs/audits/GRID_STAGE01_DRAFT_AGGREGATES.json"
DRAFT_HASH = "38d8d101f049850128c7c1cd6162afc43863a1680979bbf1da9dda440b481446"
HISTORY = {
    v2.V1 / "opened.json": "cb8098abd0d36d85b9837286f0fcfa9d4821f0e86165f10b3420b7bd2363b788",
    v2.PROTOCOL: v2.PROTOCOL_HASH,
    v2.RUN / "registration.json": "e1a99d13367eaae570932519db7d56836ea895317f8fbf18f21aaf090c941e7b",
    v2.RUN / "selection.json": "300da42a9e7118d86c98aaeef41d82c559c1b505e305d6b12afa7bf130375ebb",
    v2.RUN / "feasibility.json": "7f2d7245e85907a1db7e7739c2640469554f2e16c1999a3dd65b36b72def15e5",
    v2.RUN / "dragon-aggregates-r2.json": "6b0b312336bf76b8198339bf16defb9cbded2f01fb1e1f7feae47705183860e0",
    DRAFT: DRAFT_HASH,
}


def registration(date):
    v2.verify_v1()
    if any(src.digest(path) != sha for path, sha in HISTORY.items()):
        raise ValueError("HISTORICAL_RECEIPT_CHANGED")
    return {"study": "KR-GRID-01-v3", "registered_utc": date, "source": src.COMMIT, "seed": v2.SEED,
            "protocol": src.digest(PROTOCOL), "code": src.digest(Path(__file__)), "v1_freeze": v2.V1_FREEZE,
            "v2_registration": HISTORY[v2.RUN / "registration.json"], "selection": HISTORY[v2.RUN / "selection.json"]}


def verify_inputs():
    receipt = src.read(RUN / "registration.json")
    if (registration(receipt["registered_utc"]) != receipt
            or src.digest(RUN / "selection.json") != receipt["selection"]):
        raise ValueError("REGISTRATION_CHANGED")
    return src.read(RUN / "selection.json")


def register():
    os.umask(0o077)
    path = RUN / "registration.json"
    date = src.read(path)["registered_utc"] if path.exists() else datetime.now(UTC).isoformat()
    receipt = registration(date)
    RUN.mkdir(mode=0o700, exist_ok=True)
    v2.immutable_json(RUN / "selection.json", src.read(v2.RUN / "selection.json"))
    v2.immutable_json(path, receipt)
    verify_inputs()
    print(json.dumps({"registration": src.digest(path), "protocol": receipt["protocol"],
                      "selection": receipt["selection"]}))


if __name__ == "__main__":
    register()
