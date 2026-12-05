"""Fictional archive replay. An injected monotonic clock owns playback pacing."""
from dataclasses import replace
from hashlib import sha256
import json

import pytest
import zstandard

from rift_oracle.timed_replay import FICTION, TimedReplay


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def archive(tmp_path, data, packed=False):
    name = "fiction.jsonl.zst" if packed else "fiction.jsonl"
    data = zstandard.ZstdCompressor().compress(data) if packed else data
    path = tmp_path / name
    path.write_bytes(data)
    return replace(FICTION, path=path, logical_path=name, sha256=sha256(data).hexdigest())


@pytest.mark.parametrize("packed", [False, True])
def test_every_cursor_independent_of_speed_and_polling(tmp_path, packed):
    source = archive(tmp_path, FICTION.path.read_bytes(), packed)
    runs = []
    for speed in (1, 2):
        clock = Clock()
        run = TimedReplay(source, clock)
        assert run.read().cursor == 0 and run.read().frame is None
        run.read("speed_2" if speed == 2 else "speed_1")
        run.read("play")
        frames = []
        for line in range(1, 8):
            clock.now += 1 / speed
            view = run.read()
            assert view.cursor == line and run.read() == view
            frames.append(view.frame)
            if line < 3:
                assert "Flint" not in view.model_dump_json() and "Tern" not in view.model_dump_json()
            if line < 6 and view.frame:
                assert view.frame.winner is None
        clock.now += 1
        eof = run.read()
        assert eof.status == "EOF" and eof.cursor == 7 and eof.frame.winner == "Harbor"
        clock.now += 100
        assert run.read("play") == eof
        runs.append(frames)
    assert runs[0] == runs[1]
    assert [a.champion for a in runs[0][2].draft] == ["Wisp", "Flint", "Tern"]


def test_fractional_progress_pause_and_speed_change():
    clock = Clock()
    run = TimedReplay(FICTION, clock)
    run.read("play")
    clock.now = 1.5
    assert run.read("speed_2").cursor == 1
    clock.now += 0.25
    assert run.read("pause").cursor == 2
    clock.now += 100
    assert run.read().cursor == run.read("play").cursor == 2
    clock.now += 0.5
    assert run.read().cursor == 3
    fresh = TimedReplay(FICTION, clock).read()
    assert (fresh.cursor, fresh.speed, fresh.status, fresh.frame) == (0, 1, "PAUSED", None)
    run.close()


@pytest.mark.parametrize("failure", ["json", "reducer", "projection"])
def test_failed_envelope_preserves_last_confirmed_view(tmp_path, failure):
    rows = FICTION.path.read_bytes().splitlines()
    bad = json.loads(rows[2])
    if failure == "reducer":
        bad["events"][-1]["type"] = None
    elif failure == "projection":
        bad["events"][-1]["seriesState"]["games"][0]["draftActions"][0]["sequenceNumber"] = 9
    data = b"\n".join([*rows[:2], b"{" if failure == "json" else json.dumps(bad).encode()])
    clock = Clock()
    run = TimedReplay(archive(tmp_path, data), clock)
    run.read("play")
    clock.now = 2
    confirmed = run.read()
    assert confirmed.frame.draft[0].champion == "Wisp"
    clock.now += 1
    failed = run.read()
    assert failed.status == "ERROR" and failed.cursor == 2 and failed.frame == confirmed.frame
    assert "Flint" not in failed.model_dump_json()
    assert run.read("play") == failed


def test_duplicate_deliveries_and_feed_boundaries(tmp_path):
    rows = FICTION.path.read_bytes().splitlines()
    duplicate_event = json.loads(rows[1])
    duplicate_event["id"] = "redelivery"
    restart = json.loads(rows[0])
    restart["id"] = "second-feed"
    restart["events"][0]["id"] = "restart"
    data = b"\n".join([*rows[:2], rows[1], json.dumps(duplicate_event).encode(),
                       *rows[2:], json.dumps(restart).encode()])
    clock = Clock()
    run = TimedReplay(archive(tmp_path, data), clock)
    run.read("play")
    for n in range(1, 11):
        clock.now = n
        view = run.read()
        assert view.cursor == n and view.status == "PLAYING"
        if n in (2, 3, 4):
            assert [action.champion for action in view.frame.draft] == ["Wisp"]
        if n == 9:
            assert view.frame.winner == "Harbor"
    assert view.frame is None  # Fresh segment has no admitted draft or result.
    clock.now += 1
    assert run.read().status == "EOF"


def test_changed_bytes_and_truncated_frame_withhold_output(tmp_path):
    source = archive(tmp_path, FICTION.path.read_bytes(), packed=True)
    for candidate, code in [(replace(source, sha256="f"*64), "SOURCE_CHANGED"),
                            (source, "ZSTD_TRUNCATED_FRAME")]:
        if code == "ZSTD_TRUNCATED_FRAME":
            source.path.write_bytes(source.path.read_bytes()[:-1])
        clock = Clock()
        run = TimedReplay(candidate, clock)
        run.read("play")
        clock.now = 10
        failed = run.read()
        assert (failed.cursor, failed.frame, failed.status, failed.error) == (0, None, "ERROR", code)


def test_future_pick_and_completion_changes_preserve_earlier_frame(tmp_path):
    rows = FICTION.path.read_bytes().splitlines()
    later_pick = json.loads(rows[2])
    later_pick["events"] = []
    changed = b"\n".join([*rows[:2], json.dumps(later_pick).encode(), *rows[3:5], b"{"])
    results = []
    for source in (FICTION, archive(tmp_path, changed)):
        clock = Clock()
        replay = TimedReplay(source, clock)
        replay.read("play")
        clock.now = 2
        view = replay.read()
        assert view.cursor == 2 and view.frame.winner is None
        results.append(view.frame)
        replay.close()
    assert results[0] == results[1]
