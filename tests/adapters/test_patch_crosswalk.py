"""A reviewed public change can be read only in its known patch context."""
import json
from hashlib import sha256
from pathlib import Path

import pytest


def lookup(**overrides):
    from rift_oracle.patch_crosswalk import PatchQuery, lookup_patch

    context = {
        "official_label": "26.23", "source_build": "16.23.1", "mode": "SUMMONERS_RIFT",
        "cutoff": "2026-12-04T00:16:55Z", "scope": "PUBLIC_PATCH",
    }
    return lookup_patch(PatchQuery(**{**context, **overrides}))


def test_public_change_joins_reviewed_notes_to_two_structured_builds():
    result = lookup(cutoff="2026-12-04T02:16:55+02:00")
    assert result.status == "VERIFIED"
    evidence = result.evidence
    assert evidence.champion_id == "Syndra" and evidence.spell_id == "SyndraE"
    assert (evidence.before.build, evidence.after.build) == ("16.22.1", "16.23.1")
    assert evidence.before.cooldown_seconds_by_rank == [15, 15, 15, 15, 15]
    assert evidence.after.cooldown_seconds_by_rank == [17, 16.5, 16, 15.5, 15]
    assert evidence.tournament_id is None and evidence.stage_id is None
    assert evidence.notes.revision == "pHSm8AweEFyFTPghG7f3NL"


def test_fictional_second_cast_respects_verified_rank_one_times():
    example = lookup().fictional_plan_case
    assert example.elapsed_seconds == 16
    assert example.second_cast_ready_before and not example.second_cast_ready_after
    assert "ward" in example.unaffected_alternative


@pytest.mark.parametrize(("changes", "reason"), [
    ({"cutoff": "2026-12-04T00:16:54.999999Z"}, "NOT_AVAILABLE_AT_CUTOFF"),
    ({"source_build": "16.22.1"}, "PATCH_MAPPING_UNVERIFIED"),
    ({"source_build": "16.23.2"}, "PATCH_MAPPING_UNVERIFIED"),
    ({"official_label": "16.23"}, "PATCH_MAPPING_UNVERIFIED"),
    ({"official_label": None}, "PATCH_MAPPING_UNVERIFIED"),
    ({"source_build": None}, "PATCH_MAPPING_UNVERIFIED"),
    ({"mode": "ARENA"}, "MODE_UNVERIFIED"),
    ({"mode": None}, "MODE_UNVERIFIED"),
    ({"notes_revision": "later-correction"}, "NOTES_REVISION_UNVERIFIED"),
    ({"scope": "TOURNAMENT_STAGE"}, "TOURNAMENT_STAGE_UNVERIFIED"),
    ({"tournament_id": "example", "stage_id": "final"}, "TOURNAMENT_STAGE_UNVERIFIED"),
])
def test_unverified_context_withholds_mechanics(changes, reason):
    result = lookup(**changes)
    assert (result.status, result.reason, result.evidence) == ("PENDING", reason, None)
    assert result.fictional_plan_case is None


def test_changed_source_or_receipt_cannot_supply_reviewed_values(tmp_path, monkeypatch):
    from rift_oracle import patch_crosswalk

    query = lookup().context
    changed = tmp_path / "changed"
    changed.write_text("unreviewed")
    for files in ((changed, changed, changed), (tmp_path / "missing", changed, changed)):
        result = patch_crosswalk.lookup_patch(query, source_files=files)
        assert result.reason == "SOURCE_UNVERIFIED" and result.evidence is None

    receipt = json.loads(Path(patch_crosswalk.RECEIPT_PATH).read_bytes())
    receipt["after"]["cooldown_seconds_by_rank"][0] = 12
    changed.write_text(json.dumps(receipt))
    monkeypatch.setattr(patch_crosswalk, "RECEIPT_PATH", changed)
    result = patch_crosswalk.lookup_patch(query)
    assert result.reason == "SOURCE_UNVERIFIED" and result.evidence is None


def test_reverification_checks_the_contents_of_all_three_versioned_sources(tmp_path, monkeypatch):
    from rift_oracle import patch_crosswalk

    query = lookup().context
    receipt = json.loads(patch_crosswalk.RECEIPT_PATH.read_bytes())
    notes = receipt["notes"]
    body = "Fictional test article for the typed join."
    notes["body_sha256"] = "sha256:" + sha256(body.encode()).hexdigest()
    page = {
        "url": notes["url"], "analytics": {"contentId": notes["content_id"], "rev": notes["revision"]},
        "blades": [{"type": "patchNotesRichText", "fragmentId": "26.23", "richText": {"body": body}}],
    }
    paths = [tmp_path / name for name in ("notes", "before", "after")]
    article_data = {"props": {"pageProps": {"page": page}}}
    paths[0].write_text('<script id="__NEXT_DATA__" type="application/json">' + json.dumps(article_data) + '</script>')
    for name, path in zip(("before", "after"), paths[1:], strict=True):
        snapshot = receipt[name]
        spell = {"id": "SyndraE", "cooldown": snapshot["cooldown_seconds_by_rank"]}
        champion = {"id": "Syndra", "key": "134", "spells": [spell]}
        path.write_text(json.dumps({"version": snapshot["build"], "data": {"Syndra": champion}}))
        snapshot["sha256"] = "sha256:" + sha256(path.read_bytes()).hexdigest()
    registry = tmp_path / "test-receipt"
    registry.write_text(json.dumps(receipt))
    monkeypatch.setattr(patch_crosswalk, "RECEIPT_PATH", registry)
    monkeypatch.setattr(patch_crosswalk, "RECEIPT_SHA256", sha256(registry.read_bytes()).hexdigest())
    assert patch_crosswalk.lookup_patch(query, source_files=tuple(paths)).status == "VERIFIED"
    for path in paths:
        original = path.read_bytes()
        path.write_bytes(original.replace(b"Fictional", b"Corrected") if path == paths[0] else original + b" ")
        result = patch_crosswalk.lookup_patch(query, source_files=tuple(paths))
        assert result.reason == "SOURCE_UNVERIFIED" and result.fictional_plan_case is None
        path.write_bytes(original)
