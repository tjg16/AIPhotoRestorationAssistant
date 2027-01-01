# Changelog

Version numbers follow [Semantic Versioning](https://semver.org/). Dates are YYYY-MM-DD.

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
