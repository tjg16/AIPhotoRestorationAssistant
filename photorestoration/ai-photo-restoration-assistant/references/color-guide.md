# Single-photo color guide

Use a guide for an individually reviewed monochrome or sepia original with inferred color. Confirm print type before overriding automatic classification. Keep surviving color on actual color prints. Omit the guide for routine work. For historical evidence record confirmed versus estimated colors in the conversation.

Pass inline JSON through `--color-guide` or a dictionary as `color_guide` in Python or MCP. Use the oriented, cropped size before enlargement. Coordinates start at the top left. This example is illustrative.

```json
{"size":[1200,900],"retain":0.7,"regions":[[6,23,1,12,[600,480,100,80]]]}
```

- `size` is required as width and height. `regions` is required and may be empty for cleanup alone. Each of up to 128 entries contains CIELAB a*, b*, weight from 0 to 1, feather radius in whole pixels from 1 to 100, and a shape. Both color components range from -60 to 60. Positive a* adds red, positive b* adds yellow. Lightness comes from the photograph. Strong highlights and shadows receive less chroma.
- Four shape numbers mean center x, center y, horizontal radius and vertical radius. Six or more numbers give consecutive x and y pairs around a polygon. Apply larger shapes first, then smaller corrections. Follow seams and avoid neighboring skin. Check for color crossing edges. A guide smooths chroma and multiplies existing inferred color by `retain` from 0 to 1, default 0.7. This can also reduce earlier color hints.
- Optional `dust` set to true treats isolated flecks on smooth pale areas throughout the photo. Avoid on faint writing or fine patterns. Check for lost detail and clipping. Optional `fabric` accepts one polygon of dark cloth for bright specks. Exclude jewelry, buttons and pattern highlights. Optional `faded` set to true stretches contrast on a severely faded print. Check shadow and highlight detail.
- Inspect a held result and enlarged crops before approval. Retry from the original if errors remain. A color guide cannot recover authentic missing facial detail. Keep the single final JPEG and omit any saved masks, plans or previews.
