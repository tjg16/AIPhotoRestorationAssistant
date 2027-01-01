# Restoration reference

[Project overview](../README.md) · [First restoration](../README.md#quick-start) · [Model comparison](../README.md#model-comparison) · [Standards](../README.md#standards-and-preservation)

Choose a topic or search for a command option. Run `photo-restore restore --help` for the complete parser reference. The examples use placeholder paths and independent destinations. Always start a new treatment from the original.

- [Performance in 1.10.0](#performance-in-1100)
- [Color and surface repair](#color-and-surface-repair)
- [Local processing in 1.9.0](#local-processing-in-190)
- [Preservation tools introduced in 1.6.0](#preservation-tools-introduced-in-160)
- [Start here](#start-here)
- [Processing options](#processing-options)
- [Color choice and thorough restoration](#color-choice-and-thorough-restoration)
- [Thorough restoration](#thorough-restoration)
- [What happens to a photo](#what-happens-to-a-photo)
- [Choose a treatment](#choose-a-treatment)
- [Use from other AI agents](#use-from-other-ai-agents)
- [Models, hardware and privacy](#models-hardware-and-privacy)
- [Troubleshooting](#troubleshooting)
- [Resuming and reviewing safely](#resuming-and-reviewing-safely)
- [Testing, releases and maintenance](#testing-releases-and-maintenance)

## Portrait finishing in 2.2.0

See [the RapidRetouch manual](RAPIDRETOUCH.md) for setup, eligibility, bypass, diagnosis and controls. Check `photo-restore rapidretouch status` separately from ONNX preflight.

## Performance in 1.10.0

For the local engine only, use intelligent review, Thorough and Vivid for colorized family scans. Keep the default `--color-model auto` to compare all installed color models. One worker can use multiple CPU cores. The engine retains model sessions within a memory budget, scales inference threads to available CPUs and reads ahead up to 32 MiB of the next batch input. Reading a cloud placeholder can trigger a local download from your storage provider. No scans are sent to a model service.

- On Apple silicon, NAFNet deblurring uses fixed 384-pixel tiles with Core ML when available. The first and selected additional tiles are compared with CPU output. Small images can use CPU directly. Excessive drift or an inference failure switches to CPU. Full-image comparison, face safeguards and final JPEG verification remain active. The first run can include compilation.
- With enough available memory, offline visual review can run alongside final quality checks. Python callers can also iterate over `review_stream(jobs)` to review a held image while the next renders. Each job is a tuple of source path, distinct destination and keyword options. Each result contains the source, saved path or None, report and its ReviewSession. Submit only authorized work. One future job may finish even if you stop iterating. Advancing never approves a held image. Keep one stream per process.
- To revise a single guided photo, call `restore` again with the same ReviewSession, source and settings, changing only `color_guide`. Before approval, the last eligible guided restoration can stay in RAM. The cache reuses the pre-guide result, including face comparison data. If only selections change, it reapplies overlapping edits around both the old and new selections and renders that area. Full-image safety checks and encoding still run. Check `reused_restoration`, `reused_color_base` and `guide_bounds` in stages. Use the latest pending ID. Approval or `session.clear()` releases the intermediate cache. Clear the session after the job. Separate CLI invocations start fresh.
- Optional `--color-model adaptive` compares two candidates first and may skip additional models when agreement is high and measured risks are low. Use with Thorough inferred color only. It can change the selected result. Compare pilots before choosing it. It is excluded from the full-quality default.

See [new measurements](BENCHMARKS.md), [capacity and caching](PERFORMANCE.md), [quality checks](QUALITY_ASSURANCE.md) and the [manual index](../README.md#manuals). Use `photo-restore tune naf --profile` for synthetic ONNX provider timings. Pilot details include stage durations. Python streams accept `group_models=True` for optional reordering. Pass a threading.Event as `cancel` to restore for cooperative cancellation.

### Five-photo development benchmark

One local comparison on an M4 Mac with 24 GB RAM took 283.4 seconds on 1.8.0 and 189.8 seconds on 1.9.0, about 33% less elapsed time. Both runs used Local Intelligent, Thorough, Vivid, full automatic model comparison, the same per-image guides and the local Qwen advisor. Timings include rendering, local checks and comparison work, excluding human review and final writes. Model probes ran before the 1.9.0 trial, so a cold start may cost more.

Four decoded outputs were identical across versions. The remaining output differed by an average of 0.042 per channel on a 0 to 255 scale. Changing one color region on that image took 2.14 seconds in the same session. This small trial cannot predict performance or quality on other photos. No family images are distributed.

### Local hardware checks

```sh
photo-restore tune naf color
photo-restore pilot scan.jpg --thorough --processing intelligent --colorize --color-strength 2 --details
```

The tune command uses generated inputs and installed models. It prints first-run and median warm timings, reported providers and differences from CPU. A model may fall back to CPU. No settings or test images are saved. You can also probe `scratch`, `ddcolor`, `artistic` and `deoldify`. Allow time for compilation. Synthetic agreement cannot establish quality on family photos.

Use `PHOTO_THREADS` for a positive thread limit or zero for automatic selection. `PHOTO_COREML` replaces the default deblurring selection with a comma-separated list of optional Core ML models, for example `naf,color`. Extra models are experimental. Compare their results carefully. `RESTORE_CPU=1` disables ONNX acceleration. Set `PHOTO_CACHE=0`, `PHOTO_PREFETCH=0` or `PHOTO_OVERLAP=0` to turn off session reuse, input read-ahead or overlapping work respectively. The review queue remains available.

## Color and surface repair

During colorization, the engine keeps text detail by blending brightness across automatic text masks. This avoids pasting sepia rectangles onto clothing, faces and backgrounds. Explicit `--protect` boxes still preserve original pixels. Face retries first restore brightness detail while retaining the new color. If original face color has to return, check the flagged result for halos. Failed face checks still prevent saving.

Thorough inferred color also checks for isolated cool patches on faces. It uses nearby color from that face only when enough suitable pixels exist. Inspect flagged faces, hairlines, hands, clothing seams and smooth backgrounds at high magnification. Vivid controls strength. It cannot determine a historical uniform color, identify denim or reconstruct missing detail.

### Guide a single photograph

For difficult scans, use the [color guide](../photorestoration/ai-photo-restoration-assistant/references/color-guide.md) to apply a known color, even out a garment, reduce dust on pale paper, target bright specks on dark fabric or adjust a heavily faded print. These options require image-specific assessment. The example below applies a feathered tan ellipse to a hypothetical 1200 by 900 sepia scan. Replace the dimensions and selection with your own. Use `--preview` only in a host that captures the base64 output in memory.

```sh
photo-restore restore scan.jpg -o finished.jpg --processing intelligent --compact --thorough --colorize --color-strength 2 --source-kind sepia --color-guide '{"size":[1200,900],"regions":[[6,23,1,12,[600,480,100,80]]]}'
```

Local Intelligent holds the guided result for individual review. Add `--window` to review locally with a graphical desktop or use the review workflow below. Python and MCP accept the same object as `color_guide`. Batch and split reject shared guides. The guide is supplied in memory and does not create a sidecar. Keep each original and save only one approved JPG.

## Local processing in 1.9.0

**Local engine settings for family scans**. Use Local Intelligent and thorough processing when processing locally. If colorization is wanted, choose Vivid. Start with a small pilot. Choose a new destination for the actual run.

```sh
photo-restore pilot portrait.tif group.jpg outdoor.jpg --thorough --colorize --color-strength 2
photo-restore batch scans finished --processing intelligent --hold-for-review --compact --thorough --colorize --color-strength 2 --resume
```

Replace both color arguments with `--no-colorize` to keep the original treatment. Use `--orient` for eligible sideways scans. All modes use local image processing. The three choices govern visual review. **Expert requires review of every photo.** A chat host may charge tokens for orchestration, tool output or authorized visual review. This project never submits images to a remote reviewer. A local vision model uses its own computer resources.

### Reduce review overhead

- `--compact` enables the pre-save hold for Local Intelligent, suppresses routine successful paths in batch mode and returns counts, signal totals and short exceptions. Keep full diagnostics local by omitting this option and capturing stderr in memory. MCP accepts `compact=true`. The Python API can still populate a detailed report dictionary.
- `--window` lets a person inspect held photos on the computer. It requires Tk and a desktop session. Compare the aligned original with decoded output, switch to grayscale or inspect the proposed problem area. Only the explicit review button saves a JPEG. Closing or pressing Escape leaves that photo pending. Automatic processing has no review window. A command waiting for a person should run in an attended session.
- `--focus-preview` on one restore command emits only a base64 768 by 384 before/after comparison on stdout. It uses the suggested crop if available or the entire aligned frame otherwise. No file is saved. Keep it out of logs. An agent needs permission before bringing any preview into chat. Use full-frame review for context and for Expert. Continue to confirm individual decisions only.
- The assistant compares remaining edge structure, checks for texture changes around eyes, mouth, ears and hairline, and measures color spill away from real edges. Small-face and identity checks remain active. No detector establishes that a specific detail is genuine. Never use a result to prove a person's identity.

### Offline vision advisors on Apple silicon

No language model is required. `--reviewer auto` uses an installed Qwen advisor for flagged work and Expert when memory allows. `--reviewer off` skips language inference. Explicit `qwen` or `small` requests a comparison even on routine restorations. Missing or failed explicit requests produce a review reason. No automatic downloads. Review setup retains weights and the runtime under the model directory in `reviewer`. Setup verifies pinned downloads. Inference uses an offline llama.cpp child process on a private Unix socket, with no TCP listener, user interface or stored image files. The runtime stays available within the job. Use a dedicated, trusted model directory.

```sh
photo-restore reviewer install qwen
photo-restore reviewer install small
photo-restore reviewer benchmark small qwen
```

Only install selected models after checking their terms and approving downloads. [Qwen2.5-VL 3B Q4](https://huggingface.co/ggml-org/Qwen2.5-VL-3B-Instruct-GGUF) and its projector total about 2.78 GB. [SmolVLM 500M Q8](https://huggingface.co/ggml-org/SmolVLM-500M-Instruct-GGUF) and its projector total about 546 MB. The shared [llama.cpp runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13885) is about 18 MB compressed. These separate third-party artifacts are not included in the MIT package. Other platforms retain local numerical checks and the optional Tk review window.

In the bundled 12-pair synthetic comparison on an M4 Mac, the revised prompt produced 9 exact labels with Qwen and 1 with SmolVLM. Qwen missed changed lettering and misclassified two defects. These are development examples used in prompt selection. They do not estimate accuracy on family photographs. SmolVLM is experimental. A language model may add a concern but can never clear an existing hold or replace Expert review.

### Repairs and color consistency

- Thorough mode looks for paired light and dark fold lines, joins short gaps in corroborated cracks, and tests a restrained illumination correction away from protected regions. A proposed or corrected fold is flagged. Repeating print texture, fingerprint-like ridges and reflective edges are advisory clues. They can be real details. Do not automatically erase them. Select irregular tears with strokes or masks. A local grain candidate can compete on sufficiently large manual fills.
- For damage in a repeating decorative border, add `--border` to a single-photo stroke or mask. It requires matching intact material on both sides and refuses uncertain corners. Use the original's oriented coordinates. Review the repeat before saving.
- Inferred color can undergo up to three additional regional trials for faces, boundaries and shadows or highlights. Only measured improvements survive these trials. Existing tone selection, color ranking and hard face retries are separate. Use `--region-gains 0.95 1.1 1` to adjust relative saturation for face, approximate clothing and remaining scene respectively. Values range from 0.5 to 1.5. These geometric masks are estimates. Default gains are neutral.
- For more precise separation, provide confirmed object seeds in the existing palette. The software grows a connected region within a radius using edges and tonal similarity. Reuse an anonymous key only on confirmed repeats. Supported categories are skin, hair, clothing, uniform, white, vegetation, building, vehicle and background. White fabric seeds require bright material. A shared color can come from a verified sample or explicit RGB. A material label alone never assigns a historical color.

```json
{
  "colors": {"coat": [52, 65, 88]},
  "evidence": {"coat": "plausible"},
  "objects": {
    "first.jpg": [["coat", "uniform", 140, 210, 42]],
    "second.jpg": [["coat", "uniform", 220, 315, 60]]
  }
}
```

Use anonymous, private JSON with `--palette env` and `PHOTO_PALETTE` or pass the dictionary in Python or MCP. The example is illustrative. Check real clothing and vehicle colors against appropriate period evidence before assigning them.

### Pilot and performance

`photo-restore pilot` accepts 1 to 12 explicit photographs followed by rendering flags. It runs the full checks without publishing outputs. Include a mixture of faces, wear, lighting and clean controls. Add `--details` for local per-case measurements. Repeat `--baseline DIR` to compare clipping, tonal span and edge energy with earlier JPEGs by exact filename or the two standard restored naming patterns. Missing or ambiguous matches return null. Check that filenames actually refer to the same prints. These measurements do not prove preference or fidelity. A pilot cannot approve a final render.

Use one worker by default. Compare `--workers 2` in a pilot only if enough memory is available. Two processes can duplicate large models. Check the largest worker peak, elapsed time and system swap. The coordinator peak alone excludes children. ONNX sessions are reused within a memory budget when file identity is unchanged. Set `PHOTO_CACHE=0` to disable the additional cache. A Mac can use Apple Vision foreground masks and Core ML for compatible enlargement. Other stages can remain on CPU. Never assume that all inference runs on a GPU.

## Preservation tools introduced in 1.6.0

**Keep the original and get one finished JPG per photograph.** The engine includes checks for damage, color and faces, a private way to restart interrupted batches, and a short disclosure inside the JPEG. No database, face index, sidecar, separate preview or second export is required. All new runtime features work without a cloud account. The [preservation guide](../photorestoration/ai-photo-restoration-assistant/references/preservation.md) covers care of prints, scanning, evidence, private backups, testing and further research.

| Task | How to use it |
|---|---|
| Evaluate alternate scans | Run `photo-restore inventory first.tif second.jpg`. The JSON uses zero-based input indices, dimensions, profile presence, clipping, a focus estimate and SHA-256. Inspect borders and handwriting before relying on the ranking. Grain can raise the focus score. |
| Verify a backup | Run `photo-restore verify backup.tif --sha256 DIGEST` with a previously trusted digest. A mismatch returns status 1. Neither command creates files. |
| Preserve small details | Repeat `--protect LEFT TOP RIGHT BOTTOM` in pixels after geometry and before scaling. Protect dates, signatures, badges or other details the detector could miss. The right and bottom bounds are exclusive. |
| Replace a damaged strip | Add `--patch DX DY` to a single photo with a stroke or mask. A positive offset selects donor pixels to the right or down in the oriented input. Compare a trusted neighboring area with the normal fill. Mismatched or overlapping donors are rejected. Use only on confirmed background texture. |
| Keep a color inside an object | Add `--exclude-hint X Y RADIUS` for neighboring objects that a positive hint might reach. Multiple exclusions are allowed. Neither seeds nor exclusions are saved as masks. |
| Inspect a print | Combine `--preview --proof-profile PAPER.icc` with the intended options. The local printer profile is used only in memory for this preview. Compare a physical proof separately. |
| Inspect processing | Omit `--brief` or pass a mutable `report={}` to Python. Read the stages, warnings and advisories. Genealogy and MCP return the review object. |

## Start here

Use a 64-bit Python 3.11 or newer with compatible wheels. Python 3.11 or 3.13 is recommended for a new installation. Use a local disk with hard-link support, enough space for the virtual environment and about 750 MB for standard weights. Large scans can take several GB of memory. No paid API or account is required.

### macOS and Linux

```sh
git clone https://github.com/tjg16/AIPhotoRestorationAssistant.git
cd AIPhotoRestorationAssistant
git switch --detach v2.2.0
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[mcp]"
photo-restore doctor
photo-restore models
photo-restore restore "/path/to/scan.tif" --compact
```

### Windows PowerShell

```powershell
git clone https://github.com/tjg16/AIPhotoRestorationAssistant.git
Set-Location AIPhotoRestorationAssistant
git switch --detach v2.2.0
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[mcp]"
.\.venv\Scripts\photo-restore.exe doctor
.\.venv\Scripts\photo-restore.exe models
.\.venv\Scripts\photo-restore.exe restore "C:\Photos\scan.tif" --compact
```

You can also install a downloaded release wheel with `python -m pip install "ai_photo_restoration_assistant-2.2.0-py3-none-any.whl[mcp]"` in a virtual environment. Omit `[mcp]` for a smaller command-line installation. Run `photo-restore models` after reviewing the terms below. `python -m photorestoration` works in place of `photo-restore`. Optional [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) must be available on PATH with English data. On macOS use `brew install tesseract`. On Debian or Ubuntu use `sudo apt install tesseract-ocr`.

## Processing options

The skill and interactive terminal ask once per job. Press Enter for **Hybrid Intelligent**. The three routes are Fully Cloud AI Processing, Hybrid Intelligent and Local Processing Only. See the [processing manual](HYBRID.md) for process, approval, cost limits and provider integration. The following table covers lower-level local review controls. Agents can pass the choice explicitly. The processing option determines visual review, while `--mode` chooses the restoration treatment and `--thorough` adds local analysis.

| Option | CLI value | Visual review |
|---|---|---|
| **Local Intelligent** | `intelligent` | Only flagged photographs need review. Routine results finish locally. |
| Local Automatic | `automatic` | No agent visual review. Local safety checks and warnings still apply. |
| Expert Restoration | `expert` | **Requires individual visual review of every photo** and enables thorough processing. Allow extra time and AI tokens when using an agent. |

```sh
photo-restore batch scans finished --processing intelligent --hold-for-review --brief --thorough --colorize --color-strength 2
photo-restore restore scan.tif --processing automatic --no-colorize
photo-restore restore portrait.tif --processing expert --no-colorize --preview
```

All three run the restoration models locally. The engine never calls a cloud reviewer. Your agent or a person performs visual review. A host can transmit previews to its provider only under your chosen workflow. Get permission before sharing. Explicit preview commands emit base64 JPEG on stdout. Capture in memory and avoid logging. Each completed photo produces one high-quality JPEG. No sidecars or saved previews.

**How review works.** Intelligent checks include low contrast, soft detail, strong noise, uncertain small faces, complex damage, folds, reconstruction, mark removal and final JPEG color warnings. A color request alone does not trigger review. Failed integrity or face checks still block saving in every mode. Detection is approximate.

The skill, interactive Intelligent selection and MCP use a pre-save hold. For compatibility, unattended CLI and Python calls default to Intelligent with advisory flags unless you request holds with `--hold-for-review`, `--compact`, `hold_for_review=True` or a Python ReviewSession. Expert always holds unreviewed outputs. Use `--brief` to omit routine diagnostics. JSON decisions on stderr include reasons and the pending filename. A held result has no saved JPEG. CLI status 3 means review pending. Other failures take priority in a mixed batch. Completed results stay in place.

Compare the original and an in-memory preview of each held photo, adjust treatment, then repeat **only that individual command** with `--visual-reviewed` after actual inspection. For a batch use `restore` with the pending `-o` path. For split prints include the reported `--region LEFT TOP RIGHT BOTTOM`. Never confirm an entire batch at once. Genealogy keeps its separate `--reviewed` privacy and rights check. Python raises `photorestoration.ReviewRequired` with a `.report` dictionary for a hold. MCP returns `saved=false` with `review`. Both accept `processing` and `visual_reviewed`. Visual confirmation is an attestation by the caller. It cannot be verified by software.

## Color choice and thorough restoration

When a restoration starts, the assistant asks **Would you like the pictures colorized? (Yes/No)** once for the whole job. Answer **Yes** for estimated color or **No** to retain the existing color or monochrome treatment. No does not convert sepia to black and white. After **Yes**, the assistant asks **What level of colorization would you like?** Choose **Vivid (recommended, 2.0)**, Natural (1.0), Rich (1.5) or Maximum (2.5). In the terminal enter a name or strength, or press Enter for Vivid. No skips this step. Your choice applies to the entire job. Each source still gets only one JPG. A new job asks again. Supplying an explicit choice skips the question. Inspection, analysis, archival conversion and explicit monochrome runs skip it too.

```sh
photo-restore batch scans finished --thorough --compact
photo-restore restore portrait.tif --colorize --color-strength 2 --color-model ddcolor
photo-restore restore scan.jpg --no-colorize
```

For a scripted run supply `--colorize --color-strength 2` for Vivid or `--no-colorize` to preserve tones. Noninteractive commands using only `--colorize` retain strength 1.0 for compatibility. Scripts piping Yes to the question must also send the level on a second line. Without a response the normal CLI stops before writing. Older noninteractive genealogy callers that close stdin retain existing tones. The Python API accepts `colorize=True` or `False`, `color_model="auto"` and `thorough=True`. API callers handle the user question. The default Python behavior preserves existing tones.

### Guided review

The installed agent skill checks the local environment and asks before downloading missing software. It groups relevant questions about soft faces, later marks and real colors, using details from the selected photos when you authorize visual review. Keep faces authentic by default. Identify additions such as arrows separately from dates or signatures. Describe known colors in your own words or let the assistant estimate them. Share previews in chat only if you are comfortable sending them to your AI provider. The interactive CLI handles processing, Yes/No and level questions. Other agents should follow the [skill interview](../photorestoration/ai-photo-restoration-assistant/SKILL.md) and pass each decision explicitly.

```sh
photo-restore preflight
photo-restore preflight yunet sface naf dbcnn_model lama ddcolor artistic
photo-restore restore portrait.tif --thorough --colorize --color-model blend --color-strength 2
photo-restore restore print.tif --no-colorize --mode reconstructed --stroke 80 30 85 166 8 --remove-mark 210 110 255 120 5
```

Preflight reads local weights only. Its JSON shows the model directory, OCR availability, verified and damaged models, missing URLs and estimated bytes. Add replacement sizes separately if needed. Python packages are separate. The default check includes full DDColor and LaMa. For a temporary setup, use a temporary virtual environment and set PHOTO_MODELS to a temporary directory throughout. Remove only your temporary setup afterward.

Use the example coordinates only as syntax. Trace the actual damage on each oriented source. Separate LaMa regions keep distant repairs from competing for resolution. Large folds still need manual selection and visual inspection. Reconstructed mode with strokes alone leaves facial synthesis off. Compare in-memory previews before saving. No automatic detector finds every mark.

**Choose a local model.** The standard installation includes DDColor Tiny. For additional color models install the optional weights below. Choose individual names to save space. All three total about 2.83 GB. No model downloads occur during a restoration.

```sh
photo-restore models ddcolor artistic deoldify
photo-restore models --verify ddcolor artistic deoldify
```

| --color-model | When to use |
|---|---|
| auto | First installed model in order of ddcolor, artistic, tiny, deoldify. In standard mode only one runs. Thorough mode ranks the installed options for monochrome and sepia sources. |
| adaptive | Optional Thorough comparison that can stop after two closely agreeing candidates. |
| blend | Mix full DDColor (55%) with Artistic (45%) in memory. Requires both weights. |
| ddcolor | Full DDColor, preferred for a variety of family photos. |
| artistic | DDColor Artistic, an alternative when skin or clothing has an implausible cast. |
| tiny | Small DDColor variant for limited memory. Installed under the model key color. |
| deoldify | DeOldify Stable, an alternate approach with different color estimates. |

Estimated colors are normalized per photograph to temper extreme saturation, smooth uneven face color and reduce casts near white and black. Use `--color-strength 1` for standard, `1.5` for richer or `2` for vivid color (range 0.5 to 2.5). Higher settings favor muted areas and limit the boost over detected faces. Strength is applied before known tints. Use `--raw-color` at strength 1 to bypass normalization. Compare related images visually as the software cannot know whether two people or garments match across frames.

The models predict chroma using a 512-pixel square input. The engine combines it with the restored full-resolution lightness. Color can bleed across boundaries. Treat colors as interpretations, especially for uniforms and eyes. Use --tint for evidence-based adjustments. Standard Yes can recolor an existing color photo. Thorough mode estimates the source type first. Use No to avoid inferred color.

Use **--thorough** for older scans. The detector checks the original, half and third resolution. Extra candidates include local contrast and NAFNet on eligible images unless deblurring is disabled. This takes longer. Safety checks may still choose a lighter treatment. No automatic face synthesis, enlargement or large tear reconstruction is implied.

## Thorough restoration

```sh
photo-restore preflight scratch lama ddcolor artistic color deoldify
photo-restore models scratch
photo-restore restore portrait.tif --thorough --colorize --color-strength 2
photo-restore restore print.tif --thorough --no-colorize --fold 210 60 216 490 21
photo-restore restore tear.tif --thorough --mode reconstructed --stroke 170 40 180 810 12 --no-colorize
```

Check model sources and permissions before installing. The optional scratch detector is a separate 75.4 MB download. Thorough processing uses more memory and can run several inferences per photo. All candidate images, subject masks and comparisons stay in memory. Only the selected JPEG is delivered.

### Different damage needs different treatment

| Condition | Treatment and review |
|---|---|
| Dust and thin scratches | Local fills at several scales. With the optional detector, two orientations plus ridge checks identify likely lines. Detected faces and OCR regions are excluded from the learned mask. Review possible damage boxes in the transformed frame. Use `--scratch-detector on` to require the weight, `off` to skip, or `auto` to use it when installed in thorough mode. |
| Bent paper with detail | Repeat `--fold X1 Y1 X2 Y2 WIDTH` over illumination bands in oriented source coordinates. The interpolated low-frequency layer retains fine texture. Inspect lines crossing eyes or architectural edges manually. It cannot flatten physically displaced geometry. |
| Lost emulsion or tears | Use precise `--stroke` selections or a mask in reconstructed mode. Long connected defects over 620 pixels receive overlapping LaMa passes in thorough mode. Keep facial synthesis off. Review patterns and edges at full size. |
| Faded dyes or hand tinting | Estimate the print type and retain existing color. Mild highlight correction and chroma recovery apply to faded prints. Check the result for casts and clipping. |

Use individual commands for masks, repair strokes, folds, tints and seed coordinates. Never reuse them on unrelated photos. Research informing this approach includes [Microsoft's old photo restoration work](https://www.microsoft.com/en-us/research/publication/bringing-old-photos-back-to-life/), [LaMa](https://arxiv.org/abs/2109.07161) and [Adobe's healing guidance](https://helpx.adobe.com/photoshop/using/tool-techniques/healing-brush-tool.html).

### What is measured

Thorough restoration compares local fills for manual damage. For reconstructed mode with a selected mask, it also evaluates the LaMa result against a local alternative. The repair score combines boundary detail, texture mismatch and conspicuous ridges. Lower scores are preferred. Automatic fills that fail to improve this proxy are discarded. The engine checks changes outside the selected area before global processing. A traced fold adjusts illumination. A truly displaced tear still requires physical alignment, a registered second scan or careful manual selection. Inspect proposed repairs at native scale. Nothing here guarantees recovery of missing detail.

For colorization, the classifier compares hue variation within brightness bands, discounting borders and detected text. An uncertain estimate leaves the existing color in place and raises a review reason. Use a confirmed source type to resolve it. High-depth unprofiled monochrome prints get floating-point tone preparation on the thorough positive-print path. The main restoration models and JPEG still use 8-bit data. Surviving channel detail can improve near-clipped areas of monochrome and sepia prints. Fully clipped areas contain no recoverable detail.

Thorough color inference aligns overlapping local predictions to the scene. Regional disagreement can request review. The engine tests bounded cast and boundary corrections, backs off out-of-gamut chroma and uses each face's own local colors. An explicit palette can still be wrong. Under `evidence` in the palette JSON, map the same anonymous keys as `colors` to `documented`, `reported`, `plausible` or `estimated`. Omitted evidence is unspecified. Link only confirmed repeats and use per-photo coordinates. Exclusions apply to hint propagation only. Use protection rectangles to retain original pixels.

Final checks compare the decoded JPEG against the transformed original. In addition to facial similarity and texture, the engine tests edge agreement around detected landmarks and rechecks face detection. At most two regional retries restore progressively more of the original face, including its original tones when necessary. A persistent similarity or landmark failure stops publication. A lost detection after retries requests review. A small or undetected face still needs human judgment. No identities are inferred.

### Color decisions and subject boundaries

Use `--source-kind auto` with thorough mode, or override the estimate with `mono`, `sepia`, `faded`, `hand` or `color`. A small hand-tinted region and a stain can look similar to the classifier. Check the estimate with `--analyze`. For Yes, mono and sepia infer color. The other three preserve surviving hues with strength adjustments. `--raw-color` bypasses this routing and uses the standard model path.

Automatic thorough inference ranks installed DDColor, Artistic, Tiny and DeOldify candidates by weak or excessive color, neutral casts, face outliers, possible bleed and model agreement. Apple Vision separates foreground subjects on supported Macs with macOS 14+ and Swift installed. Set PHOTO_VISION=0 to disable. Contours and detected faces provide portable regions. These are approximate masks and cannot identify every item of clothing or infer identity. A region can take its color from another candidate. Large images above 850 pixels on the long side and at least 220 on the short side use four overlapping detail crops, except for explicit blend. Full-resolution lightness guides the color boundaries. Each neural prediction still uses 512 × 512 inputs.

The engine limits face color outliers, can retry excessive chroma or bleed, then screens the decoded JPEG. Batch mode flags unusual intensity across three or more results. These checks cannot establish historical accuracy. Confirm questionable results in memory with `--preview` before saving. See [instance-aware colorization](https://ericsujw.github.io/InstColorization/), [edge-aware upsampling](https://www.microsoft.com/en-us/research/publication/joint-bilateral-upsampling/) and [guided colorization](https://richzhang.github.io/InteractiveColorization/) for related techniques. This implementation uses its own heuristics and existing local colorizers.

### Private family color references

Repeat `--hint X Y RADIUS RED GREEN BLUE` to guide a connected region of similar brightness. Coordinates are in pixels after geometry and before enlargement. A boundary with little brightness contrast may need smaller hints. For several photos, reuse an authorized color and map its position per image. Use anonymous keys. The engine never searches a family archive. Example with the Python API:

```python
from photorestoration import restore

palette = {
    "colors": {"coat": [45, 66, 94], "car": {"sample": [20, 30, 40, 50]}},
    "photos": {
        "one.tif": [["coat", 113, 220, 24], ["car", 305, 310, 40]],
        "two.tif": [["coat", 80, 120, 18]]
    }
}
for name in palette["photos"]:
    restore(name, thorough=True, colorize=True, color_strength=2,
            palette=palette, color_reference="authorized-color-print.jpg")
```

Each seed is a key, x, y and radius. Reference samples use left, top, right and bottom in the oriented reference, with the last two excluded. Supply an authorized photo only for sampled colors. This reuses median swatches, never transfers facial features. CLI callers can provide inline JSON with `--palette` or set PHOTO_PALETTE for just the subprocess and pass `--palette env` with optional `--color-reference PATH`. Avoid private values in shell history. No palette is written. MCP uses explicit hint rows and cannot open an additional palette path.

### Scanning and checking reproduction

Use a color-managed scanner with sharpening disabled for a clean capture. Consider 600 optical ppi for small prints and 1200 for tiny details when the scanner resolves them. Capture in RGB even for monochrome and use high bit depth when available. The current working pipeline converts to 8-bit sRGB. Preserve the master separately. Use a calibrated display and a printer profile for print proofing. Changing DPI metadata alone adds no detail. Consult [FADGI](https://www.digitizationguidelines.gov/guidelines/digitize-technical.html) and [Library of Congress handling guidance](https://guides.loc.gov/preserving-photographs/handling) for fragile prints.

Run `photo-restore benchmark --color sample1.jpg sample2.tif` on authorized real color photos. It grayscales each in memory and compares the recovered colors to the source. It reports mean CIE76 color difference, lightness error and available face and edge errors. Lower values indicate closer matches. Face and edge errors are proxies. No benchmark images or reports are saved. Compare across varied examples, especially portraits. A plausible reconstruction can still differ from the true color.

## What happens to a photo

1. Decode the selected source, apply EXIF orientation and convert supported embedded profiles to sRGB. Untagged color uses an sRGB assumption. Select one frame for a multipage scan.
2. Optionally develop film, register scans, repair a specified area, straighten a photographed print, rotate or crop.
3. Assess noise, contrast, faces, fine scratches and possible yellow discoloration. Protect detected faces and likely captions during automatic scratch removal. With Tesseract available, preserve recognized text regions through restoration.
4. Compare eligible treatments in memory using DBCNN, texture, clipping, edge halos and SFace similarity. A conservative treatment may win. Stronger treatment requests can be rejected by these checks. Diagnostics on stderr include the selection and a heuristic review flag. It is not a confidence probability.
5. Apply requested color and size changes. Decode and check the final JPEG before committing it via a temporary file and an exclusive hard link. The temporary file is removed on normal completion or handled failure. Never replace an existing file. The default name is `scan-restored.jpg`. Use `-o /path/new-name.jpg` for a fresh destination in an existing directory.

JPEG is lossy even at quality 100. Outputs are 8-bit and omit source EXIF, GPS and captions stored as metadata. Retain the original as the archival master. Default density is 300 dpi. Density alone adds no image detail. Supported batch extensions include JPG, JPEG, PNG, HEIC, HEIF, TIFF, TIF, WebP and BMP. Source limit is 80 megapixels, neural enlargement limit is 48 megapixels and print canvas limit is 80 megapixels. Actual codec support depends on installed wheels.

## Choose a treatment

```sh
photo-restore restore portrait.jpg --inspect
photo-restore restore portrait.jpg --analyze
photo-restore restore portrait.jpg --mode faithful
photo-restore restore print.png --perspective auto --orient --glare --stains
photo-restore restore negative.tif --film negative --balance on
photo-restore restore slide.tif --film slide --deblur on
photo-restore restore exposure1.png --scan exposure2.png --scan exposure3.png
photo-restore restore torn.jpg --mode reconstructed --stroke 54 80 120 167 4
photo-restore restore family.tif --colorize --tint 42 65 92 128 48 65 103
photo-restore restore wedding.jpg --print-size 8 10 --dpi 300
photo-restore restore --help
```

| Option | Use |
|---|---|
| `--mode faithful` | Default. Moderate tonal and detail correction with adaptive grain retention. |
| `--mode archival` | Minimal conversion without the learned restoration stages. Works without model downloads. Geometry and film conversion still apply when selected. |
| `--mode enhanced` | Include stronger local contrast in the comparison. |
| `--mode reconstructed` | Allows LaMa for selected damage and optional inferred face details. |
| `--mask FILE`, `--stroke X1 Y1 X2 Y2 WIDTH` | Use a matching white-on-black mask or repeat strokes in oriented input coordinates before geometric edits. Ordinary mode uses neighboring pixels. |
| `--remove-mark X1 Y1 X2 Y2 WIDTH` | Repeat for approved later marks only. Overrides OCR inside the stroke. Single-photo operations only. |
| `--no-auto-repair`, `--ocr auto/on/off` | Disable automatic defect filling around fine detail. OCR auto falls back to stroke heuristics. On requires Tesseract. Text protection can override deliberate repairs. |
| `--orient`, `--perspective auto/on/off` | Infer a quarter turn from faces or rectify the outer boundary of a print. Perspective defaults off. On requires a detected quadrilateral. Check borders with --analyze. |
| `--rotate DEGREES`, `--crop L T R B` | Counterclockwise rotation and crop after rectification and orientation. Right and bottom are exclusive. |
| `--balance auto/on/off`, `--denoise`, `--deblur auto/on/off` | Adjust cast, noise and eligibility of the NAFNet candidate. |
| `--glare`, `--stains` | Attenuate diffuse highlights or yellow-brown chroma variation. Cannot see through opaque reflections or reliably separate all mold, stains and real colors. |
| `--scan PATH` | Repeat for well-overlapping scans of the exact same print. Feature registration rejects uncertain matches. Alternate exposures can replace clipped areas and reduce noise. |
| `--film negative/slide` | Approximate negative conversion with channel base estimation or faded slide level correction. Use a tightly cropped scan. No scanner-specific film calibration. |
| `--colorize`, `--bw`, `--tint L T R B R G B` | Choose one color treatment. With colorization, repeat rectangular RGB hints after geometry and before enlargement. Use documented uniforms, date, place or known object colors. The assistant must supply the evidence and coordinates. Colors are estimates. |
| `--scale 2/4`, `--print-size W H` | Neural enlargement, or fit the entire image into an inch-sized print with white padding. |
| `--inspect`, `--analyze`, `--preview` | No output file. Inspect dimensions, analyze to stderr, or send a base64 preview to stdout. Avoid logging previews. |

### Portraits and group photos

Use `--reference clearer.jpg` only with one confirmed person in each photo. The reference guides scoring and cannot supply replacement facial features. The detector can miss faces, especially profiles and small people. The original face comparison applies to detections at least 42 pixels wide. Rejecting a match does not establish who anyone is.

Optional CodeFormer use requires review and acceptance of the [S-Lab noncommercial terms](https://huggingface.co/bluefoxcreation/Codeformer-ONNX/blob/main/LICENSE.txt). After accepting, use the following for a noncommercial restoration.

```sh
photo-restore models face --accept-noncommercial
photo-restore restore group.jpg --analyze
PHOTO_NONCOMMERCIAL=1 photo-restore restore group.jpg --mode reconstructed --faces 0.2 --face-index 2
```

On PowerShell use `$env:PHOTO_NONCOMMERCIAL="1"` for that session. Number eligible boxes from left to right starting at one. Repeat the index for selected faces. Select explicit face indices. Omission stops the job before rendering. The blend is capped at 0.5. Each face is checked independently before comparing combined candidates. Review skin texture, expression, age, marks, jewelry and lettering. Never treat generated detail as evidence.

### Batch and multi-photo pages

```sh
photo-restore batch originals finished --mode faithful
photo-restore split page.tif prints --analyze
photo-restore split page.tif prints
```

Batch scans one directory, skips links and names ending in -restored.jpg, and writes one JPG per supported input to a separate folder. Split expects at least two separate rectangular prints on a uniform contrasting background. Check the boxes first. Each extracted print gets one numbered JPEG. No page copy is made. Touching prints or complex backgrounds may need manual crops. All jobs share the options. A name collision stops the group before processing. Other individual failures return a nonzero exit status and leave successful results in place.

## Use from other AI agents

### Agent Skills

The [skill folder](../photorestoration/ai-photo-restoration-assistant) contains instructions and UI metadata. Install the runtime first, then copy the skill into a discovery directory your host supports. For example, use `photo-restore install-skill ~/.agents/skills` or `photo-restore install-skill ~/.codex/skills`. Choose one location. Existing directories are protected. Restart or reload the client and expose the environment's executable on its PATH. A cloud-only chat cannot access a local photo by filename without a connected tool.

### Python API

```python
from photorestoration import restore

path = restore("scan.png", output="portrait.jpg", mode="faithful", denoise=True)
print(path)
```

The return value is an absolute pathlib.Path. Keyword names use underscores in place of CLI hyphens. Pass lists for repeatable options, for example `stroke=[(5, 10, 5, 50, 2)]` and `scan=["second.tif"]`. Handle validation and file errors before retrying. In a service, keep each request in its own process and restrict file access.

### MCP server

Install the mcp extra. Point an MCP desktop client at the executable in the virtual environment. Substitute real absolute paths. Use a dedicated folder containing only authorized images.

```json
{
  "mcpServers": {
    "photo-restoration": {
      "command": "/absolute/path/.venv/bin/photo-restore-mcp",
      "args": ["--root", "/absolute/path/approved-photos"]
    }
  }
}
```

Windows uses the Scripts directory and photo-restore-mcp.exe. Use `analyze_photo` with a relative photo path to obtain measurements. Use `restore_photo` with the same path and a colorize boolean. When unspecified outside archival mode, the tool returns the Yes/No question without saving. With colorize=true and no strength, the tool returns a second question with a recommended level and a strengths mapping before saving. Ask once and send the answers for every photo, for example `colorize=true` and `color_strength=2.0` for Vivid. Optional controls include color_model, color_strength, source_kind, stroke, fold, remove_mark, hint, tint (use lists of coordinate rows for each selection type), thorough, mode, orient, glare, stains and film. The return includes a relative output path and assessment. No arbitrary command execution, downloads, reference lookup or public HTTP listener is exposed. A client with tool permission can restore files under its root. Avoid untrusted shared folders or links. A host may transmit tool messages to its own service. Review host privacy settings before connecting.

### AI Genealogy Research Assistant

Use both skills together. The bridge follows the 04_Photographs archive convention and does not depend on an account or a modified genealogy checkout.

1. Ask the genealogy agent to review its DIGITAL_ARCHIVE and PRIVACY guides, verify reuse rights, living-person privacy and visible sensitive identifiers including SSNs. Select a permitted master under the project's 04_Photographs directory.
2. Only after that review, run the command below. The flag is a human or agent attestation, not an OCR guarantee.
3. Pass the JSON printed to stdout to the genealogy assistant. It contains relative paths, SHA-256 checksums, version and derivative status. Keep the source citation and asset ID. Only update the existing inventory or display record when separately authorized. Never infer a relationship or identity from the output.

```sh
photo-restore genealogy "/path/Family" "/path/Family/04_Photographs/A012.tif" --reviewed
```

The only created photo is `04_Photographs/Restored/A012.tif-restored.jpg`. Subdirectories are mirrored under Restored. No sidecar, family tree edit, upload, publication or change to source evidence occurs. Sensitive pixels are not automatically redacted.

## Models, hardware and privacy

Weights are separate downloads. The [manifest](../photorestoration/models.py) lists source URLs and SHA-256 digests. Review each provider's terms before downloading or redistributing anything. This project's MIT license covers its original code only. Hashes check file integrity and do not certify training data or licensing.

| Component | Function and source |
|---|---|
| Optional scratch detector | [ONNX conversion](https://huggingface.co/Saimon8420/old-photo-scratch-detection-web) of [Microsoft research weights](https://github.com/microsoft/Bringing-Old-Photos-Back-to-Life) |
| YuNet and SFace | [Detection](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) and [similarity](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) from OpenCV Zoo |
| DBCNN | [Quality model and external data](https://huggingface.co/86Cao/IQA-ONNX-Models) |
| NAFNet | [GoPro deblurring export](https://huggingface.co/kurzemnieks/nafnet-gopro-onnx) |
| LaMa | [Masked inpainting](https://huggingface.co/Carve/LaMa-ONNX) |
| Real-ESRGAN | [Enlargement](https://huggingface.co/bukuroo/RealESRGAN-ONNX) |
| Full color models | [DDColor variants](https://github.com/piddnad/DDColor/blob/master/MODEL_ZOO.md), [DeOldify Stable](https://github.com/jantic/DeOldify) and [FaceFusion ONNX exports](https://huggingface.co/facefusion/models-3.0.0/tree/728b9659bd9691bf32cbf7f61af478d94b7ba81e) |
| DDColor Tiny | [Color inference](https://huggingface.co/animateoldphotosai/ddcolor-tiny-onnx) |
| CodeFormer | [Optional face reconstruction](https://huggingface.co/bluefoxcreation/Codeformer-ONNX), S-Lab noncommercial restrictions |

- `photo-restore doctor` shows platform, provider availability, OCR and weight locations. Override the model folder with an absolute `PHOTO_MODELS` environment variable. By default the OS user data directory for AI Photo Restoration is used.
- `photo-restore models` installs standard weights. For a smaller default setup use `photo-restore models yunet sface dbcnn_model naf`. Add lama, sr or color for the corresponding effects. The dbcnn_data file is included with dbcnn_model. Use `photo-restore models --verify` for all standard files, or name specific files to verify. If a checksum fails, move the suspect file aside and reinstall the affected model. Never bypass the checks.
- Model setup and `photo-restore updates` use the network. The local engine uses installed models. Authorized external editors can send pixels over the network. For an offline computer, transfer a verified environment's weights and compatible wheels through an approved channel. Never place family photos in the source checkout. Tesseract runs locally. Diagnostics may contain paths or bounding boxes. No facial feature database is saved.
- ONNX Runtime uses the CPU by default, Core ML for supported Apple enlargement and Apple silicon deblurring sessions and CUDA when a CUDA-enabled runtime reports it. `RESTORE_CPU=1` disables the accelerated ONNX paths. Reporting a provider does not guarantee GPU use for every operator. NVIDIA users should follow [ONNX Runtime's compatibility instructions](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html) for a matching GPU runtime instead of the CPU wheel. Do not install both in the same environment.
- Tested locally on Apple Silicon. Portable CI exercises packaging, API, MCP, archival output and synthetic tests on macOS, Windows and Linux. Full model tests require weights and are separate. Performance varies by scan size and provider.

## Troubleshooting

- **Existing destination**. Use a different output path. Automatic replacement and silent renaming are deliberately disabled.
- **Hard-link error**. Use a local APFS, NTFS or ext4 output directory. Some removable drives, shares and cloud providers lack support.
- **Face or alignment check failed**. Verify the pair, remove the reference or repeat scan, or use less aggressive treatment. Avoid synthesizing uncertain detail.
- **Text changed**. Check OCR availability and use --ocr on. Handwriting, small inscriptions and non-English scripts need visual review. Use archival mode if fidelity is paramount.
- **Low memory**. Work sequentially, omit enlargement or use a smaller working scan. Keep the original. Restore losslessly captured scans when possible.

## Resuming and reviewing safely

For a private batch, use a dedicated folder and run the same command initially and on restart.

```sh
photo-restore batch scans finished --resume --processing intelligent --hold-for-review --thorough --colorize --color-strength 2
```

`--resume` enables `--receipt`. An embedded job fingerprint covers source bytes, region, processing settings, version and available model revisions. A separate embedded digest checks the JPEG bytes with its own digest slot blanked. A matching JPEG is decoded and checked before reuse, including after a simple rename in a batch. These are integrity checks, not signed credentials. A changed setting, edited file or missing receipt can require reconciliation. Use the same flags, including the hold flag, on individual approvals. Resolve duplicate inputs and preserve manual edits before continuing. Each new invocation enumerates the current directory. Keep a fixed selection in the calling agent if the source folder is growing.

See [album metadata](ALBUM_METADATA.md) for automatic filename captions, keywords, treatment notes, complete dates, the noon placeholder and the local album command. Use `--no-album` to omit filename fields. Source GPS is excluded. `--receipt` adds a linkable opaque job identifier, integrity value and review bit for private use. Omit receipts for sharing. Use `--no-provenance` for no disclosure metadata. It cannot be combined with resume or receipt. Sharing services may strip metadata. Repeat important disclosures in the album description and check filenames and identifying details.

The review report lists screening signals, actionable reasons, advisories, elapsed seconds, available process peak memory and system swap change. Process peak is cumulative and swap is system-wide. Token usage belongs to the host. Stage data includes attempted treatments, measured inputs and outputs, rejected candidates and selected models where applicable. Compare metrics with the visual result. Sharpness, clipping and color change cannot certify improvement. Keep the JSON private and in memory. Use `--strict-review` to escalate advisories. A single moderate cast, noise or softness warning or a weak uncorroborated region away from faces and writing can remain advisory. Serious repairs, face concerns, uncertain color treatment and material disagreement still request review. Expert requires review of every photo.

Python clients can hold the verified JPEG in a bounded queue without a second restoration pass. Use one session per job. Discard cached IDs when instructions change. A full queue evicts oldest candidates. A candidate larger than the cap needs an individual rerender.

```python
from photorestoration import ReviewSession, ReviewRequired, restore

queue = ReviewSession(limit_mib=64)
report = {}
try:
    result = restore("scan.tif", "finished.jpg", session=queue, report=report,
                     thorough=True, colorize=True, color_strength=2)
except ReviewRequired as decision:
    token = decision.report.get("pending_id")
    if token:
        preview = queue.preview(token)  # Local PIL image. Obtain permission before sharing.
        # After actual review of this individual image only, call
        # result = queue.approve(token, visual_reviewed=True)
```

Use `queue.preview(token, box=(20,20,100,100), gray=True)` for an in-bounds detail. Approval verifies the job again and uses the same encoded pixels. Call `queue.clear()` when finished. Neither a review ID nor an image is written to a temporary catalog.

## Testing, releases and maintenance

Run from a checkout with the mcp extra installed.

```sh
python -m unittest discover -s tests -v
photo-restore benchmark
python -m tests.check
python -m tests.color_models
```

The first suite and benchmark run without downloaded weights. The last two commands require standard models. The color check also exercises installed optional color models. The benchmark measures synthetic scratch mask precision, recall, false positives and PSNR for folds, scratches and discoloration. The color benchmark adds sampled median and 95th-percentile CIEDE2000 for the image, faces, near-neutrals and edges. For blinded routing tests, pipe an authorized JSON array into `photo-restore benchmark --ratings`. Each row needs an anonymous event ID in `event`, a `split` of train or test and boolean `strict`, `selective` and `needs_review` decisions. Use independent judgments and include routine passes. The evaluator rejects overlapping events and counts unnecessary referrals and misses on the test split. The new thresholds are provisional until independently rated on representative material. It cannot certify portrait accuracy. Use nonpersonal fixtures when contributing. Do not submit private photos, paths or family data in issues.

`photo-restore --version` reports the installed version. `photo-restore updates` explicitly checks the latest stable GitHub release and reports available updates. It never silently installs code. For an explicit automated upgrade in a dedicated virtual environment, run `photo-restore updates --install`. It accepts newer stable releases in the same major version only and checks the wheel against GitHub’s SHA-256 asset digest before invoking pip. Major upgrades require manual review. Copied skill instructions remain separate. Review [release notes](../CHANGELOG.md), verify the release SHA256SUMS against the wheel or source archive, then upgrade the virtual environment with `python -m pip install --upgrade "PATH_TO_WHEEL[mcp]"` using the actual wheel filename. Reverify models and refresh the skill from the matching release after preserving any local customizations.

Maintainers use [Semantic Versioning](https://semver.org/). Breaking interface changes increment major, compatible features increment minor and fixes increment patch. Update the version in photorestoration/__init__.py, the skill metadata, this README and CHANGELOG.md together. Package metadata reads the Python version. Run tests, build with `python -m build`, verify the wheel outside the checkout, then tag the tested commit as vMAJOR.MINOR.PATCH and publish the wheel, source distribution and SHA256SUMS on GitHub Releases. Never move a published tag. Corrections get a new release.
