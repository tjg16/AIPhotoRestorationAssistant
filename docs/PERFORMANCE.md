# Performance and capacity planning

[Manual index](../README.md#manuals) · [Measurements](BENCHMARKS.md)

## Hybrid and cloud scheduling

Use [the offline plan](HYBRID.md#first-run) to count eligible requests before authorizing a batch. The provider queue allows one to three concurrent calls and defaults to two. Keep local review sequential. Measure selection, remote latency, retries, local rendering, review and verified export separately. A cached reference bypasses all network time and cannot establish service speed or savings.

## Measure on the target computer

Run in the environment that will process the photos. Verify installed weights first. The pilot requires an authorized input and writes no photo.

```sh
photo-restore doctor
photo-restore tune naf --profile
photo-restore pilot scan.jpg --thorough --processing intelligent --colorize --color-strength 2 --details
```

The synthetic probe includes setup and one prediction in `first`, followed by the median of three warm predictions. Profiling summarizes ONNX node microseconds by provider and removes its temporary trace. A listed provider alone does not prove execution. Use an unprofiled repeat for latency. See [ONNX profiling](https://onnxruntime.ai/docs/performance/tune-performance/profiling-tools.html).

Inspect `cases[].timings` for seconds per stage. Loading belongs to its caller, deblurring is inside restoration and model inference is inside color. Do not sum nested measurements. Compare an identical pilot in fresh processes and then one persistent session. Track the slowest photo, memory, swap and holds alongside throughput.

## Scheduling decisions

On Apple silicon the first small frame can use CPU to avoid compilation. Later decisions use rolling tile times. Larger frames use padded 384 pixel tiles with a 288 pixel stride. The initial CPU comparison is followed by additional high-detail, shadow or face checks as image size allows. All sampled tiles must agree within 0.25 intensity units. The CPU reference session is reusable. Unchecked tiles can still drift.

The [Core ML model cache](https://onnxruntime.ai/docs/execution-providers/CoreML-ExecutionProvider.html) separates model digests, runtime versions, platform builds and configuration. It stores compiled code outside the output folder. Old keys can consume disk space. Stop processes before clearing the application’s compiled cache. No photo belongs there.

| Setting | Effect |
|---|---|
| PHOTO_THREADS | Positive inference thread cap. Zero delegates to the CPU count and affinity heuristic. |
| PHOTO_MEMORY_MIB | Approximate retained memory budget, default 8192, range 128 to 65536. |
| PHOTO_IDLE_SECONDS | Idle model eviction, default 300, zero disables session retention. |
| PHOTO_CACHE=0 | Disable new compiled cache use, session retention and guided reuse in a fresh process. |
| PHOTO_COMPILED=0 | Bypass the persistent compiled cache independently. |
| PHOTO_OVERLAP=0 | Serialize independent checks and rendering. |
| PHOTO_PREFETCH=0 | Prevent the batch reader from opening the next image early. |
| RESTORE_CPU=1 | Force CPU execution for ONNX. |
| PHOTO_COREML | Explicit comma-separated provider choices, for example naf. Test experimental models first. |

Memory control samples available RAM and system swap, accounts for retained JPEG and edit buffers, and estimates session cost from model bytes and observed resident growth. It cannot bound temporary tensors, shared pages or the separate advisor. Unknown or low memory suppresses optional parallel work. A two-worker pilot may fall back to one. Windows uses native memory counters. Prefer one persistent worker for full-color jobs. Use [grouped review](AGENT_INTEGRATION.md) to reduce model turnover when order is flexible.
