# Quality assurance

[Manual index](../README.md#manuals) · [Regression protocol](BENCHMARKS.md)

## Reference processing in 2.0.0

Test the [Hybrid workflow](HYBRID.md) using `python -m unittest tests.test_hybrid`. The synthetic three-person test omits the middle face from the source detector and changes its appearance in the reference. Hybrid must protect that region using the union, report disagreement and hold. Cloud-only must reject the count mismatch. Also test dissimilar references, denied uploads, changed source bytes, collisions, retries and deterministic approvals across profile creation times.

Check full-frame correlation and the decoded mean absolute grayscale error for every connected protected region. Hybrid allows up to three levels on the 0 to 255 scale. Two retries lower repair and color and expand the mask. Cloud allows greater tonal variation but rejects major structural changes in textured face regions. Everyone must still be visually checked. Detection can miss people in both views and semantic changes can pass numeric checks. Explicit scratches and extensive speck repair modify the local baseline before these checks.

## Per-photo safeguards

Hard failures block output for invalid configuration, failed source verification, unsafe final face comparison, invalid JPEG, excessive decoded error or a destination collision. The JPEG comparison scans 256-row bands against the exact pre-encode image and records mean absolute error and peak channel error. Mean error over 2 on the 0 to 255 scale fails.

The Thorough screen compares edges, relative facial chroma, rectangular chroma boundaries and approximate clothing regions. New highlight or shadow clipping above 3.5 percentage points raises review. Fine line alerts can also indicate genuine objects. A strong match cannot establish historical accuracy or identity. Manual review should inspect missed faces and the highest-risk crops.

## Release gates

1. Run portable tests, formatting, static analysis, packaging and dependency checks. Test cancellation, CPU fallback, immutable inputs, stale receipts and single-file publication.
2. Compare the two public fixtures against the committed synthetic baseline. Block on a structural similarity loss over 0.02, PSNR loss over 1 dB, mean CIEDE2000 increase over 2, or precision or recall loss over 0.05. Investigate changes before establishing a new baseline.
3. On authorized real-model runs, compare like for like. Optional paired gates include an additional missed detection, normalized landmark movement above baseline by 0.03 and LPIPS increase over 0.03. Missing measurements require inspection. Do not count unmeasured faces as successes.
4. Inspect before-and-after crops and report clipping, artifacts and disagreement. Record setup, median time, tail latency, memory, failure rate and holds. Stop publication for material unexplained regressions.

Thresholds are project screening choices. Use a calibrated capture workflow for preservation claims. A single high average score can conceal a small but significant defect.

## [RapidRetouch 2.1.0 integration](RAPIDRETOUCH.md)

Run `python -m unittest tests.test_portrait`. Test with and without the pinned engine. Check landmark exclusions, locks, refusal of unexpected source bytes and the cloud bypass. Inspect actual before and after crops at full scale. An unchanged uncertain portrait is an intended outcome.

## Album metadata in 2.2.0

[Album export](ALBUM_METADATA.md) embeds filename captions and keywords on restoration derivatives. Check for private names and addresses before sharing. Use `--no-album` for sensitive filenames. Verify full dates against records and treat noon as a placeholder. Confirm that retrofit preserves compressed image bytes and creates no extra files.
