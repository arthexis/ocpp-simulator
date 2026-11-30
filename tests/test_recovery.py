"""Real WebSocket interruption and ambiguous-start recovery regressions."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
import unittest

import websockets
from websockets.exceptions import ConnectionClosed
from ocpp.routing import on
from ocpp.v16 import ChargePoint, call, call_result
from ocpp.v16.enums import Action

from ocpp_simulator.charging import simulate_charge
from ocpp_simulator.connection import run_charge_point
from ocpp_simulator.recovery import RecoveringCalls, StartTransactionUncertain


class InterruptingCSMS(ChargePoint):
    def __init__(self, connection, evidence):
        super().__init__("SIM-RECOVERY", connection)
        self.evidence = evidence

    @on(Action.BootNotification)
    async def on_boot(self, **kwargs):
        self.evidence["boots"] += 1
        return call_result.BootNotificationPayload(
            current_time="2026-11-29T00:00:00Z", interval=60, status="Accepted")

    @on(Action.Authorize)
    async def on_authorize(self, **kwargs):
        return call_result.AuthorizePayload(id_tag_info={"status": "Accepted"})

    @on(Action.StatusNotification)
    async def on_status(self, **kwargs):
        return call_result.StatusNotificationPayload()

    @on(Action.StartTransaction)
    async def on_start(self, **kwargs):
        self.evidence["starts"].append(kwargs)
        return call_result.StartTransactionPayload(
            transaction_id=42, id_tag_info={"status": "Accepted"})

    @on(Action.MeterValues)
    async def on_meter(self, **kwargs):
        self.evidence["meters"].append(kwargs)
        if len(self.evidence["meters"]) == 1:
            # Lose the response after recording the first reading.
            self._connection.transport.abort()
        return call_result.MeterValuesPayload()

    @on(Action.StopTransaction)
    async def on_stop(self, **kwargs):
        self.evidence["stops"].append(kwargs)
        if len(self.evidence["stops"]) == 1:
            self._connection.transport.abort()
        return call_result.StopTransactionPayload()


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_websocket_reconnect_preserves_transaction_and_payloads(self):
        evidence = {"boots": 0, "starts": [], "meters": [], "stops": []}

        async def handler(ws):
            try:
                await InterruptingCSMS(ws, evidence).start()
            except ConnectionClosed:
                pass

        async with websockets.serve(handler, "127.0.0.1", 0,
                                    subprotocols=["ocpp1.6"]) as server:
            port = server.sockets[0].getsockname()[1]
            await asyncio.wait_for(run_charge_point(
                cp="SIM-RECOVERY", url=f"ws://127.0.0.1:{port}/SIM-RECOVERY",
                ca=None, vendor="Lab", model="Recovery", connector=1, rfid="LAB",
                power_kw=36, duration=0.6, meter_interval=0.2,
                battery_kwh=0.1, initial_soc=30,
                connect_timeout=1.5, reconnect_timeout=10,
            ), timeout=20)

        self.assertEqual(3, evidence["boots"])
        self.assertEqual(1, len(evidence["starts"]))
        self.assertEqual(evidence["meters"][0], evidence["meters"][1])
        values = [int(m["meter_value"][0]["sampled_value"][0]["value"])
                  for m in evidence["meters"]]
        self.assertEqual([2, 2, 4, 6], values)
        soc = [float(next(v["value"] for v in m["meter_value"][0]["sampled_value"]
                          if v.get("measurand") == "SoC")) for m in evidence["meters"]]
        self.assertEqual(soc[0], soc[1])
        self.assertTrue(30 < soc[0] < soc[2] < soc[3] < 40)
        self.assertTrue(all(any(v.get("measurand") == "Power.Active.Import"
                                for v in m["meter_value"][0]["sampled_value"])
                            for m in evidence["meters"]))
        self.assertTrue(all(m["transaction_id"] == 42 for m in evidence["meters"]))
        self.assertEqual(2, len(evidence["stops"]))
        self.assertEqual(evidence["stops"][0], evidence["stops"][1])
        self.assertEqual(42, evidence["stops"][0]["transaction_id"])
        self.assertEqual(6, evidence["stops"][0]["meter_stop"])

    async def test_unknown_start_is_never_replayed_or_reported_available(self):
        requests = []
        sessions = []

        class Session:
            async def call(self, payload, **kwargs):
                requests.append(payload)
                if isinstance(payload, call.AuthorizePayload):
                    return SimpleNamespace(id_tag_info={"status": "Accepted"})
                if isinstance(payload, call.StartTransactionPayload):
                    raise OSError("lost start acknowledgement")
                return SimpleNamespace()

        @asynccontextmanager
        async def factory():
            sessions.append(1)
            yield Session()

        async with RecoveringCalls(factory, recovery_timeout=1, response_timeout=0.2,
                                   retry_interval=0.01) as point:
            with self.assertRaises(StartTransactionUncertain):
                await simulate_charge(point, connector=1, rfid="LAB", power_kw=7.2,
                                      duration=0.1, meter_interval=0.05)
        self.assertEqual(1, len(sessions))
        self.assertEqual(1, sum(isinstance(p, call.StartTransactionPayload) for p in requests))
        self.assertEqual(["Preparing"], [p.status for p in requests
                                        if isinstance(p, call.StatusNotificationPayload)])

    async def test_unavailable_transport_has_bounded_deadline(self):
        attempts = []

        @asynccontextmanager
        async def factory():
            attempts.append(1)
            raise OSError("link down")
            yield

        with self.assertRaisesRegex(RuntimeError, "transport_recovery_deadline_exceeded"):
            async with RecoveringCalls(factory, recovery_timeout=0.08, response_timeout=0.02,
                                       retry_interval=0.01):
                self.fail("unexpected connection")
        self.assertGreater(len(attempts), 1)


if __name__ == "__main__":
    unittest.main()
