# Maintainer checks

From a development checkout with Python 3.11+:

```sh
python -m pip install -e '.[dev]'
ocpp-simulator run --help
python -m pytest -q
sh -n deploy.sh
```

Tests use isolated charge-point stubs, ephemeral loopback WS/WSS receivers,
temporary certificates and directories. They cover CLI dispatch, TLS,
boot, charging, battery, remote controls, bounded transport recovery,
release identity and CI provenance. Never run against a live charger.

Protected CI validates Python on Debian 12/13, the installer, and the
experimental Go suite including race tests and Linux ARM64 builds.
For Go development, see [experimental backend](../go/README.md).
Do not relax release provenance, quarantine or protocol assertions to
make tests pass. Documentation-only CI is not the full regression matrix.
