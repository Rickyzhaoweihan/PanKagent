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
