# Preservation and derivative policy

[Manual index](../README.md#manuals) · [Standards and implementation matrix](../README.md#standards-and-preservation)

## Preserve the evidence

Retain the untouched master, its original metadata, reverse-side annotations, sleeve context and independent backups. Keep catalog identifiers, dates, source, rights and certainty in the collection system. Check fixity after migration. Preserve any existing high-bit-depth or lossless scan.

For new captures consult [FADGI](https://www.digitizationguidelines.gov/guidelines/digitize-technical.html) and [Library of Congress format guidance](https://www.loc.gov/preservation/resources/rfs/stillimg.html). Evaluate resolution, focus, glare, tonal response, targets, profiles and calibration at capture. The tool cannot certify a scanning workflow. A DPI label alone cannot recover detail.

## Verify the viewing copy

The application writes one 8-bit sRGB JPEG at encoder quality 100 with 4:4:4 sampling. Compression can change pixels. Inspect the embedded ICC profile, intended dimensions, orientation, dates and visible borders. Keep the original even for an archival-mode conversion. XMP labels the treatment by default. A color estimate or reconstructed detail must never become documentary evidence.

Private receipts bind outputs to a job for verification. They cannot establish authorship, historical accuracy or consent. A renamed byte-identical scan may be recognized, while edited JPEGs or changed settings require reconciliation. Keep the private master inventory separate from the output folder.

## Album metadata in 2.2.0

[Album export](ALBUM_METADATA.md) embeds filename captions and keywords on restoration derivatives. Check for private names and addresses before sharing. Use `--no-album` for sensitive filenames. Verify full dates against records and treat noon as a placeholder. Confirm that retrofit preserves compressed image bytes and creates no extra files.
