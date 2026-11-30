"""Bounded recovery of a single simulated charge without a second start.

A retry retains the exact request payload and message ID. The remote server
may retain retransmissions as raw evidence; this does not assert raw event
deduplication. A StartTransaction with unknown acknowledgement is never
retried automatically.
"""
from __future__ import annotations

import asyncio
import math
import ssl
import uuid
from contextlib import AsyncExitStack

from ocpp.v16 import call
from websockets.exceptions import ConnectionClosed


class StartTransactionUncertain(RuntimeError):
    """The server might have committed the start before losing its response."""


_TRANSIENT = (ConnectionClosed, OSError, TimeoutError)


class RecoveringCalls:
    """Retain charging state in the caller while replacing only its transport."""

    def __init__(self, session_factory, *, recovery_timeout, response_timeout, retry_interval=1.0):
        if not all(math.isfinite(value) and value > 0 for value in
                   (recovery_timeout, response_timeout, retry_interval)):
            raise ValueError("recovery timeouts and retry interval must be positive")
        self._factory = session_factory
        self._window = recovery_timeout
        self._response_timeout = response_timeout
        self._retry = retry_interval
        self._stack = None
        self._session = None
        self._lock = asyncio.Lock()

    async def __aenter__(self):
        await self._connect(asyncio.get_running_loop().time() + self._window)
        return self

    async def __aexit__(self, *exc):
        await self._close()

    async def _close(self):
        stack, self._stack = self._stack, None
        self._session = None
        if stack is not None:
            await stack.aclose()

    @staticmethod
    def _remaining(deadline):
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            raise RuntimeError("transport_recovery_deadline_exceeded")
        return remaining

    async def _pause(self, deadline):
        await asyncio.sleep(min(self._retry, self._remaining(deadline)))

    async def _connect(self, deadline):
        while True:
            remaining = self._remaining(deadline)
            stack = AsyncExitStack()
            try:
                session = await asyncio.wait_for(
                    stack.enter_async_context(self._factory()),
                    timeout=remaining,
                )
            except ssl.SSLError:
                await stack.aclose()
                raise
            except _TRANSIENT:
                await stack.aclose()
                await self._pause(deadline)
                continue
            except BaseException:
                await stack.aclose()
                raise
            self._stack, self._session = stack, session
            return

    async def call(self, payload):
        # Calls from the charge and its heartbeat must not race reconnection.
        async with self._lock:
            deadline = asyncio.get_running_loop().time() + self._window
            message_id = str(uuid.uuid4())
            if self._session is None:
                await self._connect(deadline)
            while True:
                timeout = min(self._response_timeout, self._remaining(deadline))
                try:
                    return await asyncio.wait_for(
                        self._session.call(payload, suppress=False, unique_id=message_id),
                        timeout=timeout,
                    )
                except ssl.SSLError:
                    raise
                except _TRANSIENT as exc:
                    await self._close()
                    if isinstance(payload, call.StartTransactionPayload):
                        raise StartTransactionUncertain(
                            "start_transaction_acknowledgement_unknown; reconcile before retrying"
                        ) from exc
                    if not isinstance(payload, (call.MeterValuesPayload, call.StopTransactionPayload,
                                                call.StatusNotificationPayload, call.AuthorizePayload,
                                                call.HeartbeatPayload)):
                        raise
                    print(f"Transport interrupted; reconnecting for {type(payload).__name__}", flush=True)
                    await self._pause(deadline)
                    await self._connect(deadline)

    async def heartbeats(self):
        while True:
            interval = getattr(self._session, "heartbeat_interval", 60)
            await asyncio.sleep(interval)
            await self.call(call.HeartbeatPayload())
