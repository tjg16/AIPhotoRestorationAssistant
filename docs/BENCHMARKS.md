# Benchmarks and reproducibility

[Manual index](../README.md#manuals) · [Gates](QUALITY_ASSURANCE.md) · [Earlier comparison](reference.md#five-photo-development-benchmark)

## RapidRetouch comparison in 2.1.0

On an M4 Mac with 24 GB, the same five original scans were tested with Vivid color. Each Hybrid pair used the same cached cloud image and the same repair and inscription settings. The control uses the current pipeline with `--rapidretouch off`. Timings cover rendering through JPEG verification. The median of three five-photo runs was 1.89 seconds off and 2.63 seconds on, about 0.74 seconds extra for five. No network, manual review or publication time is included.

Eight faces in four scans received small lighting and tone adjustments. The challenging three-person portrait had a count disagreement. Its decoded Hybrid result was identical with the stage enabled and disabled. Mean source-relative grayscale SSIM across fixed face crops was 0.9789 off and 0.9782 on. This test used full-resolution crops, an 11-pixel Gaussian window with sigma 1.5, and equal weighting per photograph. Do not compare against the earlier reduced-resolution metric. SSIM measures structure and cannot prove identity, visual appeal or historical accuracy.

A separate Local Processing Only trial used Thorough with local review and held every result for inspection. The new stage took about 0.93 seconds total within a 124-second run. An instrumented repeat measured the immediate before and after face crops for eight changed detections. Grayscale SSIM ranged from 0.9949 to 0.9995. The faded group had no eligible local crops. Other work overlapped parts of the local trials, so use measured stage time when estimating added cost. No Local Only files were published.

To reproduce on your own material, run the same input, reference, review and color settings with `--rapidretouch off` and `auto`, alternate order, compare at full scale and time each stage. Use the local pilot for no-write tests. Retain just the chosen approved image. See [the portrait manual](RAPIDRETOUCH.md).

## Hybrid Intelligent 2.0.0

Five private family scans on an M4 Mac with 24 GB were screened and rendered against previously authorized cloud edits. All five routed to Hybrid. Two used extensive cleanup, two used traced scratch corrections and one included a protected inscription. A warm in-memory run took about 2.4 seconds for local screening, reference blending, encoding and decoding. This excludes the earlier cloud generation, human review, tuning and publication. No new remote latency, cost or throughput was measured.

Mean grayscale SSIM against the original measured 0.830 overall and 0.989 across manually selected facial regions, averaging region scores within each photograph first. The earlier prototype measured 0.807 and 0.935 respectively. Comparisons use a 768-pixel long edge, original aspect ratio and an 11-pixel Gaussian window with sigma 1.5. Tonal changes, alignment and unrepaired damage affect the scores. These numbers do not measure identity or historical truth. A low-detail three-person portrait triggered a two versus three detection warning. Original softness and some surface damage remained. The synthetic missed-subject regression is public. The photographs and coordinates stay private.

## Public evaluation

From a checkout with the developer dependencies installed, run the following commands separately. The first works offline. The second retrieves 50 small public images with curl. The third uses installed models and temporary test files. The optional LPIPS path requires a separate compatible torch, torchvision and lpips environment and may download AlexNet weights. Obtain approval first.

```sh
python -m tests.regression --baseline tests/reference.json
python -m tests.regression --public
python -m tests.regression --real
python -m tests.regression --real --public --lpips
```

[The manifest](../tests/corpus.json) pins each Library of Congress file by SHA-256, search topic and catalog number. Open a record at https://www.loc.gov/item/ followed by its catalog number. See the [FSA/OWI public-domain rights statement](https://www.loc.gov/item/2017878865/). Search topics include children, soldiers, portraits, families and aircraft. They are retrieval terms, not human annotations.

The synthetic test adds a date, test strip, dust and bright and dark lines to known images. It measures damage-mask precision and recall separately from the wider review screen. The repaired image is compared with the clean control using SSIM, PSNR and CIEDE2000. On the 50 fixtures, average mask precision was 87.4% and recall was 11.4%. With the extra review detector, precision was 75.4% and recall was 91.5%. The automatic mask deliberately misses many lines in complex areas. The broader screen is for inspection only. These figures describe this artificial pattern and the basic mask, not the full restoration rate on historic prints.

Real mode starts with a grayscale copy of each source. It compares the restored JPEG to the original, checks input integrity, and measures detected landmark movement relative to face width. Grayscale sources offer no ground truth for inferred hues. Use public color fixtures for that purpose. The basic synthetic test does not run trained models. Baselines must have the same keys and mode. Save an authorized benchmark JSON outside the image directory if comparing another revision with --baseline. Never commit a private run.

## Local timing protocol

Use matching originals, model revisions, settings, guide coordinates and reviewer. Compare one process per version in alternating order when possible. Report initialization, median, 95th percentile, memory, swap, holds and failures. Keep human review and final file writes separate. Warm model caches, concurrent applications and temperature can affect individual timings. Tiny differences from a single pass are inconclusive.

### Release 1.10.0 on Apple M4, 24 GB

Five privately held originals were processed in one process per version using Local Intelligent, Thorough, Vivid, per-image guides, all four color candidates, the installed scratch detector and Qwen. Both versions used previously installed models. The final run had compiled model cache available. Time includes rendering, validation, JPEG decoding and comparison, excluding human inspection and final writes.

| Seconds | A | B | C | D | E | Total | Median | P95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.9.0 retest | 37.43 | 40.56 | 28.49 | 51.14 | 37.23 | 195.1 | 37.43 | 49.02 |
| 1.10.0 | 31.77 | 27.83 | 33.66 | 59.63 | 33.52 | 186.6 | 33.52 | 54.44 |

The total fell 4.3%. Two photos were slower and process peak memory rose from 7035 to 8002 MiB. Four JPEGs decoded to identical RGB values. Eight pixels changed on the fifth, by at most two levels per channel. All five requested review, all were reviewed and none failed. No family photographs or names are included here. An experimental split of normal inference work between CPU and GPU took 227.9 seconds and was discarded. The shipped implementation uses CPU cross-checks. This small comparison does not establish a universal speedup.
