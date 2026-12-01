"""Fictional sample and replacement reader: no official GRID source records."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from rift_oracle.adapters.grid.envelopes import StagedEnvelope, freeze_json
from scripts import check_grid_reconstruction as gate


COMMIT = 'a' * 40
SERIES = '1234567'
FILENAME = f'lol/events_{SERIES}_grid.jsonl.zst'
LICENCE = b'FICTIONAL license stub only\n'
ARCHIVE = b'fictional compressed placeholder, not GRID data'


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fixture(tmp_path: Path) -> tuple[Path, Path]:
    source = tmp_path / 'outside-the-project'
    (source / 'lol').mkdir(parents=True)
    (source / 'LICENSE.md').write_bytes(LICENCE)
    (source / FILENAME).write_bytes(ARCHIVE)
    manifest = {
        'repository': gate.SOURCE_REPO, 'source_commit': COMMIT,
        'selection': {'series_ids': [SERIES]},
        'files': [
            {'path': 'LICENSE.md', 'bytes': len(LICENCE), 'sha256': digest(LICENCE)},
            {'path': FILENAME, 'bytes': len(ARCHIVE), 'sha256': digest(ARCHIVE)},
        ],
    }
    manifest_path = tmp_path / 'fictional-manifest.json'
    manifest_path.write_text(json.dumps(manifest))
    return source, manifest_path


def test_signed_selection_checks_paths_and_license(tmp_path):
    source, manifest = fixture(tmp_path)
    revision, selected = gate.load_selection(manifest)
    assert revision == COMMIT
    assert selected[FILENAME]['bytes'] == len(ARCHIVE)
    assert gate.verify_file(source, FILENAME, selected[FILENAME]).read_bytes() == ARCHIVE
    assert gate.verify_file(source, 'LICENSE.md', selected['LICENSE.md']).read_bytes() == LICENCE


def test_duplicate_manifest_key_is_rejected(tmp_path):
    _, manifest = fixture(tmp_path)
    manifest.write_text('{"repository":"a","repository":"b"}')
    with pytest.raises(gate.VerificationError, match='INVALID_MANIFEST'):
        gate.load_selection(manifest)


def test_duplicate_manifest_path_and_missing_license_are_rejected(tmp_path):
    _, manifest_path = fixture(tmp_path)
    document = json.loads(manifest_path.read_text())
    document['files'].append(document['files'][1])
    manifest_path.write_text(json.dumps(document))
    with pytest.raises(gate.VerificationError, match='INVALID_MANIFEST'):
        gate.load_selection(manifest_path)
    document['files'] = [document['files'][1]]
    manifest_path.write_text(json.dumps(document))
    with pytest.raises(gate.VerificationError, match='MANIFEST_SELECTION_INCOMPLETE'):
        gate.load_selection(manifest_path)


def test_malformed_manifests_and_injected_paths_are_rejected(tmp_path):
    _, manifest = fixture(tmp_path)
    doc = json.loads(manifest.read_text())
    doc['selection']['series_ids'] = ['../escape']
    manifest.write_text(json.dumps(doc))
    with pytest.raises(gate.VerificationError, match='INVALID_MANIFEST'):
        gate.load_selection(manifest)
    doc['selection']['series_ids'] = [SERIES]
    doc['files'][0]['path'] = []
    manifest.write_text(json.dumps(doc))
    with pytest.raises(gate.VerificationError, match='INVALID_MANIFEST'):
        gate.load_selection(manifest)


def test_file_hash_tampering_is_detected(tmp_path):
    source, manifest = fixture(tmp_path)
    _, selection = gate.load_selection(manifest)
    target = source / FILENAME
    target.write_bytes(b'x' * len(ARCHIVE))
    with pytest.raises(gate.VerificationError, match='SOURCE_SHA256_MISMATCH'):
        gate.verify_file(source, FILENAME, selection[FILENAME])
    target.write_bytes(b'x')
    with pytest.raises(gate.VerificationError, match='SOURCE_SIZE_MISMATCH'):
        gate.verify_file(source, FILENAME, selection[FILENAME])


def test_symlinks_and_project_overlap_are_refused(tmp_path):
    source, manifest = fixture(tmp_path)
    _, selected = gate.load_selection(manifest)
    (source / FILENAME).unlink()
    (source / FILENAME).symlink_to(source / 'LICENSE.md')
    with pytest.raises(gate.VerificationError, match='SOURCE_SYMLINK_NOT_ALLOWED'):
        gate.verify_file(source, FILENAME, selected[FILENAME])
    with pytest.raises(gate.VerificationError, match='SOURCE_DIRECTORY_OVERLAPS_PROJECT'):
        gate.external_source(tmp_path, tmp_path)


def test_aggregate_never_contains_raw_game_player_or_item_ids():
    class Reducer:
        source_complete = True
        def segments(self):
            return [{
                'observed_state': {'valid': True, 'games': [{'id': 'secret-game'}]},
                'game_phases': [{'phase': 'IN_GAME_OBSERVED', 'game_id': 'secret-game'}],
                'purchase_ledger': [{'purchase_event_id': 'secret-purchase', 'reversed': True}],
                'segment_ordinal': 1, 'last_processed_line': 2, 'feed_ended': True,
                'has_observed_full_state': True, 'first_full_state_event_ordinal': 1,
                'duplicate_envelopes_n': 0, 'accepted_events_n': 4, 'duplicate_events_n': 0, 'draft_events_n': 1,
                'warnings': [], 'semantic_hash': 'sha256:' + '0' * 64,
            }]
    report = gate.aggregate_reconstruction(Reducer())
    assert report['segments'][0]['has_observed_full_state'] is True
    assert report['segments'][0]['first_full_state_event_ordinal'] == 1
    assert report['segments'][0]['reversed_purchases_n'] == 1
    assert report['segments'][0]['last_valid_source_flag'] == 'TRUE'
    text = json.dumps(report)
    assert 'secret-game' not in text and 'secret-purchase' not in text


def test_cli_uses_verified_compressed_hash_and_reconstructed_counts(tmp_path, monkeypatch, capsys):
    source, manifest = fixture(tmp_path)

    class FakeReader:
        source_commit = COMMIT
        source_path = FILENAME
        alter_hash = False
        def __init__(self, path, commit, source_path):
            assert Path(path).read_bytes() == ARCHIVE
            assert commit == COMMIT and source_path == FILENAME
            self.stats = type('Stats', (), {
                'completed': False, 'envelopes_yielded': 0,
                'compressed_bytes': len(ARCHIVE),
                'compressed_sha256': 'sha256:' + ('0' * 64 if self.alter_hash else digest(ARCHIVE)),
            })()
        def iter_envelopes(self):
            payload = {'id': 'envelope-one', 'seriesId': SERIES, 'sequenceNumber': 1,
                       'events': [
                           {'id': 'event-one', 'type': 'grid-started-feed', 'includesFullState': True,
                            'seriesState': {'valid': True, 'games': [{'id': 'fictional-map',
                                'started': False, 'finished': False}]}}
                       ]}
            raw = json.dumps(payload).encode()
            yield StagedEnvelope(COMMIT, FILENAME, 1, 'sha256:' + digest(raw),
                                 '2030-01-01T00:00:00Z', freeze_json(payload))
            self.stats.completed = True
            self.stats.envelopes_yielded = 1

    import rift_oracle.adapters.grid as package
    monkeypatch.setattr(package, 'GridArchiveReader', FakeReader, raising=False)
    args = ['--manifest', str(manifest), '--source-dir', str(source)]
    assert gate.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['status'] == 'COMPLETE'
    assert report['series'][0]['envelopes_n'] == 1
    assert report['series'][0]['segments'][0]['last_valid_source_flag'] == 'TRUE'
    assert report['series'][0]['canonical_gameplay'] == 'NOT_ADMITTED'
    FakeReader.alter_hash = True
    assert gate.main(args) == 2
    assert json.loads(capsys.readouterr().out)['error_code'] == 'SOURCE_CHANGED_DURING_READ'


def test_cli_refuses_series_id_outside_pinned_selection(tmp_path, capsys):
    source, manifest = fixture(tmp_path)
    assert gate.main(['--manifest', str(manifest), '--source-dir', str(source),
                      '--series-id', '666666']) == 2
    out = json.loads(capsys.readouterr().out)
    assert out == {'status': 'FAILED', 'error_code': 'UNKNOWN_SERIES_SELECTION'}
