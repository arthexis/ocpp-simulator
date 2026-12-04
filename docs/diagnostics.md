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


## Synthetic GetDiagnostics fixture (Python, explicit opt-in)

For an independently prepared disposable loopback CSMS and HTTPS Collector
on distinct explicit high ports (49152–65535), use:

    ocpp-simulator run --cp SIM-DIAG-001 --url ws://127.0.0.1:49152/SIM-DIAG-001 --remote --diagnostic-origin https://127.0.0.1:49153 --diagnostic-ca /path/to/disposable-ca.pem

No actual production listener or credential is permitted by this mode.
The destination must be the exact configured loopback HTTPS origin and
canonical Collector capability path. Certificate and hostname validation
remain enabled; redirects, arbitrary URLs, retry and concurrent uploads
are rejected. The simulator generates a small deterministic ZIP with a
synthetic log, responds with synthetic.zip and emits Uploading followed by
Uploaded or UploadFailed. No real files, logs or capability URLs are printed
by the fixture; keep protocol debug logging disabled. Receipt and digest
must still be verified independently at Collector. Disabled mode returns
an empty GetDiagnostics response and sends no diagnostic traffic.
The Go backend does not implement this fixture. This is not physical
charger acceptance.
