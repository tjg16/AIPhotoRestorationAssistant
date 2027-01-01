"""In-memory quality, geometry and likeness checks. No enrollment or saved features."""

import sys
from functools import lru_cache
import cv2 as cv
import numpy as np
from PIL import Image, ImageOps
from .models import path, session, tensor


def log(*args):
    print(*args, file=sys.stderr)


def gray(a):
    return cv.cvtColor(a, cv.COLOR_RGB2GRAY)


def small(a, n=1400):
    s = min(1, n / max(a.shape[:2]))
    return (
        cv.resize(
            a,
            (max(1, round(a.shape[1] * s)), max(1, round(a.shape[0] * s))),
            interpolation=cv.INTER_AREA,
        )
        if s < 1
        else a
    )


def detect(a):
    if min(a.shape[:2]) < 48:
        return []
    b = small(a, 1800)
    d = cv.FaceDetectorYN.create(path("yunet"), "", b.shape[1::-1], 0.76)
    rows = d.detect(cv.cvtColor(b, cv.COLOR_RGB2BGR))[1]
    if rows is None:
        return []
    rows[:, :14] *= a.shape[1] / b.shape[1]
    return sorted(rows, key=lambda r: r[0])


@lru_cache(1)
def encoder():
    return cv.FaceRecognizerSF.create(path("sface"), "")


def features(a, rows):
    b = cv.cvtColor(a, cv.COLOR_RGB2BGR)
    net = encoder()
    fs = []
    for r in rows:
        f = net.feature(net.alignCrop(b, r)).flatten().copy()
        fs.append(f / max(1e-8, np.linalg.norm(f)))
    return np.asarray(fs)


class Guard:
    def __init__(self, source, reference=None):
        self.original = source
        self.size = source.shape[1::-1]
        self.all_rows = detect(source)
        self.rows = [r for r in self.all_rows if r[2] >= 42]
        self.ref = None
        if self.rows:
            self.base = features(source, self.rows)
            self.texture = self.face_texture(source)
        if reference:
            with Image.open(reference) as im:
                ref = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
            refs = detect(ref)
            if (
                len(self.all_rows) != 1
                or len(self.rows) != 1
                or len(refs) != 1
                or refs[0][2] < 42
            ):
                raise ValueError(
                    "Reference guidance requires a single clear face in each photo"
                )
            self.ref = features(ref, refs)[0]
            self.start = float(self.base[0] @ self.ref)
            if not self.start >= 0.48:
                raise ValueError(
                    "Reference too dissimilar or uncertain. Check the source pair."
                )

    def face_texture(self, a):
        result = []
        for x, y, w, h in (r[:4] for r in self.rows):
            crop = a[
                max(0, int(y + 0.12 * h)) : int(y + 0.9 * h),
                max(0, int(x + 0.12 * w)) : int(x + 0.88 * w),
            ]
            if crop.size == 0:
                result.append(1.0)
                continue
            f = gray(cv.resize(crop, (96, 96), interpolation=cv.INTER_AREA))
            result.append(cv.absdiff(f, cv.GaussianBlur(f, (5, 5), 1)).mean() + 0.5)
        return np.array(result)

    def compare(self, a):
        if not self.rows:
            return True, 0.0
        if self.size != a.shape[1::-1]:
            a = cv.resize(a, self.size, interpolation=cv.INTER_AREA)
        texture = self.face_texture(a) / self.texture
        if np.any((texture < 0.57) | (texture > 1.8)):
            return False, 0.0
        f = features(a, self.rows)
        similarity = float(np.min((self.base * f).sum(1)))
        delta = float(f[0] @ self.ref) - self.start if self.ref is not None else 0.0
        return similarity >= 0.87 and delta >= -0.035, 25 * (
            similarity - 1
        ) + 50 * delta


def rectify(a, required=False):
    b = small(a, 1200)
    h, w = b.shape[:2]
    edge = cv.Canny(cv.GaussianBlur(gray(b), (5, 5), 1), 35, 100)
    cs = cv.findContours(
        cv.morphologyEx(edge, cv.MORPH_CLOSE, np.ones((5, 5), np.uint8)),
        cv.RETR_LIST,
        cv.CHAIN_APPROX_SIMPLE,
    )[0]
    for c in sorted(cs, key=cv.contourArea, reverse=True)[:12]:
        area = cv.contourArea(c) / (w * h)
        if not (0.32 if required else 0.60) < area < 0.985:
            continue
        q = cv.approxPolyDP(c, 0.018 * cv.arcLength(c, True), True)
        if len(q) != 4 or not cv.isContourConvex(q):
            continue
        q = q.reshape(4, 2).astype(np.float32)
        q = np.roll(q, -np.argmin(q.sum(1)), axis=0)
        if q[1, 0] < q[3, 0]:
            q = q[[0, 3, 2, 1]]
        if np.any(q < 2) or np.any(q > np.array([w, h]) - 3):
            continue
        if (
            not required
            and np.max(abs(q / [w, h] - np.array([[0, 0], [1, 0], [1, 1], [0, 1]])))
            > 0.18
        ):
            continue
        q *= np.float32([a.shape[1] / w, a.shape[0] / h])
        d = np.roll(q, -1, axis=0) - q
        lengths = np.linalg.norm(d, axis=1)
        unit = d / lengths[:, None]
        if np.max(abs((unit * np.roll(unit, 1, axis=0)).sum(1))) > 0.45:
            continue
        if (
            not required
            and np.max(abs(unit[[0, 2], 1]).tolist() + abs(unit[[1, 3], 0]).tolist())
            < 0.022
        ):
            continue
        W, H = np.rint(np.maximum(lengths[:2], lengths[2:])).astype(int)
        mat = cv.getPerspectiveTransform(
            q, np.float32([[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]])
        )
        log("Rectified boundary", q.round().astype(int).tolist())
        return mat, (int(W), int(H))
    if required:
        raise ValueError("No reliable print boundary found")
    return None


@lru_cache(1)
def judge():
    return session("dbcnn_model")


def quality(a):
    image = cv.resize(a, (224, 224), interpolation=cv.INTER_AREA)
    x = (
        tensor(image) - np.float32([0.485, 0.456, 0.406])[None, :, None, None]
    ) / np.float32([0.229, 0.224, 0.225])[None, :, None, None]
    score = float(judge().run(None, {"input": x})[0].item())
    if not np.isfinite(score):
        raise ValueError("Invalid visual quality score")
    return score * 100


def stats(a):
    y = gray(a)
    hf = cv.absdiff(y, cv.GaussianBlur(y, (3, 3), 0.8))
    return (
        np.percentile(y, 99) - np.percentile(y, 1),
        float(np.mean((y <= 1) | (y >= 254))),
        float(hf.mean()),
    )


class Ranking:
    def __init__(self, base, guard):
        self.guard = guard
        self.base = small(base)
        self.span, self.clip, self.hf = stats(self.base)
        y = gray(self.base)
        self.top = cv.dilate(y, None).astype("int16")
        self.bottom = cv.erode(y, None).astype("int16")
        self.edges = self.top - self.bottom > 32
        self.scores = {}
        self.best = -np.inf
        self.winner = None

    def offer(self, name, a, bonus=0):
        self.scores[name] = "rejected"
        b = small(a)
        span, clip, hf = stats(b)
        ratio = (hf + 0.25) / (self.hf + 0.25)
        diff = cv.absdiff(gray(b), gray(self.base))
        if clip > self.clip + 0.012 or not 0.58 < ratio < 1.65 or diff.mean() > 20:
            log("Rejected tone or texture change", name)
            return
        ok, identity = self.guard.compare(a)
        if not ok:
            log("Rejected face change", name)
            return
        # Penalize local overshoot along contrast edges after global tone changes.
        change = gray(b).astype("int16") - gray(self.base)
        local = gray(b).astype("int16") - cv.GaussianBlur(change, (0, 0), 3)
        halo = np.maximum(local - self.top, self.bottom - local)[self.edges]
        ringing = float(np.mean(halo > 8)) if len(halo) else 0.0
        if ringing > 0.15:
            log("Rejected edge halos", name)
            return
        q = quality(b)
        score = (
            q
            - 25 * ringing
            + bonus
            + identity
            - 130 * max(0, clip - self.clip)
            - 5 * abs(np.log(ratio))
            - 0.06 * diff.mean()
            + 0.05 * min(30, span - self.span)
        )
        log(name, "DBCNN", round(q, 2), "combined", round(score, 2))
        self.scores[name] = round(float(score), 3)
        if score > self.best:
            self.best, self.winner, self.label = score, a, name
