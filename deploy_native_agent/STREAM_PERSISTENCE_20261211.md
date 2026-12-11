# Coalesce streamed answer checkpoints

The native workflow synchronously serialized and fsynced the entire saved run for
every answer delta and heartbeat. Large graph results therefore blocked the event
loop repeatedly during formatting, despite a fast first model token.

Only `source/native/simple_agent/workflow.py` changes at runtime. All events and
answer text still enter memory immediately and retain their original sequence
numbers for SSE replay. Answer deltas and heartbeats share a per-run monotonic
checkpoint interval of two seconds after the last successful save. The existing
one-second heartbeat checkpoints a stream that becomes quiet. Final answers,
progress/status events, cancellation, errors and explicit saves still write
immediately using the existing atomic replace and file/directory fsync.

This is write throttling, not asynchronous disk I/O. Periodic full-file writes can
still briefly block the event loop. An abrupt process loss may omit recent
intermediate text since the last checkpoint (normally about two seconds while
streaming; a quiet stream can wait for the next one-second heartbeat, plus any
event-loop delay). Completed results remain immediately durable. No result schema,
model, prompts, access policy, frontend or hidden-feature flags change.

## Validation

Run from the repository root:

```sh
PYTHONPATH=deploy_native_agent/source/native:deploy_native_agent/source/gateway_agent \
  python -m unittest discover -s deploy_native_agent/source/native/tests_schema -v
```

85 tests passed, including seven new persistence regressions: 295-delta in-memory
replay with Last-Event-ID, per-run checkpoints, quiet-stream heartbeat flushing,
final answer/progress durability, cancellation/terminal recovery, interrupted
restart recovery and failed-write retry. Tests use temporary files and no external
model calls.

## Deployment and rollback

Apply the same workflow file to dev and production as a read-only systemd file
bind, retaining their separate source trees, state and service configuration.
The base pre-fix workflow SHA-256 is
`c3d351a467a60ec92d0c433900c7e717cf2b0343ffe640923009c33125ed7197`.
Do not update the historical gateway copies of `simple_agent`: neither owns the
active native workflow. Do not restart query/results services or change budgets.

Check for active native runs before each restart; deploy dev first and verify
health, effective process-mount source hash, saved results and SSE replay before
production. Keep the prior source and service configuration in the private EC2
release evidence directory. Roll back by removing only this release's native
workflow bind override and restarting the corresponding idle native service;
keep all saved state and shared budget ledgers in place.
