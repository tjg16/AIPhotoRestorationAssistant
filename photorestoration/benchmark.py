"""Repeatable synthetic comparison. No stored test images."""

import cv2 as cv, numpy as np
from .enhance import damage
from .film import clean


def benchmark():
    y, x = np.indices((480, 640))
    base = np.repeat(
        (60 + 125 * x / 640 + 12 * np.sin(y / 60)).astype("uint8")[:, :, None],
        3,
        axis=2,
    )
    cv.putText(base, "1937", (210, 370), cv.FONT_HERSHEY_SIMPLEX, 1, (15, 15, 15), 2)
    scratched = base.copy()
    scratched[120:280, 190:192] = 255
    scratched[50:52, 480:482] = 0
    stained = base.copy()
    stained[120:160, 200:240] += np.array([12, 6, -40], np.int16).astype("uint8")
    for name, damaged, restored in [
        (
            "scratch",
            scratched,
            cv.inpaint(scratched, damage(scratched, []), 3, cv.INPAINT_TELEA),
        ),
        (
            "discoloration",
            stained,
            clean(stained, [], np.zeros(base.shape[:2], np.uint8), False, True),
        ),
    ]:
        before, after = cv.PSNR(base, damaged), cv.PSNR(base, restored)
        print(name, "PSNR dB", round(before, 2), "to", round(after, 2))
        if after <= before:
            raise RuntimeError(name + " benchmark regression")
