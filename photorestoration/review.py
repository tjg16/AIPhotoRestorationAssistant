"""Local review routing. No network calls or image payloads."""

import json
import sys


class ReviewRequired(Exception):
    """The engine withheld this derivative for an individual visual check."""

    def __init__(self, report):
        self.report = report
        super().__init__(json.dumps(report))


def start(a):
    import time

    from .archive import swap

    a.initial_swap = swap()
    a.started = time.monotonic()
    a.stages = {}
    a.advisories = []
    a.reasons = []
    a.review_report = None
    if a.processing == "expert":
        a.thorough = True
    if a.visual_reviewed and (
        a.processing == "automatic" or a.preview or a.analyze or a.inspect
    ):
        raise ValueError(
            "Visual review confirmation applies only to an individual final render under intelligent or expert processing"
        )


def signals(a, guard, noise, contrast, sharp, mask):
    a.stages["severe_softness"] = bool(sharp < 6 or noise > 18)
    for condition, label in (
        (a.faces, "facial reconstruction"),
        (
            a.mode == "reconstructed" and (a.mask or a.stroke or a.remove_mark),
            "missing material",
        ),
        (a.fold, "fold"),
        (a.remove_mark, "annotation removal"),
        (len(guard.rows) != len(guard.all_rows), "small face"),
        (noise > 10, "high noise"),
        (contrast < 60, "low contrast"),
        (sharp < 15, "soft detail"),
        (mask.mean() > 0.35, "extensive repairs"),
    ):
        if condition:
            a.reasons.append(label)


def finish(a, region=None):
    from .archive import resources

    reasons = list(dict.fromkeys(a.reasons))
    previous = list(dict.fromkeys(reasons + a.advisories))
    if not a.strict_review and not a.analyze:
        mild = {"color cast", "soft detail", "high noise"}
        if (
            len(set(reasons) & mild) == 1
            and not a.stages.get("severe_cast")
            and not a.stages.get("severe_softness")
        ):
            a.advisories.extend(r for r in reasons if r in mild)
            reasons = [r for r in reasons if r not in mild]
    elif a.strict_review:
        reasons = previous
    if a.processing == "expert":
        reasons.insert(0, "individual expert review")
    requested = bool(reasons) and a.processing != "automatic" and not a.visual_reviewed
    hold = (
        requested
        and (a.processing == "expert" or a.hold_for_review)
        and not (a.preview or a.analyze)
    )
    report = dict(
        processing=a.processing,
        stages=a.stages,
        advisories=list(dict.fromkeys(a.advisories)),
        screening=previous,
        resources=resources(a.started, a.initial_swap),
        source=a.source.name,
        visual_review=requested,
        reasons=reasons,
        held=hold,
        visual_reviewed=a.visual_reviewed,
    )
    if a.output:
        report["destination"] = a.output.name
    if region is not None:
        report["region"] = list(map(int, region))
    a.review_report = report
    if hold:
        raise ReviewRequired(report)
    if not a.brief or a.analyze:
        print(json.dumps(report), file=sys.stderr)


class ReviewSession:
    """Bounded in-memory queue for a local agent. No implicit approval."""

    def __init__(self, limit_mib=64):
        from collections import OrderedDict

        if not 1 <= limit_mib <= 512:
            raise ValueError("Invalid review cache size")
        self.cap = limit_mib * 1024**2
        self.base = None
        self.pending = OrderedDict()
        from . import workers

        workers.register(self)

    def retained(self):
        total = sum(len(v[2]) for v in list(self.pending.values()))
        base = self.base
        if base:
            source, rgb, mask, guard, _, _ = base[2]
            total += sum(getattr(x, "nbytes", 0) for x in (source, rgb, mask))
            total += (
                sum(
                    getattr(x, "nbytes", 0)
                    for x in vars(guard).values()
                    if x is not source and isinstance(getattr(x, "nbytes", None), int)
                )
                if guard is not None
                else 0
            )
            total += sum(
                getattr(v[-1] if k == "last" else v, "nbytes", 0)
                for k, v in list(base[3].items())
            )
        return total

    def clear(self):
        self.base = None
        self.pending.clear()

    def remember(self, a, region, dest, buf):
        import copy, uuid

        if buf.getbuffer().nbytes > self.cap:
            return
        key = uuid.uuid4().hex
        options = copy.copy(a)
        options.protected = None
        options.manual_mask = None
        options.session = None
        options.source = a.source.absolute()
        options.output = dest.absolute()
        self.pending[key] = (options, region, buf.getvalue())
        while sum(len(v[2]) for v in self.pending.values()) > self.cap:
            self.pending.popitem(last=False)
        if self.retained() > self.cap:
            self.base = None
        from . import workers

        workers.trim()
        a.review_report["pending_id"] = key

    def preview(self, key, box=None, gray=False):
        """Return a reduced PIL image only after the host obtains permission."""
        from PIL import Image
        import io

        with Image.open(io.BytesIO(self.pending[key][2])) as candidate:
            if box:
                l, t, r, b = box
                if not (
                    0 <= l < r <= candidate.width and 0 <= t < b <= candidate.height
                ):
                    raise ValueError("Invalid review crop")
                candidate = candidate.crop(box)
            candidate.thumbnail((900, 900))
            return candidate.convert("L" if gray else "RGB")

    def approve(self, key, *, visual_reviewed):
        from . import archive, engine
        import io

        if visual_reviewed is not True:
            raise ValueError("Individual visual review required")
        a, region, data = self.pending[key]
        if archive.identity(a, region) != a.job:
            raise ValueError("Stale candidate")
        if a.receipt:
            data = archive.mark_reviewed(data)
        a.visual_reviewed = True
        finish(a, region)
        result = engine.publish(a, region, io.BytesIO(data), a.output)
        self.base = None
        del self.pending[key]
        return result


def compact(report):
    result = {
        k: report[k]
        for k in (
            "held",
            "visual_review",
            "visual_reviewed",
            "processing",
            "reasons",
            "source",
            "destination",
            "region",
            "pending_id",
        )
        if k in report
    }
    for k in ("rapidretouch", "focus", "geometry_size", "reviewer", "verified_resume"):
        if k in report["stages"]:
            result[k] = report["stages"][k]
    if report["advisories"]:
        result["advisories"] = report["advisories"]
    return result
