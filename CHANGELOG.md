# Changelog

Version numbers follow [Semantic Versioning](https://semver.org/). Dates are YYYY-MM-DD.

## [2.2.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v2.2.0) (2027-01-01)

- Embed filename titles, captions, keyword hints, complete dates and restoration history in the single JPEG across restoration routes.
- Add `--no-album` for privacy and keep archival conversion free of filename metadata.
- Add an offline album preview and lossless metadata update for existing untagged cloud derivatives.

## [2.1.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v2.1.0) (2027-01-01)

- Add an optional pinned RapidRetouch source installer, isolated portrait worker and automatic eligibility checks for Hybrid Intelligent and Local Processing Only.
- Protect landmarks, respect manual locks and skip mismatched face counts in Hybrid. Keep Fully Cloud unchanged.
- Report applied crops, timing and skip reasons. Bind local receipts to the active portrait revision. Add [technical guidance](docs/RAPIDRETOUCH.md) and comparison tests.

## [2.0.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v2.0.0) (2027-01-01)

- Change the interactive menu to Fully Cloud AI Processing, Hybrid Intelligent (default) and Local Processing Only. Retain explicit local API and review flags.
- Add offline routing, optional bounded provider calls, whole-frame reference checks, damage-sensitive color and repair blending, source and reference face protection, conservative retries and review-bound publication.
- Require individual review of every externally edited result. Keep generative face replacement out of automatic routes.
- Add the [processing manual](docs/HYBRID.md), privacy guidance and synthetic regression tests. Upgrade the package and skill together. Existing integrations should keep passing explicit local review options.

## [1.10.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.10.0) (2027-01-01)

- Reuse CPU verification sessions, cache compiled Core ML models and check multiple tiles with full CPU replay on disagreement.
- Coordinate memory, idle eviction, cancellation and local processing. Report stage timings and decoded JPEG differences.
- Inspect color patches, clothing, skin, clipping and confirmed swatches. Retry residual damage inside verified selections.
- Expand quality regression tests and engineering manuals. Keep one quality-100 4:4:4 sRGB JPEG per completed photo.

## [1.9.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.9.0) (2027-01-01)

- Accelerate Apple silicon deblurring with fixed Core ML tiles, a first-tile CPU comparison and CPU fallback. Add local hardware timing with `photo-restore tune`.
- Adapt inference threads and model retention to the computer, prefetch the next batch input and overlap local review with independent work.
- Reuse the last eligible guided restoration in a Python ReviewSession. Recalculate changed selections with their feathered boundaries and recheck the full JPEG.
- Add optional adaptive color comparison and a Python review stream. Full color comparison stays the default.
- Keep every original intact and publish one quality-100 4:4:4 sRGB JPEG per completed photo.

## [1.8.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.8.0) (2027-01-01)

- Preserve brightness detail across automatic text masks without pasting back rectangular patches of scan color.
- Reduce isolated blue spill using local facial color evidence in Thorough mode. Preserve inferred color during gentler face retries and flag source color fallback.
- Add single-photo guides for feathered color regions, pale paper dust, dark fabric specks and faded prints through the CLI, Python and MCP.
- Require closer inspection of flagged areas in the agent workflow. Keep one quality-100 4:4:4 sRGB JPG per completed photo.

## [1.7.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.7.0) (2027-01-01)

- Add independent on-device comparisons, optional offline Qwen and SmolVLM advisors for Apple silicon, a local approval window, issue crops and compact reports.
- Evaluate likely folds, texture, reflective edge artifacts, possible fingerprints and fine facial detail. Add explicit matching of patterned borders and grain-aware fills.
- Score up to three extra regional color trials. Support shared object palettes, separate region strength, and checks for color changes at real edges.
- Reuse model sessions with a memory budget and offer a no-write pilot with prior-output comparisons and one or two local workers.
- Retain the original, one quality-100 4:4:4 sRGB JPEG per completed photo, and individual Expert review. Review models are optional and never authorize publication.

## [1.6.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.6.0) (2027-01-01)

- Separate low-risk advisories from review holds. Add strict screening, stage diagnostics, review evaluation and a bounded Python review queue.
- Estimate paper toning by lightness, protect uncertain colors, locally recover channel detail and refine color boundaries. Support negative hints and palette evidence labels.
- Compare masked repairs, measure boundary and texture changes, guard facial landmarks and retry with original detail. CodeFormer now requires an explicit subject index.
- Add private verified restart, read-only source inventory and checksum verification, print soft proof previews, CIEDE2000 metrics and embedded XMP disclosure. No extra output files. Use --no-provenance to omit the disclosure.
- Keep one quality-100 sRGB JPEG per successful photo. Review estimates do not establish identity, historical color or archival compliance.

## [1.5.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.5.0) (2027-01-01)

- Add Local Automatic, Local Intelligent (recommended default) and Expert Restoration. The picker states that Expert requires individual visual review of every photo.
- Route specific damage and quality concerns to review. Add brief diagnostics, pre-save holds and individual resumption for batch and split results.
- Expose the choices to the skill, CLI, Python, MCP and genealogy bridge. Keep all image processing local and deliver one JPEG per completed photo.

## [1.4.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.4.0) (2027-01-01)

- Thorough mode compares available colorizers in memory, refines subject regions and overlapping detail crops, and checks final color. Apple Vision is optional.
- Preserve surviving color in faded and hand-colored prints. Add bounded color seeds, shared private palettes and authorized reference swatches.
- Add optional two-orientation scratch detection, traced fold shading correction and overlapping LaMa reconstruction on long selections.
- Add real-color round-trip benchmarks, batch intensity warnings and scanning guidance. Photo-specific repair selections now require individual commands.
- Continue delivering one quality-100 sRGB JPEG per photo. Model downloads remain separate.

## [1.3.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.3.0) (2027-01-01)

- Ask for color intensity once after Yes. Recommend Vivid (2.0) alongside Natural (1.0), Rich (1.5) and Maximum (2.5). No skips the follow-up.
- Carry the selection across the job, including batch, split and genealogy workflows. Keep one JPEG per photo.
- MCP callers requesting color without a strength now receive the level question before saving. Pass color_strength=2.0 for Vivid. Scripts piping Yes should send a level on the next line.

## [1.2.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.2.0) (2027-01-01)

- Guide agents through checking installed tools, download consent, authentic faces, later marks and known colors. Add offline model preflight with sizes and checksum checks.
- Repair separate LaMa regions independently. Allow approved annotation strokes to override OCR only in the selected pixels.
- Normalize estimated color, blend DDColor and Artistic on request and adjust color strength with protection for detected faces. Use --colorize --color-strength 2 for vivid results.
- Expose localized repairs, color hints and strength to MCP clients. Keep one high-quality JPEG per photo.

## [1.1.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.1.0) (2027-01-01)

- Ask once per restoration job whether to colorize. Both answers produce only one quality-100 JPEG per photo. Use --colorize or --no-colorize for unattended runs.
- Add verified full DDColor, DDColor Artistic and DeOldify Stable downloads alongside DDColor Tiny. Include color model selection in the CLI, Python API and MCP.
- Add --thorough to check several damage scales and compare additional treatments on family scans. Automated MCP clients should pass a colorize boolean to avoid a question response.

## [1.0.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v1.0.0) (2027-01-01)

First standalone release. Earlier local prototypes were unversioned.

### Added

- Local CLI, Python API, Agent Skills package, optional MCP stdio server and private genealogy derivative handoff.
- Repeat-scan alignment, batch and multi-print processing, negative conversion, slide correction, glare and stain treatment, orientation detection, OCR protection, historical color hints and per-face controls.
- Candidate scoring, facial similarity checks, review flags, reproducible synthetic benchmark and model verification.
- Explicit model setup, provider detection, optional stable release checks and portable CI.

### Changed

- Raised JPEG quality from the prototype's 98 to 100 with 4:4:4 sampling. The one-result rule still applies.
- CodeFormer requires explicit noncommercial opt-in. No model weights ship in this project.
