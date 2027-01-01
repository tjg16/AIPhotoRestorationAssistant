# Family photo preservation and restoration
## Research and implementation priorities for AI Photo Restoration Assistant

**Decision.** Keep one high-quality viewing JPEG per source and keep the input scan untouched. Give the assistant three separate responsibilities. Protect the evidence, repair physical damage where the evidence supports it, and make estimated color identifiable as an interpretation. This research guide includes operator procedures and research targets. Consult the 1.6.0 README for implemented features and limits.

### Priority order

| Rank | Next improvement | How to tell whether it works |
|---|---|---|
| 1 | Separate print discoloration from surviving color and deliberate hand tinting | Fewer brown results on sepia prints and fewer unnecessary recolorings of real color photographs |
| 2 | Calibrate the Local Intelligent review queue on representative scans | Track missed serious defects, unnecessary referrals, time, and previews shared per 100 photos |
| 3 | Preserve family evidence and make edited copies traceable | A family member can tell which image was interpreted, locate its unmodified source, and distinguish documented details from estimates |
| 4 | Improve defect masks, highlight recovery and color boundaries | Less damage left behind and fewer changes to undamaged eyes, fabric, text and background |
| 5 | Test on held-out photographs and a physical print | Consistently better blind comparisons across different people, print types, exposures and locations |
| 6 | Establish an independent recovery plan | Restore a sample from backup and verify it matches the original bytes |

## 1. Before software touches the image

**Keep the physical context.** Record the box, envelope, album page and position. When a back has writing, a date stamp or a studio mark, capture it under the same source ID in a separate archival intake, with permission. Do not create an extra restored image for the back by default. Record the literal inscription separately from a normalized date or a later family identification. Photograph an intact page before considering removal. A caption can describe the whole page or the adjacent photograph. Preserve that ambiguity.

**Protect the print.** Use a clean surface, handle by edges, and support brittle mounts. Avoid pressure on folds, forceful separation of stuck photographs, tape, household cleaners, heat and improvised treatments. A fragile album may be safer on a supported copy stand. Escalate active mold, lifting emulsion, stuck glass and unstable negatives to a photograph conservator. Store in appropriate photo-safe enclosures, away from light and large humidity or temperature swings. See [Canadian Conservation Institute care guidance](https://www.canada.ca/en/conservation-institute/services/care-objects/photographs/basic-care-photographic-materials.html), [Library of Congress stabilization guidance](https://guides.loc.gov/digitization-preparation/stabilization-treatments) and [National Archives family digitization guidance](https://www.archives.gov/preservation/family-archives/digitizing).

**Choose the best source.** When multiple scans exist, rank by actual sharp detail, clipping, compression, focus, borders and coverage. A different print or a negative may contain detail absent from the print in hand. Use a negative-specific workflow for film. A generic print setting is insufficient for small negatives. Prefer the earliest unedited generation with the most usable information. Never delete closely related photos based solely on visual similarity.

## 2. Capture that gives the algorithm a fair chance

- For small reflective photographs, a useful starting point is true optical 600 ppi RGB with all borders retained. Check a small crop at higher optical resolution before spending the time on an entire collection. Keep higher sampling when it resolves actual additional detail. Pixel count divided by intended print size determines available pixels per inch.
- When available, acquire high-bit-depth RGB, with clipping warnings and an accurate scanner profile. Disable automatic sharpening, cosmetic cleanup, background whitening, and aggressive saturation at capture. Scan a grayscale and color target for each consistent setup or after changing settings. Check focus, scale, illumination uniformity, shadow and highlight separation and color error. Retain a reference to the capture settings in the existing archive.
- A dull print with different shadows across a bend can benefit from complementary illumination. If the print is stable and the user can safely recapture it, try a second exposure with the lighting direction reversed. Register only two captures of the same object. Reject local misalignment, ghosting or changed details before fusion. Try a copy stand with controlled lighting for glossy or textured surfaces. Compare the result with a conventional capture to check that surface clues survive.
- A JPEG that says 600 dpi can still be soft, clipped or a small enlargement. In the [FADGI third edition, section 3.8, page 50](https://www.digitizationguidelines.gov/guidelines/FADGITechnicalGuidelinesforDigitizingCulturalHeritageMaterials_ThirdEdition_05092023.pdf#page=50), the highest print tier includes a nominal 600 ppi and 16-bit depth plus other measured criteria. A resolution tag alone cannot establish compliance. See the [FADGI technical guidelines](https://www.digitizationguidelines.gov/guidelines/digitize-technical.html).
- If an archival master already exists, preserve it in place. For future acquisitions, consider lossless TIFF at capture, separately from restoration delivery. Converting an existing JPEG to TIFF cannot restore lost information. Preserve existing JPEG originals exactly. See [Library of Congress preferred still image formats](https://www.loc.gov/preservation/resources/rfs/stillimg.html).

## 3. Repair by defect, with a way to abstain

| Observation | First treatment to test | Stop or escalate when |
|---|---|---|
| Dust spots, isolated pinholes | Small local fill from the same material at native scale | A mark could be an eye highlight, freckle, button, star or punctuation |
| Fine light or dark line | Combine detector probability with local contrasts, width, continuity and orientation. Compare two neighborhood fills | It follows a face contour, wire, hair or garment seam |
| Fold with detail on both sides | Estimate the uneven illumination across both the bright ridge and dark trough while retaining fine texture | Straight structures are actually displaced, doubled or broken |
| Torn or displaced paper | Align surviving edges locally first. Reconstruct only the missing strip. Review against the whole scene | The correction changes facial geometry or makes text readable by invention |
| Wide hole or missing background | Compare a contextual LaMa fill with local texture from a trusted nearby area at matching scale | Windows repeat, shadows change direction, grain abruptly vanishes or objects appear |
| Yellowing or stain | Estimate slowly varying color and brightness separately, masking faces and known surfaces | The affected area might be original lighting, a painted tint or a deliberate paper tone |
| Soft focus | Compare a conservative deblur to an unchanged candidate at the same scale | New eyelashes, teeth, hair, edge halos or unreadable lettering appear |
| Added arrows or ink | Obtain permission for those marks and protect all other text. Check the ends of strokes after OCR restoration | A mark could identify someone, date a print or be original to the scene |

The useful principle from [Microsoft’s structured and unstructured damage research](https://www.microsoft.com/en-us/research/publication/bringing-old-photos-back-to-life/) is to split the work by defect. [LaMa](https://arxiv.org/abs/2109.07161) is a candidate for large missing areas. [Local healing](https://helpx.adobe.com/photoshop/using/tool-techniques/healing-brush-tool.html) suits small defects when source texture can be selected. [Damage detection research](https://pmc.ncbi.nlm.nih.gov/articles/PMC9656350/) illustrates the cost of mistaking authentic image features for damage.

**A stronger test.** Immediately after filling and before any global adjustments, compare unselected pixels to the pre-repair image. Flag changes outside the intended mask. At the boundary measure edge continuation, brightness steps and grain mismatch. Re-run a damage detector only as a residual check. Limit automatic retries and keep the safest earlier candidate when the measured result worsens.

## 4. Preserve the person, including ordinary imperfections

Use detected faces to protect detail and direct inspection. Keep age lines, asymmetry, tooth spacing, eye shape, hair texture, moles and birthmarks. Compare before and after at the same scale, with a rapid toggle and a grayscale view. A face smaller than a detector's threshold can still matter more to the family than the biggest face in the image. Examine profiles, people in doorways, children, faces in shadow, and hands that might be confused with faces.

Keep generative face reconstruction off by default. Require explicit subject-level selection when it is considered. Never infer identity from a restored face. The [Norman and Farid facial enhancement study](https://openaccess.thecvf.com/content/CVPR2024W/WMF/papers/Norman_An_Investigation_into_the_Impact_of_AI-Powered_Image_Enhancement_on_CVPRW_2024_paper.pdf) illustrates how a convincing image may change identity. A similarity threshold can reject some damaging edits, but cannot certify that every detail was present in the original.

Suggested engineering controls include a second independent comparison of local edges around eyes, mouth and nostrils, a check for smoothed or duplicated texture, a count of faces missed after processing and a separate flag for tiny faces. If a check fails, reduce treatment in the affected region, re-encode, then check again. If still uncertain, keep the authentic softness. Store no biometric index.

## 5. Color with evidence and restraint

**First decide what is already there.** Split the task into monochrome, toned monochrome, faded original color, deliberate hand tinting, existing color and uncertain. V1.5 uses simple color statistics. A strong paper cast can mimic surviving dyes. Test a robust fit of chroma versus lightness after excluding borders, stains and writing. If most pixels follow one color curve as the brightness changes, suspect toning. Compare this against spatially distinct hues on known objects. A hard decision on a single saturation number is unreliable. Ask for a user decision only on unresolved cases that would change treatment.

**Restore tone first.** Evaluate highlights and shadows separately by channel. A stained scan sometimes preserves useful facial detail in one channel. Compare channel detail before combining. Refuse to turn a blank clipped patch into evidence. Preserve the full-resolution lightness and real grain in colorization. For future engineering, prototype a high-precision working path with conversion to 8-bit once at JPEG delivery. Verify color management and memory limits with actual high-bit-depth test scans first.

**Rank the evidence.** Use these labels in the conversation or an authorized private catalogue.

1. Documented by a surviving color print of the same event, or a reliable primary record tied to the item.
2. Reported by a family member. Record who said it and whether it was recalled firsthand.
3. Historically plausible based on dated uniforms, clothing catalogues, paint chips, season or setting. There may be multiple plausible choices.
4. Estimated solely by a model. An unknown eye color remains unknown, even if a plausible hue is rendered.

Do not assign a color from a surname, ethnicity or presumed identity. Avoid applying one target skin color to every face. Test on varied skin tones, ages, light temperatures and exposure levels. Review hands, necks and faces together while respecting real illumination differences. For historical context see [the National Gallery of Art on color calibration bias](https://www.nga.gov/stories/articles/shirley-card-legacy-artists-correcting-photographys-racial-bias) and [research on archival colourisation](https://www.tandfonline.com/doi/full/10.1080/1472586X.2024.2415904).

**Separate objects from their background.** A foreground mask can include several garments, skin and furniture. Subdivide important objects with positive and negative hints, a limited radius and edge-aware propagation. Test thin structures such as fingers, straps, spectacles, hat brims, railings and hair. Judge a model at edges and within surfaces as well as globally. Use a common scene prediction to anchor local tiles. Reconcile overlapping tile color offsets before blending. Recheck for seams with the final strength applied. Useful references include [instance-aware colorization](https://ericsujw.github.io/InstColorization/), [joint bilateral upsampling](https://www.microsoft.com/en-us/research/publication/joint-bilateral-upsampling/), [interactive hints](https://richzhang.github.io/InteractiveColorization/) and [LGA-Net](https://openaccess.thecvf.com/content/ICCV2025/papers/Lyu_LGA-Net_Learning_Local_and_Global_Affinities_for_Sparse_Scribble_based_ICCV_2025_paper.pdf).

**Honor Vivid without tinting everything.** Apply strength to chroma at preserved lightness. Compress colors near the sRGB boundary while maintaining hue. Limit color in specular highlights and black shadows. Treat a neutral shirt as a possible neutral reference only after checking its fabric and lighting. Avoid turning every sky blue, every lawn green or every uniform khaki. Look for translucent halos, purple shadows, orange elbows, blue teeth and yellow paper that was mistaken for scene lighting. Review each subject under a consistent viewing environment.

**Link only confirmed repeats.** Use scene-specific keys for a coat, car or dress. Match color to a verified reference under comparable light and allow shadow variation. Preserve different clothes on different dates. Never use a model-predicted swatch as independent confirmation on the next image. [Exemplar colorization research](https://arxiv.org/abs/1807.06587) is useful here. Family resemblance alone is insufficient to link people or transfer appearance.

## 6. Make Local Intelligent selective

Version 1.5 checked both visible damage and potential color issues. In that version a single warning could hold a frame. This is a good early safety posture, but a large number of moderately warm or grainy scans can trigger review on almost the entire job. Use explicit, measurable triage.

| Route | Example | Action |
|---|---|---|
| Hard failure | Decode failure, unexpected dimensions, source changed, unacceptable face discrepancy, destination collision | Do not publish that file. Diagnose and retry conservatively. A review flag cannot override integrity checks. |
| Required visual decision | Suspected mark on a face or date, missing facial area, uncertain print type, severe residual defect, major disagreement on an important object | Hold the affected photo. Show a downsampled comparison only with authorization. Add a specific crop if required. |
| Local retry | Isolated color spill, face patch too orange, local cloth mismatch or a minor seam | Reprocess only that mask. Protect all other areas, then repeat structural and color checks. |
| Advisory | A broad warm cast consistent with the material, single weak detector response, naturally low contrast | Log locally. Review a representative sample during evaluation before changing live thresholds. |
| Pass | Quality and integrity checks passed with no unresolved warning | Save once. Do not transmit a preview. |

**Evaluate the routing offline first.** Recruit a user-approved, stratified sample that includes apparently clean photos, difficult cases and items the automated pipeline passed. A queue of flagged photos alone cannot measure missed defects. Keep an entire event or near-duplicate sequence on one side of the test split to prevent leakage. Have two people independently rate the same blind comparisons if practical. Track disagreement. Avoid declaring a fixed percentage of photos eligible for review. The cost of missing a changed face is different from a sky being slightly desaturated.

**Measure resources.** Track elapsed time, peak resident memory, swap growth, visual review count and tokens reported by the host when available. Local runtime and cloud tokens have different units. A percentage split between them is meaningless without a specified workload and measure. Model setup, OCR, local image inference and JPEG encoding do not make cloud language model calls. Preview interpretation and agent reasoning can consume tokens. Keep thumbnails off shared logs. Use a small job-specific cache with eviction under memory pressure. Compare multi-model and lighter inference on a held-out set, then disclose any fallback.

**Improve interruption handling.** In memory, identify each photo by a source fingerprint, crop coordinates and exact processing options. On resumption, verify the original, review state and configuration still match. Reuse the already verified candidate only when unchanged. Do not count an existing JPEG as success just because it has the right name. Provide a restart option that verifies completed derivatives and processes outstanding originals without overwrites.

## 7. A reproducible quality test

1. **Set a baseline.** Include untouched controls, earlier restoration versions, the current default, single-model alternatives and a manual reference where available. Keep strength and crop settings consistent. Compare performance at equal output pixel counts.
2. **Damage detection.** Add reproducible scratches, stains, dust, paired bend shadows and occlusions to copies of known-clean images. Score mask precision and recall, false-positive area on faces and text, error in the masked region, boundary discontinuity and variation outside the edit. Evaluate real wear separately. A synthetic success alone cannot predict performance on decades-old prints.
3. **Color.** Desaturate reference photographs in memory and test recoverability. Report median and high-percentile differences by object, skin, neutral areas and edges. Keep the existing CIE76 benchmark as a baseline. Add CIEDE2000 for color-managed known pairs. Also report brightness drift, clipping, object consistency, hue spill and blind preference. Several different colors can share a grayscale value. A low average color error is insufficient for historic accuracy. See [research on ambiguous colorization](https://openaccess.thecvf.com/content_cvpr_2017/papers/Deshpande_Learning_Diverse_Image_Colorization_CVPR_2017_paper.pdf).
4. **Identity and bias.** Compare reference and result overlays, face geometry and texture at original scale. Include tiny or partly hidden faces and test across ages and a variety of skin tones. Keep private reference photos and results out of public CI.
5. **Print.** Review the full image, a 100% crop, and an actual-size proof. Soft-proof with the printer, paper and ink profile when available. Ensure only one color-management step handles output conversion. Keep the delivered sRGB file unchanged. See [ICC device profiling](https://www.color.org/creatingprofiles/) and [Adobe print color management](https://helpx.adobe.com/photoshop/desktop/print/print-with-color-management.html).
6. **Delivery.** Require zero original mutations, zero unexpected derivative files, a successful full JPEG decode, intended orientation and resolution, an embedded ICC profile, no unintended GPS or face tags, and no collision with an earlier run. A rotation can legitimately swap width and height. A quality-100 JPEG is still lossy. Work from a source or in-memory pixels and reduce repeated JPEG encoding.

### Release criteria to adopt

- Require all automated integrity checks and zero unapproved destructive actions.
- Manually adjudicate each changed face, inscription or other serious historical error in the validation sample before release.
- Publish model and pipeline versions, hardware, scan classes, number of examples, blind review method and failures along with improvements. Show the worst cases and the uncertainty on small samples. Never publish private images or filenames.
- Prefer a faster configuration only when the held-out review supports equivalent or better outcomes on the important criteria. Track the accuracy and cost of the review queue separately from rendering quality.

## 8. Let descendants trace the photograph

**Keep the link to the evidence.** Give each source a stable private identifier. Record the original byte checksum, collection and album position, caption transcription, front and back relationships, rights, donor, and confidence in names, date and place in an existing private catalog if available. A checksum can recognize a renamed scan. A rescan, crop or different JPEG encoding needs its own identifier and a link to the same physical print. Do not automatically discard near duplicates. A second exposure may contain an expression or inscription the first lacks.

**Keep dates distinct.** Separate exposure date, print date, scan date and restoration date. Store “about 1943” as an estimate with its supporting evidence. Do not turn it into January 1 or treat a scanner timestamp as the date the people stood for the picture. Retain uncertain readings of handwriting with the transcription. Never use an AI-restored word, color or military insignia alone to identify someone or establish a fact.

**Keep a single JPEG.** For future versions, offer an embedded, privacy-safe XMP statement such as “Digitally restored and colorized from a monochrome scan. Colors estimated.” Add the software version and an opaque source ID if desired. Use the appropriate [IPTC Photo Metadata fields](https://iptc.org/standards/photo-metadata/photo-metadata/) and choose [digital source type](https://iptc.org/news/new-digital-source-type-term-added-to-support-inpainting-outpainting-in-generative-ai/) according to actual edits. Local tonal correction, color inference and generated replacement of missing content are different operations. Verify round trips through the software family members actually use. Shared services may strip metadata, so repeat the disclosure in the accompanying album caption.

**Genealogy handoff.** Supply a private, in-memory result to the calling agent with source and output identifiers, model versions, edits that ran, requested steps skipped and why, manual review status, evidence for colors and any unresolved risks. Store it only if the caller is authorized to maintain that catalog. No sidecars. Keep personal names, addresses, GPS, full file paths and face templates out of shareable metadata. Check filenames and visible writing before sharing. A signed edit history would establish provenance of the edits, not who is pictured or the historical truth of an inferred color.

## 9. Recoverability and maintenance

- Follow the [US National Archives family digitization advice](https://www.archives.gov/preservation/family-archives/digitizing) on maintaining multiple copies. Aim for three copies across two kinds of storage with one off site. Keep one versioned or disconnected from day-to-day changes. An iCloud folder and its synchronized view on another device can propagate the same deletion. [Apple explains how to archive independent copies](https://support.apple.com/en-us/108306). Confirm full originals can be read before relying on a backup.
- Make a checksum when first accepting a scan, verify after migration, and periodically read back and compare against trusted values held separately. Investigate mismatches before updating the baseline. If damaged, restore from a known-good copy and verify again. The [Digital Preservation Coalition guide](https://www.dpconline.org/handbook/technical-solutions-and-tools/fixity-and-checksums) explains this practice. Matching bytes cannot detect a bad scan that was already bad when recorded.
- Suggested household routine. After each scanning session, verify the new material and backup. Quarterly, restore a sample to a test location, open full images and confirm access to the catalog. Annually, review storage health, formats, permissions, recovery keys and who can take over. Test recovery with a family member. Backups are independent archive maintenance, outside the restoration command.
- Keep third-party weights separate from application code. Pin model revisions and file digests, document terms for code and weights separately, check downloads before use and exercise an offline run. Report missing modules and actual fallback paths. Never silently exchange a local model for a remote service.

### Suggested delivery order

1. **Make behavior observable.** Add an in-memory stage summary, classifier confidence, source protection, explicit handling of orientation and safe resume after renames. Refuse to overwrite an externally edited copy. Verify photo count, source identity and decoded outputs.
2. **Improve difficult images.** Add regional crease and color checks, protection for writing and small faces, targeted retries and evidence-based matching between related exposures. Compare with the current release on a fixed test set.
3. **Calibrate review.** Test a new referral rule in parallel on approved material before changing the defaults. Include randomly sampled passes in offline validation. Keep the production permission boundary for sharing previews. Expert still reviews every photo.
4. **Preserve context.** Offer private catalog handoff, optional embedded disclosure, and a separate archive integrity workflow. Test a complete restore from backup. Keep one finished JPEG per input throughout.
