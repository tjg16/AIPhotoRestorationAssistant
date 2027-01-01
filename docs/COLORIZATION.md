# Colorization and evidence

[Manual index](../README.md#manuals) · [Private palette syntax](reference.md#private-family-color-references) · [Regional guides](../photorestoration/ai-photo-restoration-assistant/references/color-guide.md)

Ask once whether to colorize. After Yes, offer Vivid (2.0), Natural (1.0), Rich (1.5) and Maximum (2.5). A strength controls chroma. It gives no additional evidence about the historical hue.

## Keep related photographs consistent

1. Identify prints with the same object using independent evidence. Never transfer a complexion based on an identity assumption.
2. Give a shared private palette key to that object. Record whether the color is documented, reported, plausible or estimated. Place a separate seed on each scan in oriented coordinates after any geometry correction.
3. For a confirmed tan uniform, place seeds on cloth, avoiding buttons, shadows, badges and skin. Check the cap separately. Use an individual feathered guide if object boundaries are ambiguous.
4. Compare midtones across prints. A documented or reported seed more than 10 Lab chroma units from its target requests review. Any seed over 20 also raises a mismatch. These distances compare a and b channels, independent of lightness.
5. Inspect collars, hands and facial shadows. The clothing check samples below a detected face. It can include background, texture or a neighboring person. Confirm visually before changing a hue.

## How the choice is made

For inferred Thorough color, auto compares installed candidates on a reduced view, checks neutral balance, face color, spill and candidate agreement, then refines overlapping regions. Adaptive can stop early. Keep auto for comparisons. Existing color, hand tinting and uncertain sources follow different paths. A guided retry can reuse a pre-guide result in the same session. Edited masks include feather halos. Full JPEG checks still run.

Uneven blue patches on a face can prompt correction using evidence from that face. A known palette is preferable to guessing a uniform or denim hue. A rectangular color warning should prompt inspection of text protection, clothing, skin and background. Avoid global saturation as a fix for a local error.
