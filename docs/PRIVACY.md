# Privacy and data flow

[Manual index](../README.md#manuals) · [Model terms](MODEL_REFERENCE.md)

| Boundary | What crosses it | Control |
|---|---|---|
| Local engine | Authorized paths, decoded pixels, face descriptors and candidate JPEG buffers | Scope the job to the intended files. Clear sessions when finished. |
| Local reviewer | Reduced comparison views through a local socket | Set reviewer off when unwanted. Check actual advisor status. |
| Chat or cloud | Host-dependent prompts, paths and previews | Obtain consent for the exact images and service. A chat preview and full scan upload are separate decisions. |
| Storage | One JPEG per finished photo, brief publication temporary files, compiled model cache | Check disk encryption and folder sync policy. Keep the cache separate from the collection. |
| Network operations | Explicit model downloads, package setup, updates and optional public fixture downloads | Check source, terms and digest. Use preflight offline. |

A cloud-backed originals folder can download placeholders during read-ahead. Set PHOTO_PREFETCH=0 to avoid speculative reads. Local processing does not disable iCloud or backups. Logs may contain filenames, review decisions or locations. Use compact reports and remove identifiers before posting a bug.

Source EXIF is omitted from new JPEGs. The image itself, filename, handwriting and optional private job receipt may still identify people. Check sharing rights independently. Ordinary memory release cannot guarantee secure erasure from swap, backups or client history. Never commit private scans, named guides, previews or benchmark logs.
