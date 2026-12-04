"""Read the reviewed public patch fact as known at a cutoff. Run with python -m."""
from __future__ import annotations

import argparse
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re
from typing import Annotated, Literal

from pydantic import Field, ValidationError, model_validator

from rift_contracts.models import Contract, Digest, Identifier, NonNegativeNumber, Timestamp
from .adapters.riot_static import JSON_LIMIT, parse_json


RECEIPT_PATH = Path(__file__).resolve().parents[2] / "data_sources/riot_syndra_e_26_23_v1.json"
RECEIPT_SHA256 = "ae38bae50a80122aa56a516e8a6c892d2223d431c12494a26a6b3fb82748c648"


class PatchNotes(Contract):
    url: str
    content_id: Identifier
    revision: Identifier
    body_sha256: Digest
    published_at: Timestamp
    observed_at: Timestamp
    previous_rank_one_seconds: NonNegativeNumber
    current_rank_one_seconds: NonNegativeNumber


class SpellSnapshot(Contract):
    build: Identifier
    url: str
    sha256: Digest
    observed_at: Timestamp
    cooldown_seconds_by_rank: Annotated[list[NonNegativeNumber], Field(min_length=5, max_length=5)]


class PatchEvidence(Contract):
    evidence_id: Identifier
    available_at: Timestamp
    official_label: Identifier
    mode: Identifier
    tournament_id: None
    stage_id: None
    champion_id: Identifier
    champion_key: Identifier
    spell_id: Identifier
    notes: PatchNotes
    before: SpellSnapshot
    after: SpellSnapshot

    @model_validator(mode="after")
    def check_reviewed_sources(self):
        observed = [self.notes.published_at, self.notes.observed_at, self.before.observed_at, self.after.observed_at]
        if max(map(datetime.fromisoformat, observed)) > datetime.fromisoformat(self.available_at):
            raise ValueError("The crosswalk predates its sources.")
        if (self.before.cooldown_seconds_by_rank[0] != self.notes.previous_rank_one_seconds
                or self.after.cooldown_seconds_by_rank[0] != self.notes.current_rank_one_seconds):
            raise ValueError("The reviewed notes and snapshots disagree on the rank-one cooldown.")
        return self


class PatchQuery(Contract):
    cutoff: Timestamp
    official_label: Identifier | None
    source_build: Identifier | None
    mode: Identifier | None
    scope: Literal["PUBLIC_PATCH", "TOURNAMENT_STAGE"]
    tournament_id: Identifier | None = None
    stage_id: Identifier | None = None
    notes_revision: Identifier | None = None


class FictionalPlanCase(Contract):
    premise: str
    elapsed_seconds: int
    second_cast_ready_before: bool
    second_cast_ready_after: bool
    unaffected_alternative: str


class PatchLookup(Contract):
    context: PatchQuery
    status: Literal["VERIFIED", "PENDING"]
    reason: str | None = None
    evidence: PatchEvidence | None = None
    fictional_plan_case: FictionalPlanCase | None = None


def _read(path: Path) -> bytes:
    with path.open("rb") as source:
        data = source.read(JSON_LIMIT + 1)
    if len(data) > JSON_LIMIT:
        raise ValueError("The source exceeded its size limit.")
    return data


def _verify_files(evidence: PatchEvidence, notes: Path, before: Path, after: Path) -> None:
    # Riot's delivery HTML includes request-specific bytes. Hash the complete CMS patch body.
    scripts = re.findall(rb'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', _read(notes), re.DOTALL)
    script, = scripts
    page = parse_json(script)["props"]["pageProps"]["page"]
    article, = [blade for blade in page["blades"] if blade["type"] == "patchNotesRichText"]
    body = article["richText"]["body"].encode("utf-8")
    source = evidence.notes
    if (article["fragmentId"] != evidence.official_label or page["url"] != source.url
            or page["analytics"]["contentId"] != source.content_id or page["analytics"]["rev"] != source.revision
            or "sha256:" + sha256(body).hexdigest() != source.body_sha256):
        raise ValueError("The supplied notes differ from the reviewed article revision.")
    for path, snapshot in ((before, evidence.before), (after, evidence.after)):
        raw = _read(path)
        if "sha256:" + sha256(raw).hexdigest() != snapshot.sha256:
            raise ValueError("The supplied Data Dragon snapshot differs from the reviewed bytes.")
        edition = parse_json(raw)
        champion = edition["data"][evidence.champion_id]
        spell, = [entry for entry in champion["spells"] if entry["id"] == evidence.spell_id]
        if (edition["version"] != snapshot.build or champion["id"] != evidence.champion_id
                or champion["key"] != evidence.champion_key or spell["cooldown"] != snapshot.cooldown_seconds_by_rank):
            raise ValueError("The snapshot identity or cooldown differs from the reviewed projection.")


def lookup_patch(context: PatchQuery, *, source_files: tuple[Path, Path, Path] | None = None) -> PatchLookup:
    """Return only the recorded public mechanic. A competition needs its own assignment evidence."""
    try:
        raw = _read(RECEIPT_PATH)
        if sha256(raw).hexdigest() != RECEIPT_SHA256:
            raise ValueError("Unreviewed patch receipt.")
        evidence = PatchEvidence.model_validate_json(raw)
        if source_files is not None:
            _verify_files(evidence, *source_files)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return PatchLookup(context=context, status="PENDING", reason="SOURCE_UNVERIFIED")

    if datetime.fromisoformat(context.cutoff) < datetime.fromisoformat(evidence.available_at):
        reason = "NOT_AVAILABLE_AT_CUTOFF"
    elif context.official_label != evidence.official_label or context.source_build != evidence.after.build:
        reason = "PATCH_MAPPING_UNVERIFIED"
    elif context.mode != evidence.mode:
        reason = "MODE_UNVERIFIED"
    elif context.notes_revision is not None and context.notes_revision != evidence.notes.revision:
        reason = "NOTES_REVISION_UNVERIFIED"
    elif context.scope == "TOURNAMENT_STAGE" or context.tournament_id or context.stage_id:
        reason = "TOURNAMENT_STAGE_UNVERIFIED"
    else:
        elapsed = 16
        example = FictionalPlanCase(
            premise="Syndra cast rank-one E at time zero. Assume sufficient mana, zero ability haste, "
                    "no reset or other modifier, and a mid ward lasting through the decision.",
            elapsed_seconds=elapsed,
            second_cast_ready_before=elapsed >= evidence.before.cooldown_seconds_by_rank[0],
            second_cast_ready_after=elapsed >= evidence.after.cooldown_seconds_by_rank[0],
            unaffected_alternative="Keep mid vision through the existing ward and hold E.",
        )
        return PatchLookup(context=context, status="VERIFIED", evidence=evidence, fictional_plan_case=example)
    return PatchLookup(context=context, status="PENDING", reason=reason)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cutoff", required=True, help="Offset-qualified evidence cutoff.")
    parser.add_argument("--official-label")
    parser.add_argument("--source-build")
    parser.add_argument("--mode")
    parser.add_argument("--scope", choices=["PUBLIC_PATCH", "TOURNAMENT_STAGE"], required=True)
    parser.add_argument("--tournament-id")
    parser.add_argument("--stage-id")
    parser.add_argument("--notes-revision")
    parser.add_argument("--source-files", nargs=3, type=Path, metavar=("NOTES", "BEFORE", "AFTER"),
                        help="Also verify the supplied Riot HTML and two Data Dragon JSON files.")
    args = vars(parser.parse_args())
    source_files = args.pop("source_files")
    try:
        context = PatchQuery.model_validate(args)
    except ValidationError as exc:
        parser.error(str(exc))
    result = lookup_patch(context, source_files=tuple(source_files) if source_files else None)
    print(result.model_dump_json(indent=2))
    return 0 if result.status == "VERIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
