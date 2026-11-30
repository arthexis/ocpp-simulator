"""Shared in-memory OCPP response fixture; no transport or persistent state."""
from types import SimpleNamespace

import pytest
from ocpp.v16 import call


class RecordingChargePoint:
    def __init__(self, *, authorized=True, transaction_id=42):
        self.calls = []
        self.authorized = authorized
        self.transaction_id = transaction_id

    async def call(self, payload):
        self.calls.append(payload)
        if isinstance(payload, call.AuthorizePayload):
            return SimpleNamespace(
                id_tag_info={"status": "Accepted" if self.authorized else "Blocked"}
            )
        if isinstance(payload, call.StartTransactionPayload):
            return SimpleNamespace(
                id_tag_info={"status": "Accepted"}, transaction_id=self.transaction_id
            )
        return SimpleNamespace()


@pytest.fixture
def charge_point_factory():
    return RecordingChargePoint
