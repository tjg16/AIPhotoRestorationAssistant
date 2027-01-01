"""Local review routing. No network calls or image payloads."""

import json
import sys


class ReviewRequired(Exception):
    """The engine withheld this derivative for an individual visual check."""

    def __init__(self, report):
        self.report = report
        super().__init__(json.dumps(report))


def start(a):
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
    reasons = list(dict.fromkeys(a.reasons))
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
