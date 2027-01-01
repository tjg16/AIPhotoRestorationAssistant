# Restoration architecture

[Manual index](../README.md#manuals) · [Processing choices](reference.md#processing-options)

## Routing and reference engine in 2.0.0

`workflow.main` selects [processing location](HYBRID.md). A scan passes through local screening before any optional provider. `hybrid.plan` uses grayscale contrast, median residuals, highlight coverage and color spread. These are heuristics. A supplied reference explicitly selects reference processing. A local decision enters the established engine below.

`hybrid.schedule` limits concurrent provider calls. Only the main thread reviews and publishes. Reference processing rejects incompatible aspect ratios and weak intensity correlation. Hybrid tests smoothed dense optical flow, keeping simple scaling when strain is high or correlation improvement is small. Local mismatch reduces reconstruction away from damaged areas. The union of both YuNet detections, five landmarks per detection and manual locks protects scan luminance. A feather outside each core blends repairs. Brightness and chroma are treated separately. The cloud-only path retains the provider image and uses registration for verification.

Each candidate includes its decoded quality report. A source digest and candidate JPEG form the review token. Closing the window discards a candidate. Publication rechecks the original, verifies bytes and uses a no-replace hard link. Reference processing is independent of local engine receipts, XMP, MCP and proofing.

## One photo through the system

1. The CLI, Python API and MCP adapter share the parser and engine. The host owns the consent conversation. The genealogy adapter adds a rights check.
2. `engine.run` initializes a fresh report, cancellation context and OpenCV thread budget. A job identity binds source bytes, version, model set, region and processing options. A private receipt can allow verified reuse.
3. `render` validates options, loads the oriented scan, applies requested geometry and aligns reference data. It prepares face, OCR and manual protections. Damage work precedes color inference.
4. `enhance.restore` ranks treatments. `tiles.deblur` can propose a candidate. `color_stage` compares inferred colors, applies eligible corrections and resolves a private palette. `finalize` applies the individual guide, protection and requested output geometry.
5. `encode_stage` builds the JPEG in memory. The decoder, face guard, tone checks and review policy inspect the actual candidate. A failed hard check blocks publication. A review hold is a separate state.
6. `publish` verifies a temporary file, rechecks source identity and links the finished file without replacing an existing name. The temporary name is removed in a finally block. A sudden power loss may leave temporary data.

## Ownership and concurrency

The inference pool retains ONNX sessions. A ReviewSession owns its pending bytes and the most recent eligible edit buffers. Close it with `clear()`. A weak registry lets model eviction account for review memory without owning the photos. A process lock protects the temporary OpenCV thread setting. Hosts should serialize calls or isolate workers in processes.

The CPU checks selected accelerator tiles. A disagreement discards the whole proposed deblur and runs it on CPU. Independent subject detection can run during color inference. The optional offline advisor sees reduced views and can flag concerns. It cannot approve a candidate.

## Extension points

Keep image operations deterministic where possible. Add opt-in effects to parser validation, job identity, agents and tests. Register weights with their digest and upstream terms. Add stage timing through `runtime.phase`. Include the change in the [regression suite](QUALITY_ASSURANCE.md) before enabling it by default.

## [RapidRetouch 2.1.0 integration](RAPIDRETOUCH.md)

The portrait adapter sends eligible RGB crops and YuNet landmarks through private pipes to a separate worker. Hybrid runs it before encoding the first candidate. Local runs it before tint, protection and enlargement. The local receipt includes the active revision.

## Album metadata in 2.2.0

[Album export](ALBUM_METADATA.md) embeds filename captions and keywords on restoration derivatives. Check for private names and addresses before sharing. Use `--no-album` for sensitive filenames. Verify full dates against records and treat noon as a placeholder. Confirm that retrofit preserves compressed image bytes and creates no extra files.
