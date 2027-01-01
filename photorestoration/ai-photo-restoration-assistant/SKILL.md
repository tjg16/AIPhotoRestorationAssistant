---
name: ai-photo-restoration-assistant
description: Restore faded, scratched, torn, noisy or blurry photographs and family scans using Hybrid Intelligent, fully cloud or local processing with automatic damage analysis, reference-guided face checks and ranked local treatments. Use for faithful historical photo repair, portrait enhancement, photo colorization, enlargement and print preparation. Deliver one high-quality JPEG per source.
license: MIT
metadata:
  version: "2.2.0"
---

# AI Photo Restoration Assistant

Use the installed restoration workflow for photos the user selects. Keep the source untouched. Save just **one high-quality .jpg per photo**. No extra backup copies, masks, alternate versions, saved previews or reports. Use a separate destination directory for batch work. Return the link and any important caveats in chat. A request for several treatments usually means combine them in that one image. Resolve mutually exclusive requests before saving.

## Choose processing once per job

Ask first **Which processing option would you like?** Show exactly these three choices in this order once per job unless already selected. Recommend 2 and use it for a delegated choice. Wait for an explicit answer when asking.

1. **Fully Cloud AI Processing**. An authorized cloud editor restores the whole image. Every result needs individual visual review. Faces and historical details can change.
2. **Hybrid Intelligent (Recommended)**. Screen locally, request cloud help selectively, protect original face detail and finish locally. Individually review every cloud-assisted result.
3. **Local Processing Only**. Run local models with no external image service. Review holds locally.

Then ask about color and the job details below. Never use FLUX or a generative face model as an automatic fallback. Preserve every subject, presentation, age, clothing, expression, pose and visible writing. If a seated or faded subject is missing from detection, explicitly protect the region. Reject changed people even if measurements pass. Do not use an inferred face as genealogical evidence.

### RapidRetouch in Hybrid and Local Processing Only

Keep the three choices above. Default to --rapidretouch auto. Check photo-restore rapidretouch status before promising portrait edits. If absent, offer optional installation from raw.githubusercontent.com (about 166 KB of pinned engine source including license, retained locally, no extra weights). Only use photo-restore rapidretouch install with approval. No download occurs during restoration. See the [portrait manual](references/rapidretouch.md).

Check the rapidretouch report and distinguish applied, skipped and failed. Never force a missed subject or uncertain face. Compare every changed face with the scan, preserve expressions and personal marks and prefer --rapidretouch off if uncertain. Keep local-only reviews local. Fully Cloud bypasses the stage. Use in-memory previews for comparisons and export just one approved JPG.

### Cloud and Hybrid execution

Use `photo-restore process INPUT --route hybrid --plan --colorize` or substitute cloud and the chosen color flags. Pass complex Hybrid cases through the reference workflow. For local decisions use the local engine below. Run preflight yunet for reference work. Ask for permission for the exact photos and provider before transmitting pixels. Treat chat previews separately. Prefer existing authorized matching references when available. If permission is declined, offer local processing. Never silently switch routes.

Use the host's authorized image editor for a full-frame edit. Preserve all people, inscriptions, geometry and period objects, repair dust and fading, leave uncertain features soft and include the chosen color instructions. For Hybrid use a reduced full frame up to 1800 pixels on its long edge when possible. Limit to two concurrent requests and five per group unless the user chooses a different budget. No automatic paid retries. Keep reference bytes private in memory. Use the [execution guide](references/hybrid.md) for the Python candidate, provider contract, budget and approval flow.

For an existing matching reference use `photo-restore process SOURCE --route hybrid --reference EDIT --colorize --color-strength 2 --preview` with the chosen flags. Capture JSON privately. Check the original and decoded result individually, enlarge faces, count everyone, compare expressions, clothing, dates, hands and straight edges. Resolve warnings and recheck any change. Use --lock for missed subjects, --scratch only on traced damage and --extensive only for severe damage after inspection. For Fully Cloud use --route cloud. Never accept a face count mismatch in Fully Cloud. Repeat with --approve TOKEN -o DEST instead of --preview only for the reviewed result, or use --window locally. Do not run a second local export. All other engine commands and legacy review flags below apply to local work.

### Local engine review controls

Use intelligent holds by default. These are compatibility controls, never a second processing picker. No chat previews for Local Processing Only. Use --window for local review. Obtain separate permission for any other chat preview.

- **Local Automatic**. Pass `--processing automatic --compact`. Do not bring previews into chat. Use existing instructions and local tools for repairs. Report material warnings and failures without escalating to visual AI or asking optional cosmetic questions.
- **Local Intelligent**. Pass `--processing intelligent --hold-for-review --compact` on the first render, including batch, split and genealogy. Routine photos finish locally. For held photos only, inspect the flagged issues and compare authorized source and candidate previews. Handle failed checks separately, retry safely and never bypass them. If visual review is declined, offer local-only completion and disclose its limits.
- **Expert Restoration**. Use `--processing expert` and work individually from the start. Compare each authorized original and its in-memory `--preview`, including people, paper damage, text and color. Tailor repairs to that specific photo and recheck. Every photo needs its own visual review even when no defect was detected. If review is unavailable, leave it pending or let the user choose another mode.

For each held photo the CLI emits JSON on stderr and exits 3 if no other failures occurred. Read all decisions even on partial failure. Use `restore` on that source with the same options, `-o` pointing to its pending destination and any reported split `--region L T R B`. For genealogy keep the managed destination and its distinct rights check. Use `--preview` without confirmation for review. Only after actual individual review, render once with `--visual-reviewed`. Never blanket-confirm a group. MCP returns saved=false and review. Resubmit the same photo with visual_reviewed=true only after review. Keep the one-JPEG rule. Do not claim review for an unattended render.

## Ask about color once at the start

For every new restoration job, before processing, ask **Would you like the pictures colorized? (Yes/No)** Offer Yes and No and wait for the answer. A single answer applies to every photo in the request, across retries, split prints, genealogy calls and separate commands. Never carry an answer to the next job. If the user already specified the treatment, honor it without repeating the question. Inspection, analysis and archival conversion alone need no prompt.

**Only after Yes**, including a request that already asks for colorization, ask **What level of colorization would you like?** Offer these choices in order and wait for the answer.

- **Vivid (Recommended)**, 2.0
- **Natural**, 1.0
- **Rich**, 1.5
- **Maximum**, 2.5

Ask once per job. Skip this follow-up for No or if the user already specified a level. Use Vivid if the user delegates the choice. Apply the selected strength consistently to all photos, retries and previews unless the user requests a change.

For Yes pass `--colorize --color-strength VALUE` on every CLI call. With MCP pass `colorize=true` and the numeric `color_strength`. For a genealogy wrapper without a strength option, use `photo-restore genealogy PROJECT ORIGINAL --reviewed --colorize --color-strength VALUE` after the required review. For No pass `--no-colorize` or MCP `colorize=false` and omit strength. Preserve the original tone, including sepia. Do not substitute `--bw`. Keep one output and disclose estimated colors. Never run multiple file-producing trials.

## Plan with the user before rendering

1. Check the installed command, version and environment first. Use `photo-restore preflight` for offline checksum verification and the model folder, missing URLs, download bytes and damaged weights. For a tailored check use `photo-restore preflight yunet sface naf dbcnn_model` plus only needed keys such as scratch, lama, ddcolor, artistic, color (Tiny), sr or face. Reuse verified models. Skip unnecessary downloads. If software is missing, check local virtual environments before proposing an install.
2. Ask once before any required downloads unless already authorized. List missing components, hosts, approximate total size including separate package estimates, installation path, retention and local inference. Offer **Yes, download** or **No, use available tools** and explain limitations. Never repeat another computer's estimate. Use `photo-restore models KEY ...` only for approved missing weights. Flag damaged files separately before replacement. For a temporary setup use an isolated temporary environment and PHOTO_MODELS folder and remove those after the job. Keep existing installations intact.
3. Use local checks on every image and limit visual inspection to the processing choice above. Check for soft faces, overlaid writing, torn edges, dust, folds, fading and color clues. Only bring previews into chat with permission. If unavailable, ask for descriptions or coordinates and disclose the limits of automatic inspection. Never invent observations. Group the relevant unanswered questions below into one short exchange for this job. Refer to actual filenames and features when available. Wait for replies before committing changes. Reuse explicit instructions across the batch.
   - **How should I treat faces?** Recommend **Keep them authentic**. Preserve softness when detail is missing. Offer inferred reconstruction only with a clear explanation and permission. No `--faces` by default, even when using LaMa for paper damage.
   - **Should I remove these later marks?** Describe each clear added arrow, pen stroke or overlay. Offer **Remove these marks** (recommended for clear additions) or **Keep them**. Preserve uncertain marks, dates, captions, signatures and period lettering. Without approval leave additions intact.
   - For colorization, **Do you know any real colors I should match?** Offer **Use your judgment** or free text about hair, eyes, clothes, vehicles and other objects. Apply known colors consistently across related photos with targeted `--tint` regions. Avoid guessing identities. Honor requested intensity. Keep the chosen intensity when adding known colors.

## Color review and retouching

For flagged work, inspect enlarged crops as well as the whole image. Check faces, hands, hairlines, clothing and pale backgrounds for rectangular patches, blue spill, halos, specks and scratches. Use authorized in-memory crops or local review. A small thumbnail or a clean model score alone is insufficient. If a flagged issue persists, retry from the original before approval. Keep all identity checks active.

For confirmed colors, uneven clothing, severe fading or heavy dust, use the [single-photo color guide](references/color-guide.md). Trace the relevant area on the actual scan. Treat guesses as estimates and never copy coordinates or colors to unrelated photographs. Recheck the affected area at high magnification. Keep guides and comparisons in memory.

## Speed and quality in 1.10.0

Run a representative no-write pilot before large batches. Check stage timings, memory, swap, CPU fallback, review status and decoded JPEG error. Use `photo-restore tune naf --profile` to diagnose provider execution on generated data. Compiled models are cached outside the collection. Under memory pressure use one worker and turn off overlap. Keep CPU verification active. Use Python cancel events at stop requests and --resume from the start for authorized private restartable jobs.

Inspect flagged chroma rectangles, possible clothing discontinuity, facial spill, confirmed color drift, residual streaks and newly clipped tones. Compare the original before tracing a line. Preserve text, true seams and instrument strings. Do not approve uncertain generated faces or claim a cosmetic improvement merely from faster execution. See the [manuals](https://github.com/tjg16/AIPhotoRestorationAssistant#manuals).

Keep the full model comparison for quality-sensitive work. Use one persistent local process for a batch. Leave automatic CPU and memory management, Apple silicon deblurring acceleration and prefetch enabled unless diagnostics show trouble. Use `photo-restore tune naf color` on installed weights for synthetic CPU and Core ML timing. Use `--color-model adaptive` only for an explicitly chosen speed tradeoff after a pilot. Keep full-resolution checks and all required reviews.

For repeated color-guide edits, reuse the same Python ReviewSession before approval. Only the last eligible pre-guide restoration stays cached. Change only the guide, verify the new candidate, and approve its own pending ID. Clear the session after use. For a preauthorized list, Python review_stream can overlap one following render with current review. Do not queue any work awaiting a user decision. On a stop request, cancel further submissions and check any already started work.

## On-device review

1. Prefer full-resolution local work, `--thorough`, one worker, `--reviewer auto` and `--compact`. Recommend Hybrid Intelligent at the first menu. For the local engine use intelligent review holds. Recommend Vivid after Yes. Retain the user's explicit choices. Enable `--orient` on mixed rotations if upright face evidence is appropriate. Colorize only after the user's selection. Never reduce a photo to lower token cost.
2. Before a large or changed workflow, use `photo-restore pilot FILE ... --thorough --colorize --color-strength 2` with up to twelve authorized examples and the actual options. Substitute `--no-colorize` for No. Include previously difficult portraits, small faces, groups, outdoor scenes, uniforms, fading, clean controls and severe damage. Compare approved older output folders with repeated `--baseline DIR`. Capture detailed metrics locally, summarize exceptions only. A pilot writes no pictures and does not constitute Expert approval.
3. Ask before downloading optional reviewer software. On Apple silicon prefer the Qwen advisor if present. Use `photo-restore reviewer install qwen` only with permission for about 2.8 GB of Hugging Face weights and GitHub runtime in the local photo model folder. Local inference uses no cloud service. `--reviewer off` retains deterministic checks. Never send private photos to an alternative provider if a model fails.
4. For a user who wants to inspect locally, use `--window` in a graphical session. It shows held originals and candidates and supports flagged-region and grayscale inspection. A user approval there is individual review. Closing leaves that item pending. Do not open interactive windows for unattended work. Otherwise keep local stage data in memory, show only unresolved issues and get permission for any chat preview. For localized issues first use `--focus-preview` instead of `--preview`. Inspect the full scene if the crop is insufficient. Expert still requires every individual photo. A vision model's opinion never counts as approval.
5. Preserve possible writing, fingerprints, historical textures and ambiguous folds. Review suspected reflective silvering and displaced cracks manually. Select only an intact repeat for `--border` with a manual damage mask or stroke. Use separate, modest `--region-gains FACE CLOTHING SCENE` only on inferred color. Verify hair, hands, ears, eyes, teeth and white cloth individually. For confirmed repeats use a shared palette with `objects` entries keyed by filename, each a list of [color key, material, x, y, radius] seeds. Use documented or reported colors when available. Mark uniform or period references plausible unless specifically documented. No automatic identification of people.

## Preservation and review

- Keep the physical print, untouched scan and viewing copy distinct. For a preservation request read [the preservation guide](references/preservation.md). Treat backup, digitization of backs and recording album positions as separate tasks. Never copy an archive, alter an inventory or run a recurring check without authorization.
- For competing captures run `photo-restore inventory FILE ...` only on named alternatives. Check clipping, true detail, borders and inscriptions before choosing. Verify a known backup with `photo-restore verify FILE --sha256 DIGEST`. Keep checksums private.
- For long local batches use a separate destination and `--resume` from the first invocation. This opts into a private fingerprint in the single JPEG. Explain linkability for copies meant for sharing and omit resume for public delivery. Repeat the same settings for pending jobs. Stop on conflicts, changed originals or user edits. Never duplicate a photo to work around a collision. Hold the confirmed file list fixed when new scans arrive.
- For an intelligent hold, separate actionable reasons from advisories. Use `--strict-review` to escalate advisories when requested. Uncertain print type preserves surviving color. Resolve it before replacing color. Check the actual stage summary for skipped tools, repair residuals, lost faces, contrast and color warnings. A failed identity or integrity check cannot be overridden. Recheck every Expert photo even if the only warning is minor.
- Use `--protect L T R B` after geometry for writing, medals and fragile detail. Use `--exclude-hint X Y R` to stop seed propagation across neighboring objects. Confirm links between exposures. Label each shared swatch documented, reported, plausible or estimated. Do not reuse model estimates as proof. For a displaced tear, align with another scan of the same print if possible. Otherwise request a manual alignment before filling a narrow missing area. Avoid inventing structures.
- Inspect large approved repairs at native scale, toggle grayscale and compare eyes, teeth, hands, lettering, folds and texture. Use local `ReviewSession` for bounded individual previews when supported. Never approve a pending ID without looking at that candidate. Discard cached candidates when preferences change. Respect the preview permission boundary. An in-memory print check uses `--preview --proof-profile PRINTER.icc`.
- Report amounts saved, previously verified, held and failed separately. Mention uncertain repairs, estimated colors and source changes. The JPEG includes a short disclosure by default. Use `--no-provenance` only if requested, without receipts. Return private lineage to an authorized genealogy caller only. Never save an extra report or sidecar.

## Assess and select

Use the installed photo-restore command with absolute paths. If absent, locate the project virtual environment. On a Mac with the original installation check ~/Library/Application Support/AI Photo Restoration/venv/bin/photo-restore. See https://github.com/tjg16/AIPhotoRestorationAssistant for setup. Run photo-restore doctor and photo-restore --version for diagnostics.

```sh
photo-restore restore "/absolute/path/scan.tif" --inspect
photo-restore restore "/absolute/path/scan.tif" --stroke 82 51 85 117 3
```

The second command illustrates a final render. Choose actual coordinates from the oriented photograph. Omit strokes unless damage is confirmed. Inspect the supplied photo if already visible. Keep local photos on device unless the user authorizes sending them to a service, including for model-based visual review. For strictly local work rely on local measurements and user-described defects. Never upload a photo for inference by default. Do not modify family trees or publish photos.

## Thorough review for family prints

Use `--thorough` for historic photos by default. Check the source classification in `--analyze`. If a stained monochrome or sepia image is mistaken for color, set `--source-kind mono` or `sepia`. For genuine faded color, hand-painted prints and surviving color select `faded`, `hand` or `color`. These retain the surviving hues. Honor No and omit color controls. Review uncertain cases with the user before replacing surviving color.

For Yes, prefer `--color-model auto` in thorough mode. Compare the winning scene, local subject regions, boundaries and the final color review. Use an explicit model for a targeted retry. For Expert, check a representative portrait, group and outdoor scene before a large job. Inspect faces, shadows and neutral fabric closely. Verify color around hair, eyeglasses, hands, buttons, uniforms, cars and foliage. A flagged cast can be genuine scene lighting. Compare the same person or object across related prints only when the link is confirmed.

Ask for known colors or an authorized reference. Map confirmed swatches to the same named palette key across related photos or use repeated `--hint X Y RADIUS R G B` on one photo after geometry. Place seeds inside each object away from boundaries. Use small radii on eyes only when detail is visible. For Python, pass a palette dict with colors and per-filename seed lists. A swatch may sample an explicitly supplied `color_reference`. See the README for syntax. Keep names and mappings in memory. Never save family profiles, search family folders, assume identities or attach inferred colors as genealogical evidence. When requested, verify possible uniforms or paint colors against contemporary sources and disclose uncertainty.

## Retouch by damage type

- Inspect at full size when authorized. Compare adjacent texture before deciding that a line is damage. Protect dates, signatures, pores, freckles, expressions, weave, jewelry and badges. Use repeat scans of the same print when available.
- For dust and thin scratches use local healing first. Thorough mode uses the optional scratch model if installed. Review flagged boxes in the transformed image. Face and text exclusions can leave damage in place. When uncertain disable automatic repair. Never treat every line as a scratch.
- For a bright or dark paper bend with visible texture trace `--fold X1 Y1 X2 Y2 WIDTH` across the full highlight and shadow in oriented input coordinates. It softens illumination differences. It cannot realign displaced paper. For missing emulsion inside a bend add a narrow stroke along the missing portion only.
- For suitable background texture, compare a trusted donor with `--patch DX DY` using an offset from the selected damage to intact pixels. Never copy a face or lettering. For missing areas use `--thorough --mode reconstructed` with approved strokes or a mask. Review seams, repeated patterns, ghost edges, overly smooth texture and changes in facial features. Repair broad background damage separately from delicate details. Do not invent missing faces or lettering. Recheck the final encoded image and report residual damage.
- For future scans recommend true optical 600 ppi for typical small prints, higher optical sampling for very small originals when justified, RGB capture even for monochrome, a color-managed scanner and no aggressive sharpening. Never press a fragile folded original flat.

## Automatic workflow

- For historical family scans, especially high-resolution scans or an earlier disappointing result, use `--thorough` with faithful mode. It checks multiple scratch widths and compares local contrast and deblurring even if scan grain makes edges appear sharp. Preserve faces, handwriting and authentic texture. Review selection logs and report significant untreated damage or limited improvements. Do not infer that every model ran or that a clean diagnostic guarantees a good restoration.
- Default to faithful. Run with `--analyze` when assessing damage, faces, blur, noise, color or a proposed perspective correction before rendering. It writes no files. Use `--inspect` for dimensions only. Analysis and candidate scores go to stderr. They are estimates.
- The tool detects isolated dust and thin linear defects in quiet areas, excludes detected faces and likely text groups, and fills selected pixels from neighbors. Inspect historically significant detail whenever possible. Use `--no-auto-repair` for stars, inscriptions, lace, fine jewelry, uniforms, documents or ambiguous marks. Broader creases, tears and irregular cracks usually need a deliberate selection.
- The tool estimates noise and preserves part of the original grain. It compares conservative, faithful, and conditionally stronger contrast or NAFNet deblurring candidates in memory. Enhanced mode includes local contrast even on high-contrast scans. Use `--deblur on` for visible motion blur, `--deblur off` when soft focus is intentional. A requested deblur candidate can lose to a safer treatment. Archival mode skips the restoration pipeline.
- Color balancing estimates highlight casts and possible local yellow stains. It limits corrections on sepia and near-monochrome scans. Use `--balance off` for intentionally warm light, original photographic toning or ambiguous stains. Use `--balance on` only when the cast is clearly unwanted. Protect the original period palette.
- When the source is a phone capture of a physical print, run `--perspective auto --analyze` and use `--perspective auto` for a convincing print boundary. Use `--perspective on` to require a detected quadrilateral. Check that the boundary is the outer print and includes all people, borders and writing. Otherwise leave perspective off. The order is oriented source, manual repair, perspective, rotation, crop, automatic restoration, optional color and enlargement, then print fit.
- For a clearer single portrait supplied by the user of the same person, use `--reference "/path/to/portrait.jpg"`. Use only for a single subject in each frame. SFace compares aligned face features in memory to rank candidates and reject excessive changes. No face transfer, identity lookup or stored embeddings. An uncertain reference stops the run. Do not search for references or substitute another person's face.
- DBCNN scores overall visual quality. Additional checks penalize clipping, halos, texture loss, changes to facial detail and divergence from the source. A detected face at least 42 pixels wide receives a similarity check against the geometrically aligned original, including after JPEG encoding. Smaller or undetected faces lack this check. These are screening heuristics, never proof of identity or historical accuracy. Review all people for unchanged age, skin texture, wrinkles, moles, expression, hair, clothing and insignia. Preserve original text, borders, jewelry and props. Avoid beautification. Disclose meaningful uncertainty. If final checks fail, prefer gentler options and avoid forced synthesis.

- For isolated dust or scratches use repeated `--stroke X1 Y1 X2 Y2 WIDTH` in full-resolution oriented pixels, or an existing `--mask FILE` of matching dimensions with white damage on black. For a dot use identical endpoints. Keep strokes narrow. Avoid tracing real wrinkles, jewelry, text or hair. Ordinary repair uses neighboring pixels. Use `--mode reconstructed` with a selection for LaMa context filling on broader tears. Check edges and repeated patterns. Trace both edges of broad folds and select their full damaged interior. LaMa handles distant selections separately. Check long repairs in detail for seams. Never cover facial features to remove a crease without specific permission.
- For approved later marks only, trace each line with repeated `--remove-mark X1 Y1 X2 Y2 WIDTH` on its own photograph. This overrides text protection only inside the selection. Use individual restore calls for these frames. Never copy one photo's selections across a batch.
- Use `--denoise` only for visible noise. Apply `--rotate DEGREES` counterclockwise then `--crop LEFT TOP RIGHT BOTTOM` only when warranted. Repair coordinates precede both. Right and bottom are exclusive.
- Reserve `--mode reconstructed --faces 0.2` for requested facial reconstruction or clear permission to infer missing facial details. YuNet locates suitable faces and CodeFormer uses 0.95 fidelity with a limited blend only on selected qualifying faces. For noncommercial use only under the [S-Lab license](https://github.com/sczhou/CodeFormer/blob/master/LICENSE). Avoid if any face should remain unchanged. Compare eyes, age, teeth, facial asymmetry and expression. Skip if uncertain.
- For requested colorization use `--colorize` (outside thorough mode auto prefers full DDColor, then Artistic, Tiny or DeOldify Stable when installed). Use `--bw` for requested monochrome. For deliberate enlargement use `--scale 2` or `--scale 4` (tiled Real-ESRGAN with Lanczos blending). Check fine lettering, faces and tile boundaries. Explain inferred detail or estimated colors in chat. No model recovers verifiable missing evidence.
- For an exact print use e.g. `--print-size 8 10 --dpi 300` in inches, width first. Fit uses white padding and preserves the entire frame. Crop deliberately first only if authorized for full bleed. DPI alone does not add detail. No print resizing by default.

## Check the actual result

For images selected by the processing mode, review the source and proposed repair side by side when authorized, including enlarged damage areas. Inspect borders and handwriting for accidental loss, check every face and look for residual folds, repeated texture and seams. Rework missed damage with targeted strokes before saving. A quality score alone cannot establish success. Compare related photos together for inconsistent skin, skies, clothing, color spill and faint color. Normalization limits extreme casts. When both models are available, compare `--color-model blend` for a mix of DDColor and Artistic. Apply the selected strength before documented tints. Preserve intentional neutrals. Report incomplete repairs, inferred detail and any review you could not perform.

## Album metadata

Use the 2.2.0 exporter for every approved restoration. It embeds the source filename without the extension and delivery suffix, name keywords, complete dates and treatment history. Verify caption and date on a sample. Never infer missing dates or people. Mention the noon placeholder, estimated colors and any sensitive information in filenames before sharing. Honor requests for privacy with `--no-album`. Archival conversion remains private.

For existing untagged cloud derivatives, use [album metadata](references/album.md). Preview locally first. Only use `--apply` on authorized copies. Verify one JPEG per input and no change in compressed pixels. Do not upload photos to an album without permission.

## Finish once

Use `--preview` with the chosen options for a dry run if needed. It streams base64 JPEG to stdout only. Capture in memory without logging it. When visual review in chat is authorized, pass the captured string to the image display helper as a JPEG data URL. Check for excessive smoothing, changed identities and clipped highlights. Adjust before committing. For a local-only dry run discard stdout.

Run once without preview to create `<stem>-restored.jpg` beside the source or use `-o` for a new destination. For temporary attachments use a durable user-accessible output path. If a destination exists, verify a matching receipt or report the conflict. The script verifies JPEG decoding before committing, converts to sRGB, uses quality 100 and 4:4:4 sampling, defaults to 300 dpi and omits original EXIF including GPS. Report a failure rather than silently substituting a cloud service. If local repair is inadequate, an explicitly authorized generative edit can use the imagegen skill. Keep the single JPEG delivery rule and disclose reconstruction.

## Specialized workflows

- Use photo-restore batch INPUT OUTPUT for a directory, or photo-restore split SCAN OUTPUT for separate prints on a uniform backing. Inspect detected rectangles with --analyze. Group options apply to every photo. Avoid applying an individual mask, reference or face index to unrelated people.
- Use --orient for quarter turns based on upright faces. For a negative or faded slide use --film negative or --film slide. Use --scan PATH repeatedly only for different scans of the same print. --glare attenuates diffuse highlights, --stains reduces localized yellow casts. Clipped detail requires another exposure. --ocr on requires Tesseract. Verify protected writing.
- For --faces get numbered face boxes via --analyze and choose --face-index N, starting at one from the left. S-Lab noncommercial terms apply. Use PHOTO_NONCOMMERCIAL=1 only after acceptance. For colorization, use reliable dated references, local context, uniforms or documented colors to choose --tint L T R B RED GREEN BLUE regions after geometry. Preserve lightness and disclose estimates. Flag ambiguous repairs for review.
- For AI Genealogy Research Assistant, read its DIGITAL_ARCHIVE and PRIVACY guides. Only after rights, SSN and privacy review, run photo-restore genealogy PROJECT ORIGINAL --reviewed. Return the printed lineage for the existing inventory. Never promote inferred details to evidence, publish, or edit a tree automatically. See the project README for the API and MCP.
