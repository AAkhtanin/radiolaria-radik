# Stage08 connected local peer seam

`app/stage08_peer.py` connects the current ordinary session to one fresh producer
child. The receiving owner runs in the session process with a different Root,
fresh signer and separate state. The implementation reuses the exact accepted
Stage06 `Producer`, `Recipient`, support-document Work and Gate5 profile. Their
source identities, Root IDs, fixed task contexts and bounded arithmetic remain
unchanged; an explicit intake record binds their new actual outputs to the
Stage08 owner task and operation without relabelling native IDs.

The ordinary source gate owns the child bootstrap and finite read inventory.
`spawn_producer(read_fd, write_fd, folder)` returns a child with inherited pipes,
PIPE stdin/stdout/stderr and the existing owner process group. Before importing
`app.stage08_peer`, the child bootstrap must verify exact source pins and enforce
its own folder plus admitted dependency reads. It must deny other peer private
state, credentials, network and child creation. This is reviewed application
isolation, not hostile same-UID operating-system isolation.

`child_main(folder=..., read_fd=..., write_fd=...)` creates its own fresh signer,
prints public trust anchors, accepts one bounded owner bootstrap and calls only
`Producer.serve(..., session=1)`. It does not invoke the old `peer()` or full
Stage06 recipient campaign. It emits exact native entry/exit observations and a
completion reference. The receiving session records raw stdout/stderr, bounded
wire counters, separate process IDs and the child termination/reaping result.

The receiver executes one current baseline and consumes revisions 1 and 2 by
the accepted describe/status/fetch/import/Root/Work route. The actual revision 2
result's native TEXT output, invocation ID, result ID, work artifact ID and
accepted evidence reference are returned in a live `PeerMaterial`. Stage08's
final Work consumes that exact TEXT value, and its independent validator checks
the original result and input binding. The harness never recomputes a peer
answer for the final consumer.

`current()` calls the existing `Recipient.check(record)` to recheck signed body,
policy, source revision highwater, status highwater and actual integer UTC. It
does not request another STATUS. In the accepted finite profile the next STATUS
after one revision 2 body disclosure performs the producer's declared
revocation, so treating such a request as a harmless preflight would invalidate
the current input.

Schedule peer use after the slow model and selective E phases. Current source
validity is 300 seconds; the request, status and Work checks are bounded to 60
seconds. The current final Work and SAVE must complete within those original
bounds. No timestamp or signature is renewed from retained JSON.

After final consumption and SAVE, `revoke()` observes the new signed REVOKED
status and checks that the next current use fails with `status_not_active`.
The historical accepted bytes remain unchanged and no new consumer Work runs.
`close()` performs the signed CLOSE exchange, drains raw observations and reaps
the child under one at-most-30-second cleanup deadline. Normal operation and
failure cleanup never reset the owner operation's cumulative clock.

This source description is not an independent review or a new Stage06 exam.
Applicable accepted disclosure, signature, provenance, rollback and controlled
expiry negatives remain credited only for their unchanged dependencies.
