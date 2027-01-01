# AI Photo Restoration Assistant

**Restore family photographs with Hybrid Intelligent, cloud AI or local processing. Keep the original and get one high-quality JPG per finished photo.**

[![Portable tests](https://github.com/tjg16/AIPhotoRestorationAssistant/actions/workflows/test.yml/badge.svg)](https://github.com/tjg16/AIPhotoRestorationAssistant/actions/workflows/test.yml)
[Release v2.2.0](https://github.com/tjg16/AIPhotoRestorationAssistant/releases/tag/v2.2.0) · [Changelog](CHANGELOG.md) · [Technical reference](docs/reference.md) · [Agent skill](photorestoration/ai-photo-restoration-assistant/SKILL.md) · [MIT license](LICENSE)

Use the assistant to repair a damaged print, prepare a family album for sharing, or create a viewing copy for a genealogy project. It compares treatments in memory, checks faces and fine detail, and can hold difficult photos for review. Colorization is optional. You can use a terminal, Python, or an AI agent.

| Original scan | Restored with estimated color |
|:---:|:---:|
| [![Dorothea Lange’s monochrome photograph of a mother and her children](docs/examples/migrant-mother.jpg)](docs/examples/migrant-mother.jpg) | [![Restoration with estimated blue clothing, warm skin tones and the original frame](docs/examples/migrant-mother-restored.jpg)](docs/examples/migrant-mother-restored.jpg) |

*Dorothea Lange, Migrant Mother, Nipomo, California, 1936.* [Library of Congress, FSA 8b29516](https://www.loc.gov/pictures/collection/fsa/requests.html) · [Public-domain record](https://commons.wikimedia.org/wiki/File:Lange-MigrantMother02.jpg). The right image was produced locally with v1.9.0, Thorough processing and Rich color. The clothing colors are estimates. Open either image to check faces, hands and the negative border.

## Automatic album captions in 2.2.0

Each new restoration carries a title, description, IPTC caption, filename-based keywords and treatment history in its single JPEG. Complete dates support timeline sorting. Partial dates stay in the caption. EXIF uses noon for an unknown time. A file named `Family Picnic - May 2 1950-cloud.jpg` gets the caption **Family Picnic - May 2 1950**.

**Privacy change**. Names and other details in filenames travel with the picture. Use `--no-album` for private filenames. Archival conversion keeps its previous behavior. For older cloud copies, preview with `photo-restore album "/path/to/Cloud" --colorized` and add `--apply` to embed without recompression. See [album metadata and Google Photos](docs/ALBUM_METADATA.md) for limitations and verification.

## Processing options in 2.2.0

| First choice | How it works | Review |
|---|---|---|
| 1. Fully Cloud AI Processing | An authorized image editor restores the whole frame. Local checks and JPEG export follow. | Every photo |
| **2. Hybrid Intelligent (recommended default)** | Screen locally, use cloud help selectively and preserve original facial detail at scan resolution. | Every cloud-assisted photo and local holds |
| 3. Local Processing Only | Installed models handle restoration without an external image service. | Flagged results locally |

Start with `photo-restore process scan.jpg -o finished/scan.jpg`. The menu defaults to Hybrid. A cloud route needs an authorized host editor, an existing matching edit or a trusted provider you configure. Choosing a route never uploads an image by itself. FLUX is excluded from automatic restoration. Generative edits can change faces and clothing. Inspect every subject before accepting the result.

[Processing guide and examples](docs/HYBRID.md) · [Cloud privacy](docs/PRIVACY.md) · [Test protocol](docs/BENCHMARKS.md)

## RapidRetouch portrait finishing

Hybrid Intelligent and Local Processing Only can gently even skin tone, reduce shine and adjust facial lighting using [RapidRetouch](https://github.com/crispin81/RapidRetouch). Fully Cloud is unchanged. The assistant protects facial landmarks and skips unreliable detections. Portrait processing cannot recover lost facial detail.

After installing the assistant, run `photo-restore rapidretouch status`. To opt in, review the [setup and terms](docs/RAPIDRETOUCH.md) and run `photo-restore rapidretouch install`. The separate source download is about 166 KB. No additional model weights are needed. The default `--rapidretouch auto` applies it to eligible faces when installed. Use `--rapidretouch off` for comparison. [Read the five-photo results](docs/BENCHMARKS.md).

## Contents

[Quick start](#quick-start) · [Review choices](#review-choices) · [Features and uses](#features-and-uses) · [Examples](#before-and-after-examples) · [Workflow](#restoration-workflow) · [Quality checks](#quality-checks) · [Standards](#standards-and-preservation) · [Models](#model-comparison) · [Hardware and speed](#hardware-and-speed) · [Agent integrations](#agent-integrations) · [Manuals](#manuals) · [FAQ](#faq)

## Quick start

### With an installed AI assistant

Replace the paths in this request with your own. Start with one photograph.

> Restore “Family scans/portrait.tif” using Hybrid Intelligent. Preserve expressions, handwritten dates and the original tones. Save one JPG in “Finished”. Ask before any upload, preview sharing or model download.

For estimated color, say “Preserve expressions and handwritten dates. Use Vivid colorization.” Include known details such as a tan uniform. If you leave color undecided, the skill asks once for the job and asks for a strength only when you choose Yes.

### From a terminal

Use 64-bit Python 3.11 or later with compatible wheels. Python 3.11 or 3.13 is a good starting point. Install in a virtual environment. For Windows, follow the [PowerShell setup](docs/reference.md#windows-powershell).

```sh
git clone --depth 1 https://github.com/tjg16/AIPhotoRestorationAssistant.git
cd AIPhotoRestorationAssistant
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[mcp]"
photo-restore doctor
```

Review the [model terms](#model-comparison) before downloading. The following example explicitly uses local processing. The first command below installs the standard models. Replace `scan.tif` with your file path. Quote paths containing spaces.

```sh
photo-restore models
photo-restore restore "scan.tif" --processing intelligent --compact --thorough --no-colorize
```

A completed photo appears beside the source as **scan-restored.jpg**. Use `-o` or `--output` to choose a new JPG in an existing folder. A held photo produces no JPG. See [how to finish a review](#review-choices).

To try estimated color on a folder, start with a pilot and then choose a separate destination. The pilot creates no files.

```sh
photo-restore pilot "scans/portrait.jpg" --processing intelligent --thorough --colorize --color-strength 2 --details
photo-restore batch "scans" "finished" --processing intelligent --compact --thorough --colorize --color-strength 2
```

Batch reads only the selected folder. It skips subfolders, symbolic links and filenames ending in `-restored.jpg`. Each batch output includes the source extension, for example `portrait.jpg-restored.jpg`. For a private resumable job, [enable receipts](docs/reference.md#resuming-and-reviewing-safely) on the first run.

## Review choices

These are optional local engine controls for existing integrations. The first menu selects where restoration happens.

| Processing option | Who reviews the result | Best fit |
|---|---|---|
| **Local Intelligent** | A person or authorized agent reviews flagged photos. Use `--compact` or `--hold-for-review` for a pre-save hold. | Family collections with mixed damage |
| Local Automatic | Software checks only. Warnings can remain in the finished result. | Unattended work where you will inspect outputs yourself |
| Expert Restoration | **Every photograph requires individual visual review.** Thorough processing is enabled. | Irreplaceable portraits, handwriting or complex damage |

For a local comparison, add `--window` to the original command on a desktop with Tk. Check the entire image and enlarge flagged areas. Closing without approval leaves a hold. Exit code `3` indicates held work when no other failure occurred. For a held batch item, rerun only that source with its original options and reported destination. [Review instructions](docs/reference.md#processing-options) explain individual confirmation and retries.

**Treatment** controls how much can change. Faithful is the default. Enhanced compares stronger contrast. Archival creates a minimal JPEG conversion without restoration models. Reconstructed permits selected missing-area repairs. Face reconstruction needs separate authorization and model terms.

**Color** can stay as scanned or use Natural (1), Rich (1.5), Vivid (2, recommended) or Maximum (2.5). Scripts should supply both `--colorize` and the strength. Vivid controls intensity. A dark garment may have several equally plausible colors.

## Features and uses

| Starting material or goal | What the assistant can do | When it runs and what to check |
|---|---|---|
| Boxes of family prints | Process a folder, skip verified work after interruption and keep filenames traceable | `batch`, optional `--resume`. Use a dedicated output folder. |
| Several prints on a flatbed | Separate individual prints into numbered JPGs | `split` on contrasting backing. Check detected boundaries with `--analyze` first. |
| Two scans of one print | Rank scans or align exposures to recover surviving detail | `inventory` or repeated `--scan`. Use the exact same print. |
| Dust and narrow scratches | Find small defects and fill from surrounding texture | Automatic repair, with extra scales and an optional detector in Thorough mode. Check jewelry and fine lines. |
| Folds, tears and damaged borders | Soften illumination bands, borrow matching texture or fill selected gaps | Use `--fold`, `--stroke`, `--mask`, `--patch` or `--border`. Inspect seams. |
| Faded or stained prints | Compare tonal corrections, reduce noise and try deblurring | Automatic selection plus optional `--stains`, `--glare` and `--denoise`. Blank areas contain no recoverable detail. |
| Portraits and groups | Compare faces and preserve expressions without synthesizing faces by default | Check small faces, eyes and hands. Optional `--reference` requires a suitable verified portrait. |
| Military portraits and repeated clothing | Apply known colors and keep related photos consistent | Use an individual `--color-guide`, color hints or a shared palette. Confirm historical colors separately. |
| Captions, dates and later marks | Protect writing, preserve an emblem or remove an approved addition | OCR, `--protect` and selected `--remove-mark` strokes. Review cursive and dates manually. |
| Slides, negatives and tilted prints | Convert film, rotate or correct print geometry | `--film`, `--orient`, `--perspective`, `--rotate` and `--crop`. Check margins. |
| Reprints and gifts | Fit a print size, enlarge or preview a printer profile | `--print-size`, `--scale`, `--dpi` and `--proof-profile`. Check a physical proof. |
| Genealogy and historical collections | Create a separate derivative and return lineage information in memory | `genealogy` after privacy and rights review. Preserve the source citation and original master. |

See [treatment commands](docs/reference.md#choose-a-treatment), [damage-specific methods](docs/reference.md#different-damage-needs-different-treatment) and the [color guide](photorestoration/ai-photo-restoration-assistant/references/color-guide.md).

## Before and after examples

The opening portrait shows full-model comparison. This second example uses the smaller DDColor Tiny model. Look at the sky and grass, then inspect the colored edges around the tripod. Those edges illustrate why a plausible result still needs review.

| Original grayscale image | Restored with estimated Vivid color |
|:---:|:---:|
| [![Photographer at a tripod, grayscale](docs/examples/camera.png)](docs/examples/camera.png) | [![Estimated blue sky and green lawn around the photographer](docs/examples/camera-restored.jpg)](docs/examples/camera-restored.jpg) |

*Camera*, Lav Varshney, [public-domain dedication via scikit-image](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.camera). [Source file](https://github.com/scikit-image/scikit-image/blob/v0.24.0/skimage/data/camera.png). Both comparisons use the original framing. The restored files are direct program outputs. Neither example uses face synthesis.

<details>
<summary>Reproduce both examples from a checkout of the main branch</summary>

Use a fresh output folder. These demonstration commands use Local Automatic, followed by manual inspection. Install the standard models first. The portrait also used the optional scratch and full color models. Differences in providers, weights and OCR can affect the result.

```sh
photo-restore models scratch ddcolor artistic deoldify
mkdir example-output
photo-restore restore docs/examples/migrant-mother.jpg -o example-output/portrait.jpg --processing automatic --thorough --colorize --color-strength 1.5 --reviewer off --compact
photo-restore restore docs/examples/camera.png -o example-output/camera.jpg --processing automatic --colorize --color-strength 2 --color-model tiny --reviewer off --compact
```

The portrait triggered damage and texture warnings. Compare the [Library of Congress source](https://tile.loc.gov/storage-services/service/pnp/fsa/8b29000/8b29500/8b29516v.jpg) with the result before interpreting small details. The project’s MIT license applies to its code. See the linked sources for each photograph’s rights information.

</details>

## Restoration workflow

```mermaid
flowchart TD
    A[Read original and apply orientation and profile] --> B{Treatment}
    B -->|Archival conversion| F[Encode and decode candidate in memory]
    B -->|Restoration| C[Locate faces, text and possible damage]
    C --> D[Compare eligible repairs, tone and sharpness]
    D --> E[Apply requested color and print settings]
    E --> F
    F --> G{Integrity and applicable face checks pass?}
    G -->|No| H[Try gentler face treatment when possible or stop]
    H -->|Retry| F
    G -->|Yes| I{Visual review required?}
    I -->|Yes| J[Hold for individual inspection]
    J -->|Revise from original| A
    J -->|Approved| K[Save one verified JPG]
    I -->|No| K
```

## Quality checks

| Check | How the software evaluates it | What to inspect yourself |
|---|---|---|
| Repair quality | Compares candidate quality, texture, clipping, local contrast and edge halos. Checks residual damage where applicable. | Zoom in on folds, repeated patterns, smooth skies and repaired borders. Look for seams and lost grain. |
| Facial detail | Compares eligible face features, landmark edges and local texture. Can retry a gentler treatment or block saving. | Compare the eyes, hairline, teeth, age, expression and small faces with the source. A similarity score cannot establish identity. |
| Writing and evidence | OCR and stroke heuristics can exclude likely text from repairs. Automatic color masks blend brightness detail. | Check dates, arrows, badges and inscriptions. Keep ambiguous marks until you know their purpose. |
| Color | Scores weak color, extreme saturation, casts, skin anomalies and spill. Can use confirmed swatches and regional corrections. | Compare adjacent people, repeated outfits, skin, shadows and neutral surfaces. A convincing estimate can be historically wrong. |
| Delivery | Reopens the JPEG and checks dimensions, encoding, profile, density and permitted EXIF fields. Checks the source and destination again before saving. | Confirm the correct filename, crop and print size. Keep a separate backup of the original. |

For repeatable tests, `photo-restore benchmark` measures synthetic repair masks and reconstruction error. The [color benchmark](docs/reference.md#scanning-and-checking-reproduction) can compare inferred color with known color originals using CIE76 and sampled CIEDE2000 differences. Keep evaluation photos separate from photos used to tune settings. [Test methods and limitations](docs/reference.md#testing-releases-and-maintenance)

## Standards and preservation

**The original scan is the archival master.** Keep it backed up with its source information. Even the Archival treatment creates a lossy viewing copy. For new scans, consider a lossless high-bit-depth RGB master, a calibrated workflow and enough true optical resolution for the smallest details. The [preservation guide](photorestoration/ai-photo-restoration-assistant/references/preservation.md) covers handling, capture and conservation decisions.

| Standard or practice | What the assistant implements | What remains outside the software |
|---|---|---|
| [FADGI still-image guidelines](https://www.digitizationguidelines.gov/guidelines/digitize-technical.html) | Supports inspection of scans, dimensions, clipping and profile presence. | Capture targets, equipment calibration, measured performance and formal evaluation. No FADGI star rating or certification is claimed. |
| [Library of Congress still-image format recommendations](https://www.loc.gov/preservation/resources/rfs/stillimg.html) | Preserves the input and creates a separate access copy. | Preservation master selection, cataloging, redundant storage and migration. |
| [ICC and sRGB](https://www.color.org/srgbprofiles.xalter) | Converts supported profiles to 8-bit sRGB, assumes sRGB for untagged color, embeds and verifies an output profile. | Scanner and display calibration, wide-gamut masters and physical print proofs. |
| [JPEG encoding](https://www.w3.org/Graphics/JPEG/itu-t81.pdf) | Quality 100, 4:4:4 sampling, default 300 dpi. Full chroma sampling helps retain small colored edges. | Quality 100 is an encoder setting. JPEG remains lossy. Changing DPI alone cannot add detail. |
| [XMP metadata](https://developer.adobe.com/xmp/docs/xmp-specifications/) | Embeds filename captions, keywords, full dates when available and treatment history on restorations. Omits source EXIF, including GPS. | Keep names, captions, original metadata, citations and permissions in your archive. Visible writing and faces can still reveal private information. |
| File integrity | SHA-256 checks for model files, optional backup verification and private resume receipts. | Keep trusted checksums separately. A receipt cannot prove the scene or inferred colors are authentic. |

## Model comparison

The [core and skill](LICENSE) remain MIT. The separate portrait worker offers MIT or AGPL-3.0-only terms. The optional [RapidRetouch engine](LICENSE-RapidRetouch) retains its AGPL license. **Model weights, research code, conversions and runtime components have their own terms.** Check the exact download and upstream license before use or redistribution, particularly for commercial work. The [model manifest](photorestoration/models.py) records download locations and hashes. The [source list](docs/reference.md#models-hardware-and-privacy) links the distributions.

| Model or tool | Purpose and tradeoff | Availability and terms to check |
|---|---|---|
| YuNet and SFace | Locate faces and compare similarity. Small, occluded or blurred faces can be missed. | Standard · [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) and [SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) have separate model directories and licenses. |
| DBCNN | Ranks visual quality alongside structural checks. A higher score cannot verify historical accuracy. | Standard · [ONNX model and data](https://huggingface.co/86Cao/IQA-ONNX-Models) |
| NAFNet | Tests a deblurred candidate. Faster on supported Apple silicon. Excessive changes can be rejected. | Standard · [upstream MIT code](https://github.com/megvii-research/NAFNet/blob/main/LICENSE) and [export](https://huggingface.co/kurzemnieks/nafnet-gopro-onnx) |
| Scratch detector | Finds likely fine damage in two orientations. Fabric and fine lines can resemble scratches. | Optional · [Microsoft code](https://github.com/microsoft/Bringing-Old-Photos-Back-to-Life) and [converted weights](https://huggingface.co/Saimon8420/old-photo-scratch-detection-web) |
| LaMa | Reconstructs selected missing areas. New texture is inferred. | Standard download, reconstructed treatment · [export](https://huggingface.co/Carve/LaMa-ONNX) |
| Real-ESRGAN | Enlarges for display or printing. Check lettering and invented texture. | Standard download, opt-in enlargement · [export](https://huggingface.co/bukuroo/RealESRGAN-ONNX) |
| DDColor Tiny | Smaller color model for limited resources. Can produce color spill. | Standard · [Tiny weights](https://huggingface.co/animateoldphotosai/ddcolor-tiny-onnx) |
| DDColor and Artistic | Full alternatives for faces, clothing and scenes. Can disagree on hue. | Optional · [model zoo](https://github.com/piddnad/DDColor/blob/master/MODEL_ZOO.md) and [exports](https://huggingface.co/facefusion/models-3.0.0) |
| DeOldify Stable | Adds a different color estimate for comparison. Costs another inference pass. | Optional · [upstream project](https://github.com/jantic/DeOldify) and [exports](https://huggingface.co/facefusion/models-3.0.0) |
| CodeFormer | Infers selected facial details. Can alter appearance. Leave off for faithful family history. | Optional · [S-Lab noncommercial terms](https://github.com/sczhou/CodeFormer/blob/master/LICENSE) and explicit acceptance required |
| Qwen2.5-VL 3B | Offline visual advisor for flagged work on Apple silicon. Can miss changes to text. | Optional · [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct/blob/main/LICENSE) |
| SmolVLM 500M | Smaller experimental advisor. Much weaker in the bundled comparison. | Optional · [upstream Apache 2.0 model card](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct) |

The [offline advisor guide](docs/reference.md#offline-vision-advisors-on-apple-silicon) covers the exact quantized downloads, llama.cpp runtime and test results. Advisors can raise concerns. They cannot approve a held photo.

## Hardware and speed

| Situation | Suggested starting point |
|---|---|
| First installation | Use a 64-bit Mac, Windows or Linux machine, compatible Python wheels and a local destination supporting hard links. Run `photo-restore doctor`. |
| Limited memory | Process one photo at a time, use Tiny for color, skip enlargement and set `--reviewer off`. Allow room for full-resolution buffers. |
| Large family collection | Use one persistent process, a small representative pilot and a private resumable batch. Check memory pressure before trying two pilot workers. |
| Apple silicon | Keep automatic Core ML deblurring enabled. Run `photo-restore tune naf color` to compare local providers. |
| NVIDIA GPU | Use a compatible CUDA-enabled ONNX Runtime environment. Check actual providers with `doctor`. CPU fallback is available. |

Allow about **0.8 GB** for standard weights, plus the Python environment and outputs. The three optional full color models add about 2.8 GB. The optional Qwen advisor and projector add about 2.8 GB plus the runtime. Use [preflight](docs/reference.md#guided-review) for the exact models you intend to download.

**Version 1.10.0 on an M4 Mac with 24 GB.** The same five guided restorations took 186.6 seconds versus 195.1 seconds on 1.9.0, 4.3% less elapsed time. Two individual photos were slower. Peak process memory rose by about 967 MiB. Four results matched pixel for pixel and the fifth differed in eight pixels. This warm-cache comparison excludes manual review and final writes. See [benchmark details](docs/BENCHMARKS.md) for conditions and limitations.

The new release reuses CPU verification sessions, caches compiled Core ML models and checks selected tiles for drift. It measures JPEG error, flags possible color blocks, uneven facial and clothing color, lost highlights and residual streaks. The broader line detector only requests inspection. Automatic retries stay inside selected damage.

## Agent integrations

| Interface | How to use it |
|---|---|
| [Agent Skills](docs/reference.md#agent-skills) | Install the runtime and expose the [skill folder](photorestoration/ai-photo-restoration-assistant) to a compatible host. |
| [Python](docs/reference.md#python-api) | Call `restore` from a local application. Use [ReviewSession](docs/reference.md#resuming-and-reviewing-safely) for in-memory revisions and individual approvals. |
| [Model Context Protocol](docs/reference.md#mcp-server) | Start `photo-restore-mcp` with a dedicated access root. Restrict the client to the intended photo folder. |
| [AI Genealogy Research Assistant](docs/reference.md#ai-genealogy-research-assistant) | Verify privacy and rights first. The bridge returns paths, checksums and derivative status. It leaves family trees and source evidence untouched. |

## Manuals

| Task | Guides |
|---|---|
| Restore a scan | [Restoration](docs/RESTORATION.md) · [Colorization](docs/COLORIZATION.md) · [Command reference](docs/reference.md) |
| Protect family history | [Preservation](docs/ARCHIVAL_STANDARDS.md) · [Privacy](docs/PRIVACY.md) |
| Configure a computer | [Performance](docs/PERFORMANCE.md) · [Models](docs/MODEL_REFERENCE.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) |
| Check results | [Quality assurance](docs/QUALITY_ASSURANCE.md) · [Benchmarks](docs/BENCHMARKS.md) |
| Integrate or contribute | [Agent integration](docs/AGENT_INTEGRATION.md) · [Architecture](docs/ARCHITECTURE.md) · [Contributing](docs/CONTRIBUTING.md) |

## FAQ

**Do my photos leave my computer?** Local Processing Only stays local. Authorized cloud editing sends pixels to a provider. Model downloads and update checks use the network. Cloud-synced folders can transfer files through your storage provider. A connected AI host may send prompts or authorized previews to its provider. For local-only inspection, use the desktop window.

**Do I need an AI subscription or paid tokens?** The local engine requires neither. A separate chat or agent service can charge for conversation, visual review and tool orchestration. Local processing still uses your computer's time, storage and power.

**Can I identify relatives or recover their exact eye colors?** Face comparisons screen for changes during restoration. They do not establish names. Use reliable captions and independent records for identification. Treat color as estimated unless supported by a reference.

**Where are my other versions and masks?** The assistant saves one JPG per completed photo. Comparisons and masks stay in memory. Existing files are protected. To change a treatment, start again from the original and choose a new destination.

**Which files can I use?** Batch input supports JPEG, PNG, HEIC, HEIF, TIFF, WebP and BMP. Select a single frame for multipage material. The input limit is 80 megapixels. Neural enlargement is limited to 48 megapixels and print canvases to 80 megapixels.

**What if a photo still looks damaged?** Inspect the flagged area, check the source and trace confirmed damage. If parts of a face or inscription are missing, look for another scan before inferring detail. See [troubleshooting](docs/reference.md#troubleshooting) and [review recovery](docs/reference.md#resuming-and-reviewing-safely).

[Full technical reference](docs/reference.md) · [Testing and releases](docs/reference.md#testing-releases-and-maintenance) · [Report a problem without private photos](https://github.com/tjg16/AIPhotoRestorationAssistant/issues)
