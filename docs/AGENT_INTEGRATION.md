# Agent integration

[Manual index](../README.md#manuals) · [CLI and MCP setup](reference.md#use-from-other-ai-agents)

## Version 2.0.0

Offer Fully Cloud AI Processing, Hybrid Intelligent (recommended) and Local Processing Only in that order. Follow the [provider and candidate API](HYBRID.md#agent-integration). Confirm uploads separately. Keep a private per-item review in memory and publish one approved JPEG. Never use a generated appearance to identify a relative. Existing restore, genealogy and MCP callers keep their local contracts. The controls below apply to those callers.

Use an installed skill with a local command runner, an MCP client supporting stdio or a Python host. For Codex and compatible skill hosts, install the runtime and use `photo-restore install-skill ~/.codex/skills` for a new installation. A Claude desktop client with local MCP support can use the [server configuration](reference.md#mcp-server) with a dedicated photo root. A remote chat by itself has no local filesystem.

Ask for processing mode, color choice and strength, known hues, facial treatment and any confirmed later markings. Explain that Expert requires individual visual review of every photograph. Local Intelligent holds flagged work when used with a session. A hold never counts as a saved image.

## Python host

```python
from threading import Event
from photorestoration import ReviewSession, ReviewRequired, restore

stop = Event()
queue = ReviewSession(128)
try:
    result = restore("scan.tif", "view.jpg", session=queue, cancel=stop,
                     processing="intelligent", thorough=True, compact=True,
                     colorize=True, color_strength=2)
except ReviewRequired as hold:
    key = hold.report.get("pending_id")
    print(hold.report["reasons"])
    if key:
        preview = queue.preview(key)
```

Keep a held session alive. Obtain consent before sharing a preview. After individual review, use `queue.approve(key, visual_reviewed=True)` only for that decision. Otherwise discard with `queue.clear()`. A missing key can indicate a candidate too large for the queue. Rerender with adequate memory. Call `stop.set()` from a separate control thread for cooperative cancellation. An active native call may finish before the next checkpoint.

`review_stream(jobs, group_models=True)` groups compatible option sets and can change order. Match by returned source, never position. A job is a source, unique destination and options dictionary. Pass an Event as cancel inside each options dictionary if needed. Keep the default order when sequence matters. A subsequent render can already be running at the time of a hold.

## Genealogy

Follow the [genealogy contract](reference.md#ai-genealogy-research-assistant). Check authorization, living-person privacy, sensitive identifiers and publication rights separately. Keep the original citation and inventory linkage. Record restored and inferred details as derivative work. Never infer a person's name from the model or automatically edit a tree.

## [RapidRetouch 2.1.0 integration](RAPIDRETOUCH.md)

Use `rapidretouch="auto"` or `"off"` with the Python restoration or hybrid candidate API. Check the stage report before describing any visible treatment. Do not export competing trials.

## Album metadata in 2.2.0

[Album export](ALBUM_METADATA.md) embeds filename captions and keywords on restoration derivatives. Check for private names and addresses before sharing. Use `--no-album` for sensitive filenames. Verify full dates against records and treat noon as a placeholder. Confirm that retrofit preserves compressed image bytes and creates no extra files.
