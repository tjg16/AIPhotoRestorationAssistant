# Processing guide for version 2.2.0

[README](../README.md) · [Privacy](PRIVACY.md) · [Local controls](reference.md#processing-options)

## Choose where the work happens

1. **Fully Cloud AI Processing** sends the authorized photograph to the chosen image editor. All restoration comes from the returned image. The Mac checks framing, detected faces and the final JPEG. It retains the returned pixel dimensions. Cloud edits can change a person, text or clothing.
2. **Hybrid Intelligent (recommended)** screens each scan locally. Routine scans use the existing local engine. Difficult scans can use an authorized cloud reference. Hybrid transfers color and blends repairs at the dimensions of the oriented original. A provider can still infer incorrect colors or objects.
3. **Local Processing Only** uses the installed restoration models. No external editor or chat review is needed. Review locally with the desktop window. FLUX is excluded from automatic processing in all three routes.

Selecting an option alone grants no upload permission. Use a separate output directory. Keep dates, handwriting and marks of uncertain origin. Never infer identity from a generated face. A cloud or hybrid reference requires individual visual review for every image before saving.

For Hybrid or Local, [RapidRetouch](RAPIDRETOUCH.md) can finish eligible faces before JPEG verification. Use `--rapidretouch off` to bypass it. Hybrid skips the portrait pass if face counts disagree.

## First run

Run `photo-restore preflight yunet`. If necessary, review model terms and install with `photo-restore models yunet`. The local engine needs its own [model setup](../README.md#quick-start). Use `photo-restore process --help` for routing and `photo-restore restore --help` for local controls.

```sh
photo-restore process scans --route hybrid --colorize --plan
photo-restore process scan.jpg --route hybrid --reference edit.jpg --colorize --color-strength 2 --window -o finished/scan.jpg
photo-restore process scan.jpg --route cloud --reference edit.jpg --colorize --window -o finished/cloud-test.jpg
photo-restore process scans --route local --no-colorize --window -o finished
```

These are independent examples. Choose one per source. A plan is offline and emits one JSON object per source. Without a reference or provider the command returns status 3 and the requested paths if any need external editing. No partial batch starts in this case. A supplied reference overrides selective routing. A reference directory uses `<stem>-cloud.jpg` names. Avoid ambiguous duplicate stems. Color strength ranges from Natural (1) through Rich (1.5), Vivid (2) and Maximum (2.5). Cloud-only color is specified when generating the edit. An existing cloud result must already match the choice. Hybrid with `--no-colorize` keeps original chroma.

Use `--lock LEFT TOP RIGHT BOTTOM` to add a missed face or protect writing in Hybrid. Coordinates are pixels after EXIF orientation with exclusive right and bottom edges. Repeat as needed. Use `--scratch X1 Y1 X2 Y2 ...` for manually verified narrow defects only. These source repairs precede protection. After reviewing severe paper damage, `--extensive` increases reference influence outside protected regions and suppresses small dark specks on bright protected areas. Inspect freckles and fine detail. Standard treatment is safer for most scans.

## Cloud handoff and budget

The package contains no service credentials. A compatible agent can invoke its authorized image editor, retain the returned bytes in memory and call the Python API below. Without such an agent use an existing matched reference or explicitly configure a trusted local executable. A subscription to a chat service does not imply API access.

```sh
photo-restore process scans --route hybrid --colorize --provider /absolute/path/to/editor --allow-upload --workers 2 --limit 5 --window -o finished
```

The executable receives a restoration prompt as its first argument and metadata-stripped PNG bytes on standard input. It returns one image on standard output within 600 seconds. It is responsible for authentication, remote retention, terms and billing. Use only trusted code. The process inherits the environment. Hybrid limits the long edge to 1800 pixels for this handoff. Fully Cloud uses the complete oriented frame. Both transfer visible private details. The scheduler defaults to two concurrent calls, permits one through three and rejects an over-budget request list before dispatch. Limits count invocations, not currency. No automatic paid retries. Already running requests may finish after cancellation.

## Agent integration

```python
from photorestoration import hybrid
from photorestoration.workflow import request

def prepare(path, *, color=True):
    rgb = hybrid.read(path.read_bytes())
    plan = hybrid.plan(rgb, "hybrid", color)
    if plan["route"] == "local":
        return None  # use local restore with the chosen treatment
    return request(rgb, "hybrid", 2 if color else 0)

def review_one(source, reference_bytes, output, reviewer):
    item = hybrid.candidate(source, reference_bytes, strength=2)
    if reviewer(source, item.jpeg, item.report):
        return item.publish(output, item.token)
    return None
```

Hosts can use `hybrid.schedule(jobs, provider, consent=True, workers=2, limit=5)` with an approved list of unique key and request pairs. The provider accepts one request and returns encoded image bytes. Bind results by key because responses can arrive in any order. Verify the original is unchanged from authorization through review. Never log image bytes. The CLI checks the source digest at upload, review and commit.

For headless reference review, use `--preview` instead of the window and capture stdout privately. Each reference preview is JSON with a base64 JPEG, source, report and token. Exit 3 indicates a hold. Repeat the exact single-photo command with `--approve TOKEN -o destination.jpg` in place of `--preview`. The token binds the original bytes and encoded result. Only a real individual review authorizes publication. A fresh provider call can generate different pixels. Use the desktop window or retain the candidate in memory for a single paid call. Local-only previews use the existing local interface. Process mixed batches by route for headless review.

## Limits and recovery

- A mismatch in face counts blocks Fully Cloud. In Hybrid the union is protected and the disagreement is reported. If both detections miss a subject, add a lock. Check each person against the scan, especially their expression, apparent age, presentation, hairline and clothing. Reject any change in who appears in the photograph.
- Framing changes or poor alignment can require another reference. Inspect straight edges, overlapping subjects, hands, jewelry and writing. Prefer the local route when correspondence is unreliable.
- A rejection saves nothing for that photo. The JPEG is quality 100, 4:4:4, sRGB, 300 dpi with a treatment comment. Hybrid retains pixel dimensions without recovering detail absent from the source. Keep original scans separately.
- For genealogy, split scans, archival conversion, proof profiles, local receipts and MCP, use the existing local interfaces with explicit review controls. A hybrid copy is a viewing derivative. Do not use it to establish identity.

## Album fields

The cloud and hybrid approval tokens include [album metadata](ALBUM_METADATA.md). Use the same filename and privacy settings for preview and approval.
