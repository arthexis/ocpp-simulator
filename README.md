# OCPP Simulator

An interactive OCPP 1.6J charge-point simulator for isolated laboratories.
Python (Mobility House OCPP) is the default. The optional Go backend is
experimental, not a production charger or a substitute for CSMS recovery.

## Quick start

Install from a checkout on Python 3.11+:

```sh
python -m pip install -e '.[dev]'
ocpp-simulator run --help
```

With an independently prepared, disposable loopback OCPP 1.6J endpoint:

```sh
ocpp-simulator run --cp SIM001 --url ws://127.0.0.1:9000/SIM001
```

Installation does not start any session or service. Never use real charger
identities, production credentials or production endpoints in a laboratory.

## Documentation

- [Installation and release verification](docs/install.md)
- [Configuration, charging and remote commands](docs/simulation.md)
- [Recovery, diagnostics and safe laboratory cleanup](docs/diagnostics.md)
- [Maintainer checks](docs/maintainers.md)
- [Experimental Go backend](go/README.md)
