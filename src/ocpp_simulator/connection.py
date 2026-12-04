"""WS/WSS connections with standard certificate and hostname validation."""
from __future__ import annotations

import asyncio
import base64
import signal
import ssl
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import websockets

from ocpp_simulator.charger import SimulatorChargePoint
from ocpp_simulator.battery import Battery
from ocpp_simulator.charging import simulate_charge
from ocpp_simulator.recovery import RecoveringCalls
from ocpp_simulator.diagnostic_lab import DiagnosticLab, validate_lab_connection


def tls_context(url: str, ca: str | None = None) -> ssl.SSLContext | None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"ws", "wss"} or not parsed.hostname:
        raise ValueError("URL must be an absolute ws:// or wss:// endpoint")
    if parsed.username or parsed.password or parsed.fragment:
        raise ValueError("credentials and fragments are not supported in the URL")
    if ca and parsed.scheme != "wss":
        raise ValueError("--ca requires a wss:// endpoint")
    if parsed.scheme == "wss":
        return ssl.create_default_context(cafile=ca)
    return None


async def run_charge_point(*, cp: str, url: str, ca: str | None, vendor: str,
                           model: str, connect_timeout: float = 10.0,
                           connector: int | None = None, rfid: str = "TEST001",
                           power_kw: float = 7.2, duration: float = 60.0,
                           meter_interval: float = 1.0, remote: bool = False,
                           connectors: int = 1, battery_kwh: float = 60.0,
                           initial_soc: float = 30.0, seed: int = 1,
                           basic_password: str | None = None,
                           basic_user: str | None = None,
                           reconnect_timeout: float = 0.0,
                           diagnostic_origin: str | None = None,
                           diagnostic_ca: str | None = None) -> None:
    if not cp or "/" in cp:
        raise ValueError("--cp must be a non-empty charge-point identifier without '/'")
    if remote and connector is not None:
        raise ValueError("--remote cannot be combined with --connector")
    if reconnect_timeout < 0 or (reconnect_timeout and (remote or connector is None)):
        raise ValueError("--reconnect-timeout requires a single-connector charge and must be nonnegative")
    if connectors < 1:
        raise ValueError("--connectors must be positive")
    diagnostics = None
    if diagnostic_origin is not None or diagnostic_ca is not None:
        if not remote or connector is not None or not diagnostic_origin or not diagnostic_ca:
            raise ValueError("Synthetic diagnostics require remote mode, origin and CA")
        validate_lab_connection(cp, url)
        diagnostics = DiagnosticLab(diagnostic_origin, diagnostic_ca)
    ssl_context = tls_context(url, ca)
    if basic_password is not None and not basic_password:
        raise ValueError("--basic-password cannot be empty")
    if basic_password is not None and not url.startswith("wss://"):
        raise ValueError("--basic-password requires a wss:// endpoint")
    if basic_user is not None and not basic_user:
        raise ValueError("--basic-user cannot be empty")
    if basic_user is not None and basic_password is None:
        raise ValueError("--basic-user requires --basic-password")
    headers = None
    if basic_password is not None:
        encoded = base64.b64encode(f"{basic_user if basic_user is not None else cp}:{basic_password}".encode("utf-8")).decode("ascii")
        headers = {"Authorization": f"Basic {encoded}"}
    # SIGINT/SIGTERM should request an OCPP stop, not cancel in-flight calls.
    # SIGKILL, power loss, and transport failures cannot send StopTransaction.
    stopping = asyncio.Event()
    loop = asyncio.get_running_loop()
    installed_signals = []
    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signum, stopping.set)
            installed_signals.append(signum)
        except (NotImplementedError, RuntimeError):
            pass
    if reconnect_timeout:
        # Own the simulated battery at the charge lifecycle, not at the
        # WebSocket session: replacing a transport must never reset SOC.
        battery = Battery(capacity_kwh=battery_kwh, soc=initial_soc,
                          seed=seed + connector)
        @asynccontextmanager
        async def recovery_session():
            print(f"Connecting: {url}", flush=True)
            async with websockets.connect(
                url, subprotocols=["ocpp1.6"], ssl=ssl_context,
                open_timeout=connect_timeout, close_timeout=1,
                extra_headers=headers,
            ) as connection:
                if connection.subprotocol != "ocpp1.6":
                    raise RuntimeError("CSMS did not negotiate ocpp1.6")
                point = SimulatorChargePoint(
                    cp, connection, vendor=vendor, model=model, connectors=connectors,
                    power_kw=power_kw, meter_interval=meter_interval,
                    battery_kwh=battery_kwh, initial_soc=initial_soc, seed=seed,
                )
                receiver = asyncio.create_task(point.start())
                try:
                    response = await asyncio.wait_for(point.boot(), timeout=connect_timeout)
                    if getattr(response, "status", None) != "Accepted":
                        raise RuntimeError("BootNotification was not accepted")
                    interval = getattr(response, "interval", None)
                    if not isinstance(interval, int) or interval <= 0:
                        raise RuntimeError("BootNotification returned an invalid heartbeat interval")
                    point.heartbeat_interval = interval
                    print("BootNotification: Accepted", flush=True)
                    yield point
                finally:
                    receiver.cancel()
                    await asyncio.gather(receiver, return_exceptions=True)
        try:
            async with RecoveringCalls(
                recovery_session, recovery_timeout=reconnect_timeout,
                response_timeout=connect_timeout,
            ) as point:
                heartbeat = asyncio.create_task(point.heartbeats())
                try:
                    energy = await simulate_charge(
                        point, connector=connector, rfid=rfid, power_kw=power_kw,
                        duration=duration, meter_interval=meter_interval, stop_event=stopping,
                        battery=battery,
                    )
                    print(f"Transaction complete: {energy} Wh", flush=True)
                finally:
                    heartbeat.cancel()
                    await asyncio.gather(heartbeat, return_exceptions=True)
        finally:
            for signum in installed_signals:
                loop.remove_signal_handler(signum)
        return
    print(f"Connecting: {url}", flush=True)
    async with websockets.connect(
        url, subprotocols=["ocpp1.6"], ssl=ssl_context,
        open_timeout=connect_timeout, close_timeout=5,
        extra_headers=headers,
    ) as connection:
        if connection.subprotocol != "ocpp1.6":
            raise RuntimeError("CSMS did not negotiate ocpp1.6")
        print("WebSocket: connected", flush=True)
        charge_point = SimulatorChargePoint(
            cp, connection, vendor=vendor, model=model,
            connectors=connectors, power_kw=power_kw, meter_interval=meter_interval,
            battery_kwh=battery_kwh, initial_soc=initial_soc, seed=seed,
            diagnostics=diagnostics,
        )
        receiver = asyncio.create_task(charge_point.start())
        try:
            response = await charge_point.boot()
            status = getattr(response, "status", None)
            print(f"BootNotification: {status}", flush=True)
            if status != "Accepted":
                raise RuntimeError(f"BootNotification was not accepted: {status}")
            seconds = getattr(response, "interval", None)
            if not isinstance(seconds, int) or seconds <= 0:
                raise RuntimeError("BootNotification returned an invalid heartbeat interval")
            print(f"Heartbeat interval: {seconds} seconds", flush=True)
            print("Simulator ready", flush=True)
            if remote:
                heartbeat = asyncio.create_task(charge_point.heartbeats(seconds))
                reset_waiter = asyncio.create_task(charge_point.reset_requested.wait())
                shutdown_waiter = asyncio.create_task(stopping.wait())
                try:
                    done, _ = await asyncio.wait(
                        [heartbeat, reset_waiter, receiver, shutdown_waiter],
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if shutdown_waiter in done:
                        await charge_point.shutdown_diagnostics()
                        print("Stopping active simulator transactions...", flush=True)
                        await asyncio.wait_for(charge_point.shutdown_sessions(), timeout=15)
                    elif reset_waiter in done:
                        await charge_point.shutdown_diagnostics()
                        # Allow the OCPP Reset response to flush before disconnect.
                        await asyncio.sleep(0.1)
                        await charge_point.shutdown_sessions(
                            hard=charge_point.reset_type == "Hard"
                        )
                    else:
                        for finished in done:
                            await finished
                finally:
                    heartbeat.cancel()
                    reset_waiter.cancel()
                    shutdown_waiter.cancel()
                    await asyncio.gather(heartbeat, reset_waiter, shutdown_waiter, return_exceptions=True)
            elif connector is not None:
                heartbeat = asyncio.create_task(charge_point.heartbeats(seconds))
                try:
                    energy = await simulate_charge(
                        charge_point, connector=connector, rfid=rfid,
                        power_kw=power_kw, duration=duration,
                        meter_interval=meter_interval, stop_event=stopping,
                        battery=Battery(capacity_kwh=battery_kwh, soc=initial_soc,
                                        seed=seed + connector),
                    )
                    print(f"Transaction complete: {energy} Wh", flush=True)
                finally:
                    heartbeat.cancel()
                    await asyncio.gather(heartbeat, return_exceptions=True)
            else:
                heartbeat = asyncio.create_task(charge_point.heartbeats(seconds))
                shutdown_waiter = asyncio.create_task(stopping.wait())
                try:
                    done, _ = await asyncio.wait(
                        [heartbeat, shutdown_waiter, receiver],
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if heartbeat in done:
                        await heartbeat
                    if receiver in done:
                        await receiver
                finally:
                    heartbeat.cancel()
                    shutdown_waiter.cancel()
                    await asyncio.gather(heartbeat, shutdown_waiter, return_exceptions=True)
        finally:
            if charge_point.diagnostic_task is not None:
                charge_point.diagnostic_task.cancel()
                await asyncio.gather(charge_point.diagnostic_task, return_exceptions=True)
            receiver.cancel()
            await asyncio.gather(receiver, return_exceptions=True)
    for signum in installed_signals:
        loop.remove_signal_handler(signum)
    if remote and charge_point.reset_requested.is_set() and not stopping.is_set():
        await run_charge_point(
            cp=cp, url=url, ca=ca, vendor=vendor, model=model,
            connect_timeout=connect_timeout, remote=True, connectors=connectors,
            power_kw=power_kw, meter_interval=meter_interval,
            battery_kwh=battery_kwh, initial_soc=initial_soc, seed=seed,
            basic_password=basic_password, basic_user=basic_user,
            diagnostic_origin=diagnostic_origin, diagnostic_ca=diagnostic_ca,
        )
