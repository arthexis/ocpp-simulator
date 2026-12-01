# Experimental Go backend

Python remains the default. Go uses ocpp-go v0.19.0 (MIT upstream license)
and is built by the managed installer. Select it explicitly:

```sh
ocpp-simulator --backend go run --help
ocpp-simulator --backend go run --cp SIM001 --url ws://127.0.0.1:9000/SIM001
```

Use only disposable isolated laboratories. Boot/heartbeat and one-shot
charging are implemented. Go does not auto-reconnect, restart or replay.
Go remote mode is quarantined **before connecting**, even to an empty CSMS.
Do not enable automatic restart or treat installed binaries or green CI
as production readiness.

See [recovery and laboratory constraints](docs/recovery.md).
For maintainers: from go/, run go mod tidy, go vet ./... and
go test -race -count=1 ./... . CI also verifies ARM64 builds, pinned
dependencies, the private UID client and negative recovery tests.
