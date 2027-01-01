# Portrait processing in 2.1.0

[RapidRetouch upstream](https://github.com/crispin81/RapidRetouch/tree/d6f9a848fa5ba5628239b568777c5be3e7851a8e) · [Comparison protocol](https://github.com/tjg16/AIPhotoRestorationAssistant/blob/v2.1.0/docs/BENCHMARKS.md) · [Processing choices](hybrid.md)

## Setup

Use the same virtual environment as the assistant. Check status first. Only run the install step after approving the download.

```sh
photo-restore rapidretouch status
photo-restore rapidretouch install
photo-restore rapidretouch status
```

The installer retrieves eleven unchanged Python modules and their license from raw.githubusercontent.com. It checks the assembled 166,196-byte source archive against a pinned SHA-256 before installation. The expected revision is `d6f9a848fa5ba5628239b568777c5be3e7851a8e`. Repeated installation verifies the existing archive. Under the data root shown by `photo-restore doctor`, the relative path is `rapidretouch/<revision>.zip`. A checksum mismatch blocks use. Move a damaged archive aside before reinstalling. For offline use transfer the verified archive at that path. No desktop app, GPU package or new model weights are required. The standalone upstream is paused. Revalidate the private engine interfaces and license before updating the pin.

## Controls

| Switch | Behavior |
|---|---|
| `--rapidretouch auto` | Default. Use a verified installation where eligible. Continue without the stage if absent. |
| `--rapidretouch off` | Bypass portrait finishing, useful for conservation or controlled comparisons. |
| `--rapidretouch on` | Require the installation and raise worker errors on the portrait path. Eligibility and review rules still apply. |

```sh
photo-restore process scan.jpg --route hybrid --reference edit.jpg --colorize --rapidretouch auto --window -o finished/scan.jpg
photo-restore process scan.jpg --route local --no-colorize --rapidretouch auto --window -o finished/scan.jpg
```

Choose one route per job. The first example reuses an authorized edited reference. The second needs only installed local resources. Use the same option with `restore`, `batch` or `pilot`. Python callers pass `rapidretouch="auto"` to `restore` or `hybrid.candidate`. Fully Cloud stays unchanged. Local archival conversion, requested facial reconstruction and hybrid structural retries bypass the stage.

## What happens to a face

The existing YuNet detector provides boxes and five landmarks on the scan. Require a complete box at least 70 pixels on each axis, detection confidence at least 0.82, useful eye separation and sufficient contrast. Hybrid skips all portrait edits when original and reference face counts disagree. A missed or incorrectly localized face can still pass numeric screening. Always review faint portraits against the scan.

The host passes eligible RGB crops and landmarks to an isolated Python subprocess in memory. A tapered region inside the face excludes eyes, nose and lips, suppresses strong edges and avoids extreme brightness. The worker calls RapidRetouch's skin tone equalization when color is requested and the sample is suitable, selective shine reduction on bright skin, and light smoothing on noisy skin. It applies gentle lighting correction with the same engine. It never requests reshaping, acne removal, wrinkle removal, replacement eyes, teeth or face synthesis. There is no change to facial geometry. Color-preserving jobs use a common brightness delta across RGB channels.

Manual locks are restored. The worker limits channel changes to nine levels before JPEG encoding. The host rejects excessive mean or peak changes per crop and performs the existing downstream JPEG and structural checks. JPEG compression can affect neighboring pixels. Inspect each eye, hairline, expression and distinguishing mark. Disable portrait processing if it reduces fidelity.

## Diagnostics and privacy

Inspect `rapidretouch` in the hybrid report or local stages. The applied count is the number of changed face crops. Typical reasons for a skip include missing installation, no faces, low eligibility or count disagreement. A failed auto worker leaves the original candidate and calls for review. The processor sends nothing to a service and creates no image files. The existing cloud handoff has separate consent requirements. Keep only the one approved final JPEG.

The core and skill retain MIT terms. The separately executed worker source is available under MIT or AGPL-3.0-only. The optional upstream archive retains its own AGPL-3.0 license. Review [the upstream license](https://github.com/crispin81/RapidRetouch/blob/d6f9a848fa5ba5628239b568777c5be3e7851a8e/LICENSE) before redistribution. The application distribution does not embed the upstream engine.
