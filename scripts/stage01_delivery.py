"""File-order delivery identity shared by the research scanner and blind raw observer."""
from hashlib import sha256
import json


class Deliveries:
    def __init__(self):
        self.envelopes = {}
        self.events = {}

    def unique_events(self, record, raw_sha256):
        """Yield (index, event), or (index, None) on conflicting redelivery."""
        key = record["id"]
        if key in self.envelopes:
            if self.envelopes[key] != raw_sha256:
                yield None, None
            return
        self.envelopes[key] = raw_sha256
        for index, event in enumerate(record["events"]):
            key = event["id"]
            fingerprint = sha256(json.dumps(event, sort_keys=True, separators=(",", ":")).encode()).digest()
            if key in self.events:
                if self.events[key] != fingerprint:
                    yield index, None
                continue
            self.events[key] = fingerprint
            yield index, event
