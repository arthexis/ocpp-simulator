# Install and verify

Python development install: Python 3.11+, `python -m pip install -e '.[dev]'`.
For a managed non-root Debian installation, install Python 3.11+, python3-venv,
python3-pip, Go 1.23+, ansible-core and flock. From the intended checkout:

```sh
./deploy.sh
~/.local/bin/ocpp-simulator --help
~/.local/bin/ocpp-simulator run --help
```

The installer stages and verifies Python, Go and a private laboratory client
under `~/.local/share/ocpp-simulator/releases/<full-git-sha>/`.
It atomically switches the `current` link only after candidate validation;
`previous` retains the old release when changed. Same-SHA installation
validates and reuses the release. Corrupt or incomplete immutable releases
fail closed, never repaired in place; older short-SHA releases remain intact.
The owner lock is `~/.local/state/ocpp-simulator/deploy.lock`.

Add `~/.local/bin` to PATH. The public CLI dispatches to Python unless
`--backend go` is explicitly selected. `ocpp-simulator-py` is the direct
Python entry point. Go is built on managed installations but remains
experimental. No service, charging session or CSMS connection is started.

Installation requires an explicit operator request. A merge or green CI
only reports readiness. Hosted CI tests this installer in a disposable
workspace. It never requests a node deployment.

For [GWay Remote manual deployment](https://github.com/arthexis/gway-remote/blob/main/docs/mcp-node-deploy.md),
use discovery and preview to confirm an installed provider declaration
pinned to the intended clean checkout with this executable `deploy.sh` as
runner. If unavailable, report that prerequisite. Submit `node_deploy` once
and follow `node_deploy_status` by request ID. The declared revision is
a target. Only report an installed revision from local release evidence.
A failed or unknown result does not prove activation.

The standard invocation needs no GitHub lookup. The optional maintainer
guard `OCPP_SIMULATOR_EXPECTED_MAIN_SHA` explicitly requests live main
verification before activation. Leave it unset for manual pinned installs.
`scripts/verify_main_install.py`
validates release identity, CLI links, executable files, previous release
semantics and private lab binary SHA-256. Use its `--help` for arguments.
Retain the previous release for managed rollback; do not edit release contents.

Direct Ansible invocation is supported for maintainers:
`ANSIBLE_ROLES_PATH=ansible/roles ansible-playbook ansible/playbooks/install.yml -i localhost, -c local`.
It does not acquire the wrapper's lock; prefer the wrapper.
