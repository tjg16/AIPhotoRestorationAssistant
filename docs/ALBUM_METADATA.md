# Album metadata in 2.2.0

New local, Hybrid Intelligent and Fully Cloud restorations embed album information before final publication. The input basename supplies the caption even when a batch destination includes an extension or a user chooses a different output name. The archival conversion mode retains its private defaults. Original EXIF, GPS, folders and embedded source captions are never copied.

## What travels with the JPEG

| Field | Rule |
| --- | --- |
| Title and description | Strip the extension and one final -cloud, -hybrid or -restored suffix. Keep names, punctuation, place, year and sequence numbers. Write XMP dc:title and dc:description, TIFF description in XMP, UTF-8 IPTC Caption-Abstract, IPTC ObjectName when it fits and EXIF ImageDescription for ASCII. |
| Family keywords | Split the first filename phrase into name-like labels and final words for XMP dc:subject and IPTC Keywords. Terms are search hints and can include relationships or places. Unknown subjects are skipped. No face recognition or family tree lookup. |
| Date taken | Read a valid English month, day and four-digit year or YYYY-MM-DD, alone or after a spaced hyphen. A trailing sequence number is allowed. Write date-only XMP and IPTC fields and EXIF DateTimeOriginal with 12:00:00 as a sorting placeholder. No timezone is inferred. Incomplete and invalid dates remain caption text. |
| Treatment | XMP CreatorTool and Photoshop Instructions record the software and treatment. Short notes also fit IPTC Special Instructions. Existing JPEG comments remain intact. |

For example, `Family Picnic - Sept 14 1948-cloud.jpg` becomes **Family Picnic - Sept 14 1948**. Dates come from the file label and may be incorrect. Retain the original scan and catalog for evidence.

## Existing Cloud derivatives

Run the first command locally to review titles, dates and keywords. Run the second only on an authorized folder of already colorized cloud derivatives. Omit `--colorized` for uncolorized batches. The switch describes past treatment and does no image editing.

```sh
photo-restore album "/path/to/Cloud" --colorized
photo-restore album "/path/to/Cloud" --colorized --apply
```

Only direct `*-cloud.jpg` files are selected. Use a dedicated output directory, never originals. The command checks JPEG quality, profile and sampling, refuses linked files and conflicting APP1 or APP13 metadata, and skips identical metadata. It inserts segments after JFIF without recompression and replaces each file atomically after a byte check. There is no folder-wide rollback. Rerun with the same settings after an interruption. No sidecars or duplicates are created. Existing file checksums will change. Record new checksums in your own archive if needed.

## Privacy and Google Photos

Names, addresses and dates in filenames can travel with the image even after renaming. Review the labels before sharing. Use `--no-album` on new restorations, or Python `no_album=True`, to suppress these fields. Local `--no-provenance` also suppresses disclosure and is incompatible with private receipts. Review tokens cover the embedded result. Recheck captions before sharing a renamed or resumed file.

Upload a dated sample first and check its Info panel and timeline. [Google Photos metadata help](https://support.google.com/photos/answer/15532903?hl=en) describes IPTC support. Import behavior varies. Visible captions under album thumbnails, keyword search and updates to previously uploaded photos are not guaranteed. This tool never uploads an album.
