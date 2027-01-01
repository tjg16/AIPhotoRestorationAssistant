# Model inventory and compatibility

[Manual index](../README.md#manuals) · [Upstream sources and license links](../README.md#model-comparison)

Use the URL and SHA-256 pair in [models.py](../photorestoration/models.py) as the exact revision for each ONNX artifact. The package version does not describe a model’s training revision. The optional reviewer has a separate [artifact inventory](../photorestoration/localvision.py).

| Keys | Use | Operational limit |
|---|---|---|
| yunet, sface | Locate faces, compare features | Occluded and tiny faces can escape detection. |
| dbcnn_model, dbcnn_data | Rank candidate quality | Both artifacts are required. The score is one signal. |
| naf | Deblur luminance | Fixed shape on Apple silicon. Check CPU agreement. |
| scratch, lama | Detect likely cracks, reconstruct selected loss | Detector is optional. Inference can fill missing content incorrectly. |
| color, ddcolor, artistic, deoldify | Tiny and full color alternatives | More models increase RAM and time. All inferred colors require disclosure. |
| sr, face | Enlargement and selective face reconstruction | Generated detail can be wrong. Check noncommercial restrictions for face. |
| qwen, small | Optional local visual review | Separate runtime and projector, advisory results only. |

Run `photo-restore preflight naf color scratch` for an offline inventory. Request approval before downloading missing weights. After setup, run `photo-restore models --verify naf color scratch`. A digest mismatch blocks use. Retain the original evidence, isolate the affected weight and verify its source before reinstalling. Never silently accept a changed digest.

Confirm actual providers with a [hardware probe](PERFORMANCE.md). Keep CPU fallback available. Before upgrading an export, rerun the synthetic, real-model and representative photo checks and update the terms and model registry together.

## [RapidRetouch 2.1.0 integration](RAPIDRETOUCH.md)

RapidRetouch uses installed YuNet landmarks. Its optional source archive is verified independently from the ONNX manifest. Check `photo-restore rapidretouch status`. No standalone editor or extra portrait model is required.
