# Troubleshooting and recovery

[Manual index](../README.md#manuals) · [Resume contract](reference.md#resuming-and-reviewing-safely)

| Symptom | Check | Action |
|---|---|---|
| Command missing or wrong version | Compare the executable path and `photo-restore --version` | Activate the intended environment. Confirm the skill and runtime versions independently. |
| Model unavailable | `photo-restore preflight` | Download only approved components. Investigate corrupt weights before reuse. |
| Slow first frame | `photo-restore tune naf --profile` | Compare warm medians. Check disk space, provider and memory. Keep one process open. |
| System paging | Pilot peak memory and system swap | Use one worker, disable overlap and lower the cache budget. |
| Color missing | Print classification and selected model | Review surviving color. Only specify sepia or mono when confirmed. |
| Face check fails | Compare with a magnified scan | Remove aggressive edits, avoid reconstruction and retry from the original. |
| Hold, exit 3 | Inspect each reported reason | Review that candidate or defer. Never confirm an entire directory. |
| Existing or edited destination | Verify private receipt, source and settings | Preserve the existing file. Reconcile changes or choose a clean destination. |
| Hard link unavailable | Confirm destination filesystem capabilities | Finish on compatible local storage before an authorized transfer. |

## Interrupted run

Use `--resume` from the beginning of a private batch. It enables an embedded receipt. Repeat the same version and options after interruption. Completed matching files can be reused. Held in-memory edits need a fresh render after a process exits. Changed inputs, edited bytes, ambiguous duplicates and unverified JPEGs require reconciliation. Do not delete unrelated temporary files or replace originals. A version upgrade changes the job identity.
