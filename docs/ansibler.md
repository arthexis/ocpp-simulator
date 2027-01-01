# Local Ansible controller

The existing owner-scoped `deploy.sh` invokes the shared Ansibler local
playbook wrapper. The exact source revision is recorded in
`bootstrap/ANSIBLER.REVISION`; CI checks the committed files byte-for-byte
and validates the playbooks with that same Ansibler revision in an isolated
development environment. No installed Ansibler or connection to GitHub is
required to run the controller itself.

The Raspberry Pi 001 stock Debian 12 controller was observed as ARM64,
Python 3.11.2, ansible-core 2.14.18. Native playbook and galaxy imports
succeeded. Use the compatible installed controller; the wrapper reports
`source=installed` and its actual core version. A prepared offline,
hash-locked wheelhouse may be used only when no compatible controller is
available. Without the wheelhouse the launcher fails rather than downloading
or changing system packages. Existing application dependencies still follow
the application's playbook; this change does not claim an offline product
install.

The application retains its existing playbooks, locks, service operations
and CLI arguments. Full end-to-end Raspberry Pi installation is separate
from controller qualification and should be performed through the existing
approved deployment route.
