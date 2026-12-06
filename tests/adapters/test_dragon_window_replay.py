"""Physical cursor, equal game clocks and post-cutoff retrospective evidence."""
from dataclasses import replace
import hashlib
import json

from rift_oracle.stage01_episode import WindowMark
from rift_oracle.http_models import TimedReplayView
from rift_oracle.timed_replay import FICTION, TimedReplay


def test_negative_card_requires_witness_in_current_prefix_after_seek_and_restart(tmp_path):
    packets = [json.loads(line) for line in FICTION.path.read_text().splitlines()[:4]]
    for seconds in [*range(300, 601, 30), 760]:
        i = len(packets) + 1
        game = {"id": "practice-map", "sequenceNumber": 1, "clock": {"currentSeconds": seconds}}
        if seconds == 760:
            game.update(started=True, finished=False, teams=[
                {"id": "harbor", "name": "Harbor", "side": "blue", "objectives": []},
                {"id": "mesa", "name": "Mesa", "side": "red", "objectives": []}])
        event = {"id": f"state{i}", "type": "game-updated-clock", "includesFullState": seconds == 760,
                 "seriesState": {"id": FICTION.series, "valid": True, "games": [game]}}
        packets.append({"id": f"clock{i}", "seriesId": FICTION.series, "sequenceNumber": i, "events": [event]})
    data = "\n".join(map(json.dumps, packets)).encode()
    path = tmp_path / "test.jsonl"
    path.write_bytes(data)
    mark = WindowMark(source="example", source_commit="af2355877299e99b27e247951415e6fb5a40fc82",
        archive_sha256=hashlib.sha256(data).hexdigest(), session=1, game="practice-map", game_number=1,
        earlier_line=len(packets)-1, cursor=len(packets), teams=("harbor", "mesa"), team="harbor",
        perspective="OBSERVER", basis="VIRTUAL_FILE_ORDER", historical_receipt=None, cutoff_seconds=600, witness_seconds=760)
    source = replace(FICTION, mode="HISTORICAL", path=path, sha256=mark.archive_sha256, objective=mark)
    for _ in range(2):
        replay = TimedReplay(source)
        try:
            for command, seconds, label in [("earlier_cutoff", 600, "unknown"),
                                            ("later_cutoff", 760, "absence confirmed"),
                                            ("earlier_cutoff", 600, "unknown")]:
                view = replay.read(command)
                assert view.status == "PAUSED" and view.frame.clock_seconds == seconds, view.error
                assert TimedReplayView.model_validate(view.model_dump()).frame.checkpoint == (
                    f"Blue side dragon by 10:00 — {label}")
                assert view.frame.winner is None
        finally:
            replay.close()
