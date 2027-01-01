# Restoration field guide

[Manual index](../README.md#manuals) · [Exact repair commands](reference.md#thorough-restoration)

## Family portraits in 2.0.0

Start with [Hybrid Intelligent](HYBRID.md). Count every person, including faint faces, before inspecting the result. Compare the seated and standing subjects individually, especially hair, eyes, mouth, facial hair, clothing and hands. When detection misses a person use a manual lock and compare again. Keep ambiguity visible. Never substitute FLUX output as an automatic repair. Use local processing if no acceptable reference exists.

Start with the least damaged scan. Inspect it at native size for writing, grain, skin texture and defects that also occur in adjacent prints. Preserve borders and dates unless a specific edit was approved. An alternative scan can provide better evidence than a generated patch.

| Defect | First treatment | Reject or revise when |
|---|---|---|
| Pale specks | Inspect local contrast and use confirmed dust cleanup on smooth stock. | Freckles, stars, fine embroidery or grain disappear. |
| Scratches | Use Thorough and a verified optional detector. Trace missed sections individually. | Nearby hair, thin straps, strings or text are at risk. |
| Bent print | Follow the paired light and dark bands. Try illumination correction before filling. | Texture looks duplicated or contour shape changes. |
| Torn corner | Sample a compatible intact area. Use inferred fill only for authorized reconstruction. | Important symbols, handwriting or facial features would be invented. |
| Faded print | Check surviving channels and midtones. Inspect highlights and shadows separately. | Paper stains become skin tones or pale fabric loses texture. |
| Soft portrait | Keep authentic faces. Compare the conservative candidate and deblur proposal. | Facial shape, expression or age changes. |

The second automatic cleanup is limited to persistent damage inside the initial mask. It requires a small remaining footprint, improved seam score and fewer residual pixels. A broader screen also looks for narrow lines in textured regions. It can flag genuine architecture or guitar strings. Those flags never authorize erasure.

## Review sequence

Compare the full composition, then inspect each face, repair boundary and annotation. Compare the final JPEG at native size. For a retry change one decision at a time and work from the source. If no evidence remains in a clipped region, record the limitation or rescan. Avoid sharpening noise into artificial detail.
