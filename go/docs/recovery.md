# Experimental recovery and laboratory constraints

Remote mode requires --recovery-dir (canonical absolute 0700 directory)
and --recovery-tenant. Private lock/database/WAL/SHM files require 0600.
Identity is scoped by tenant, endpoint, charge point and protocol;
connector count must match. Local exclusive ownership, generation,
schema/integrity/mode/link checks, WAL and FULL durability are enforced.
The separate SQLite journal never opens or migrates a production database.

Every open is Quarantined; BeforeAvailable refuses actual remote startup.
No path grants CleanVerified. Test-binary-only loopback fixtures exercise
connector ownership, remote admission, remote stop by server ID, batteries,
meters and resets. Start/meter/stop intent precedes send; actual receipts,
battery RNG/SoC and monotonic meter state are journaled. Unknown ACKs
remain unresolved; no invented IDs, closure, replay, restart or fencing.
V1 pending records remain unresolved after v2 upgrade.

Soft Reset closes admissions, attempts confirmed stops, drains for at most
three seconds and exits. Hard Reset cancels workers without fabricating
StopTransaction or Available. In-flight sends cannot be revoked; the library
does not prove ResetConfirmation delivery (100ms grace is not a receipt).
Shutdown logs are not durable recovery; no physical reboot is supported.

The offline SQLite v8 observer uses caller-supplied read-only fixture
handles, not runtime reconciliation. Only matching durable Stop events
prove a stop receipt; derived boundaries and Available do not. Orphan
events cannot close another transaction. Source/schema mismatch fails
closed; events.id is a watermark, not a fence or proof of completeness.
Every observation remains Quarantined.

## Private UID lab

The installer builds r6c3b2-uidlab and verifies its relative SHA-256
but never links it publicly or executes it. CI builds a separate ARM64
offline test ELF and verifies pinned ocpp-go v0.19.0 module checksum.
The client requires separately verified bubblewrap user/PID/filesystem/
network isolation, loopback only with no routes, private /lab marker
and 0700 journal, and permits only ws://127.0.0.1:39291 with synthetic
CP lab-cp-uid. Do not execute without independent isolation evidence.

The lab binds an immutable attempt to the exact request pointer and
generated OCPP-J UniqueId, validates frame and payload and reserves
attempt and UID exclusively with file/directory fsync before delegation.
Duplicates, malformed/mutated frames, wrong scope and uncertain ACK
fail closed. Offline tests do not prove actual lost WebSocket ACK,
server-side UID persistence, distributed fencing or recovery authority.
No global UID generator or protocol payload change is authorized.

Historical architecture proposals are retained in Git history, not
current supported interfaces. Authoritative reconciliation and fencing
remain unimplemented.
