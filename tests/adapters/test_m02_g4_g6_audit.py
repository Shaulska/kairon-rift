import math
import pytest
from scripts import stage01_m02_g4_g6_audit as audit


def test_frozen_bars():
    assert audit.g4(.05, -.05, .05)
    for i in range(3):
        args = [0., 0., 0.]
        args[i] = .05001
        assert not audit.g4(*args)
    assert audit.g6(49, .05)
    assert not audit.g6(1, .05001)
    assert not audit.g6(50, 0.)
    assert audit.g6(50, -.00001)


def test_stable_ranking_brier_and_other():
    row = audit.observation([.5] + [.05] * 10, .1, 10)
    assert row == pytest.approx([math.log(2), .25 + .95**2 + 9*.05**2, .5, 0, .7, 0, .95, 0])
    with pytest.raises(ValueError):
        audit.observation([.1], .1, 0)


def test_pin_before_parse(tmp_path, monkeypatch):
    (tmp_path / "checksums.json").write_text("not JSON")
    with pytest.raises(ValueError, match="manifest mismatch"):
        audit.verify_pins(tmp_path, tmp_path)
    monkeypatch.setattr(audit, "PINS", (audit.sha256(b"not JSON").hexdigest(), "bad"))
    with pytest.raises(ValueError, match="manifest mismatch"):
        audit.verify_pins(tmp_path, tmp_path)


def test_synthetic_smoke(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["audit", "--synthetic-smoke"])
    audit.main()
    assert capsys.readouterr().out == "SYNTHETIC G4 FAIL_OFFLINE G6 PASS_OFFLINE Brier 0.125\n"
