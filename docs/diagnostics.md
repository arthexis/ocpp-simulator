# Recovery and safe laboratory operation

Use distinct synthetic identities and a temporary, isolated loopback server.
Never point the simulator at real chargers or production CSMS/Reports.

Python one-shot charging supports bounded transport recovery:
add --reconnect-timeout 30 to the one-shot command. It is disabled by
default and not accepted in remote or heartbeat-only mode. Recovery replaces
the transport, retains transaction state and retries eligible requests
with the same message ID and payload within the recovery window.
This is not process restart, persistent recovery or automatic endpoint
failover. Raw retransmissions can remain observable.

An uncertain StartTransaction acknowledgement is never retried automatically.
Stop/MeterValues retry retains the original transaction and payload;
exhausted recovery does not establish that the server committed a stop.
Reconcile ambiguous starts and stops using the disposable receiver's
evidence before reusing the identity. Do not infer closure from disconnection
or Available alone.

Ctrl+C or SIGTERM requests graceful stop of active sessions before closing
the transport. SIGKILL, a crash or a broken connection may prevent
StopTransaction; upgrading the simulator does not close earlier transactions.

Check URL path, WS subprotocol, certificate trust, Accepted boot,
RFID authorization and CLI arguments when diagnosing failures.
After a lab, stop only its own processes, verify expected transaction
receipts or record uncertainty, and remove only the lab's temporary
files. Never delete production databases or use broad process kills.
