# Privacy and data flow

[Manual index](../README.md#manuals) · [Model terms](MODEL_REFERENCE.md)

## External editing in 2.0.0

`process --plan` and existing references need no upload. A provider executable is a trusted program with the permissions of the current user. Confirm service, exact photos, processing terms, cost and retention first. The CLI requires both an explicit provider and `--allow-upload`. It sends a PNG of the oriented frame without EXIF and a restoration prompt. Hybrid caps its long edge at 1800 px. Cloud uses the full frame. The image can contain faces and writing. A host using its own tools must enforce the same permissions. Prefer the desktop review window to avoid terminal capture of base64 previews. See [provider contract](HYBRID.md#cloud-handoff-and-budget).

| Boundary | What crosses it | Control |
|---|---|---|
| Local engine | Authorized paths, decoded pixels, face descriptors and candidate JPEG buffers | Scope the job to the intended files. Clear sessions when finished. |
| Local reviewer | Reduced comparison views through a local socket | Set reviewer off when unwanted. Check actual advisor status. |
| Chat or cloud | Host-dependent prompts, paths and previews | Obtain consent for the exact images and service. A chat preview and full scan upload are separate decisions. |
| Storage | One JPEG per finished photo, brief publication temporary files, compiled model cache | Check disk encryption and folder sync policy. Keep the cache separate from the collection. |
| Network operations | Explicit model downloads, package setup, updates and optional public fixture downloads | Check source, terms and digest. Use preflight offline. |

A cloud-backed originals folder can download placeholders during read-ahead. Set PHOTO_PREFETCH=0 to avoid speculative reads. Local processing does not disable iCloud or backups. Logs may contain filenames, review decisions or locations. Use compact reports and remove identifiers before posting a bug.

Source EXIF is omitted from new JPEGs. The image itself, filename, handwriting and optional private job receipt may still identify people. Check sharing rights independently. Ordinary memory release cannot guarantee secure erasure from swap, backups or client history. Never commit private scans, named guides, previews or benchmark logs.

## [RapidRetouch 2.1.0 integration](RAPIDRETOUCH.md)

The optional installer downloads pinned Python source and its license. Only an explicit installation contacts GitHub. The portrait stage processes crops locally in memory. No exposure of face crops to a new service is required.

## Album metadata in 2.2.0

[Album export](ALBUM_METADATA.md) embeds filename captions and keywords on restoration derivatives. Check for private names and addresses before sharing. Use `--no-album` for sensitive filenames. Verify full dates against records and treat noon as a placeholder. Confirm that retrofit preserves compressed image bytes and creates no extra files.
