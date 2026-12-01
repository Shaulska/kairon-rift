"""Structural bound on history access during a fictional envelope transaction."""
from collections.abc import MutableMapping

from rift_oracle.adapters.grid.reconstruct import GridStateReducer
from scripts.benchmark_grid_reconstruction import COMMIT, PATH, SERIES, fictional_envelope


class PointAccessOnly(MutableMapping):
    """Permit direct reads/writes, but fail on copying or scanning prior history."""

    def __init__(self, entries):
        self.entries = entries
        self.allow_iteration = False

    def __getitem__(self, key):
        return self.entries[key]

    def __setitem__(self, key, value):
        self.entries[key] = value

    def __delitem__(self, key):
        del self.entries[key]

    def __len__(self):
        return len(self.entries)

    def __iter__(self):
        if self.allow_iteration:
            return iter(self.entries)
        raise AssertionError("envelope application traversed committed history")

    def __deepcopy__(self, memo):
        raise AssertionError("envelope application copied committed history")


def test_applying_envelopes_uses_only_point_access_to_existing_history():
    reducer = GridStateReducer(SERIES, COMMIT, PATH)
    for line in range(1, 17):
        reducer.apply(fictional_envelope(line))

    # Use a Mapping instead of a dict subclass so dict(existing) and unpacking
    # cannot bypass the iteration guard through CPython's dict fast path.
    ledger = PointAccessOnly(reducer._active["purchases"])
    reducer._active["purchases"] = ledger
    reducer._envelope_ids = PointAccessOnly(reducer._envelope_ids)
    reducer.apply(fictional_envelope(17))  # Stateless event with existing history.
    reducer._event_ids = PointAccessOnly(reducer._event_ids)
    for line in range(18, 33):
        reducer.apply(fictional_envelope(line))

    # Snapshot materialization is allowed to enumerate the requested ledger.
    ledger.allow_iteration = True
    snapshot = reducer.snapshot()
    assert snapshot["accepted_events_n"] == 32
    assert len(snapshot["purchase_ledger"]) == 4
    assert all(purchase["reversed"] for purchase in snapshot["purchase_ledger"])
