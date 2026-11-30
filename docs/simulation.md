# Configure and simulate (Python default)

Use a disposable loopback OCPP 1.6J endpoint and a unique synthetic identity
matching its URL path. The simulator negotiates ocpp1.6, requires Accepted
BootNotification and sends Heartbeat at the server's interval. Omit --remote
and --connector for heartbeat-only mode. Run `ocpp-simulator run --help`.

| Option | Meaning / default |
| --- | --- |
| --cp, --url | Required synthetic identity and full WS/WSS URL |
| --vendor, --model | Arthexis, Simulator |
| --connect-timeout | 10 seconds |
| --connector | One-shot connector ID |
| --rfid | TEST001 |
| --power | 7.2 kW |
| --duration | 60 seconds |
| --meter-interval | 1 second |
| --remote, --connectors | Remote mode, one connector by default |
| --battery-kwh, --soc, --seed | Remote battery: 60 kWh, 30%, seed 1 |
| --reconnect-timeout | 0 (disabled); bounded one-shot recovery |

Select --backend python before or after run, or use ocpp-simulator-py.
Do not combine --connector and --remote.

## One-shot charging

```sh
ocpp-simulator run --cp SIM001 --url ws://127.0.0.1:9000/SIM001 \
  --connector 1 --rfid TEST001 --power 7.2 --duration 60 --meter-interval 5
```

Preparing, Authorize, StartTransaction, Charging, MeterValues,
StopTransaction and Available form the normal lifecycle. Authorization and
start must be accepted. Cumulative readings are Wh; 7.2 kW over 60 simulated
seconds yields 120 Wh. See [recovery](diagnostics.md).

## Remote control and battery

```sh
ocpp-simulator run --cp SIM002 --url ws://127.0.0.1:9000/SIM002 \
  --remote --connectors 2 --power 7.2 --meter-interval 5 \
  --battery-kwh 60 --soc 30 --seed 7
```

Supports RemoteStartTransaction, RemoteStopTransaction, Reset,
GetConfiguration and ChangeConfiguration. Independent connectors use
server-assigned transaction IDs. Batteries taper above 80% SoC, vary
reproducibly by seed, stop at 100%, and report Wh, W and SoC (%).
They do not model temperature, losses, chemistry or degradation.
One-shot mode is unchanged. Configuration is process-local; stored
primary/backup vendor keys do not implement endpoint failover.

## TLS and authentication

Use wss:// for TLS and --ca for a custom CA. Hostname and chain validation
remain enabled; no insecure TLS mode exists. HTTP Basic is WSS-only:
--basic-password supplies the password and --basic-user overrides --cp
as username. Credentials are not allowed in the URL. CLI passwords may
appear in process arguments or history; use disposable credentials only.
