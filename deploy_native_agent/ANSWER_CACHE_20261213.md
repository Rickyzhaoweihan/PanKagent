# Native Agent answer cache

Set `PANK_NATIVE_CACHE_EXAMPLES` to the absolute path of a readable copy of
`source/native/public_examples.json` in the service release. Leave it unset to
disable. Restart the idle native unit to change the allowlist, invalidate
answers or disable reuse. Keep production and dev on separate processes.
The native workflow SHA-256 for this rollout is
`9093e742f360615c7bfb8d66e68fe1b6e10d76c44a5f404c119f3e96057bb4cd`.

Only standalone public homepage examples qualify. Match case and punctuation
exactly after collapsing whitespace. The key includes the active KG release,
schema and prompt context identity and effective literature inclusion. A process
restart discards all entries, including on formatter or retrieval upgrades.
Each key points to one successful run for up to 24 hours from completion.
A hit does not extend the expiry. Never rebuild the index from historical runs.

Keep the user's confirmation between preview and final evidence. A fresh run,
plan, graph revision history, event stream and session binding are generated
for every new request. A confirmed hit has `answer_cache_hit=true` on the
run snapshot. If the entry expires or changes before confirmation, enrich
the approved preview normally. Only successful, complete preview and final
retrieval with complete or no-evidence literature sources are reusable.
Templates retain their existing release-specific behavior. HTTP cache
headers and admission limits remain unchanged.

From the native source directory run
`PYTHONPATH=tests_schema python3 -m unittest discover -s tests_schema`.
Smoke test with the same example in independent sessions and fresh request IDs.
Confirm both plans, compare answers and literature, check terminal event replay,
and verify the new result and evidence belong to the second run.

## Colocalization refresh

The next rollout keeps the workflow and its 24-hour eligibility rules intact.
It updates both the primary and enrichment system prompt with a check for
the GWAS side of colocalization, and the formatter with membership versus
lead interpretation. The general instruction also applies when colocalization
appears during background retrieval. Prompting does not enforce a graph join.
Confirm that both the named variant and GWAS lead have their own verified
membership edges when the source records support them.

Each deployment applies only the prompt additions to its existing native
release. The effective query core SHA-256 on both hosts is
`cefbf593bbe8332192e2c9efc0c153d248d562280c8008e2976bb84b5643a406`.
The effective formatter digests differ because the baseline wording differs.

- dev `37a8113d1f4753143d8d47b4451f209259e022b225900822152631a0b83f3263`
- production `0b860bdfde5191c2476816db33a7337a3bce88d0b86bc8e56f6cf385ab9fd8db`

The host retains previous configuration and a per-environment rollback at
`/var/lib/pank-agent/coloc1213/colocdeploy.py`. From that directory, the
arguments are `dev rollback` or `prod rollback`. Verify the active release
and idle state first. Restarting either unit clears only its in-memory index.

### Background retrieval follow-up

During the first warm-up, CFTR splicing sometimes acquired a coloc edge during
enrichment without executing a GWAS lookup. The second release repeats the
verification instruction in enrichment and in the model-facing response when
a graph query actually returns a coloc edge. This leaves the plan, tool
execution, confirmation and evidence selection protocols unchanged.

Final effective core on dev and production
`8439ab8386c2905d79f7a800b0a6609eb2d388086eb7679c574b9ab040349ea2`.
Formatter hashes are unchanged from the preceding rollout. To roll back this
increment only, the host directory is `/var/lib/pank-agent/coloc1213b` and
the script is `colocdeployb.py` with the same site and rollback arguments.
Always check which increment is active before a rollback.

### Paired molecular and GWAS verification

For each colocalization comparison, request both recorded molecular and trait
lead memberships. Selected results now show missing variant/endpoint/signal
combinations to the model. One reminder at enrichment finish allows retrieval
or explicit disclosure of gaps. The agent still chooses queries and evidence.
The reminder recognizes rsIDs and the PanKbase credible set ID convention.
It cannot guarantee coverage of missing source data or all variant formats.

Active query core on both hosts
`90ef053ff71d1fefede8335de0115a0dc844d77ce5b4049360cb833162dec42f`.
Rollback from /var/lib/pank-agent/both1213 with bothdeploy.py and the site
argument followed by rollback. Dev then has the prompt-only stage, reversible
from /var/lib/pank-agent/paired1213 with paireddeploy.py dev rollback.
Check active paths and idle state before rollback. Rewarm after restart.

### Superseding release · final related-edge check

The selection and model reminders introduced by 0981a4a have been removed.
The preparation loop, enrichment prompt and formatter match 363982d.
After enrichment has finished, inspect the selected graph once for explicit
SIGNAL_COLOC_WITH lead references. Only query missing memberships via the
existing read-only pattern compiler. Check endpoint, credible set suffix,
molecular subtype and tissue when recorded. Preserve source IDs and append
verified records as context through the normal evidence handoff. No recursive
expansion, model call, blocking failure or eligibility requirement is added.
Audit events use origin related_edge_check. Limits are 16 distinct lookups,
20 rows per lookup, 2 seconds each and 5 seconds across the lookup pass.
Missing annotations, non-rsID leads, unavailable lookups and mismatched
records can leave gaps. No placeholder edges are created.

Effective native core
`be72d7b27b5d4711692a144ac82e01fbc3c77d6b68354b3a9dc0a47ec8238758`.
Rollback from /var/lib/pank-agent/gate1213 via gatedeploy.py with the
site and rollback arguments, checking idle state and active version first.

### Splice identifier correction

Keep colons inside molecular signal IDs when removing the PanKbase dataset
prefix. Effective core on both sites is
`38c5c9817372f90022867b8c7c548b2cf27fd1890c277ab21aed463842f45b00`.
Rollback this increment from /var/lib/pank-agent/splice1213 with
splicedeploy.py using the same idle checks and arguments as above.
