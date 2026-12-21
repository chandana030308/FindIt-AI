"""
modules/image_matching.py - Basic comparison of two item photos.

IMPORTANT: this is a real comparison of the two image files, but it is a BASIC
one. It measures how similar the COLOURS and the overall LAYOUT of the photos
are (Pillow + NumPy only). It does not recognise objects, so two different
black wallets can look similar and the same wallet photographed on different
backgrounds can look different. That is why it gets a smaller weight than text
and why the page labels it "basic".

How the score is built (0.0 to 1.0):
    colour  : 64-bin RGB histogram of the centre of the photo, compared with
              histogram intersection
    layout  : 64-bit "difference hash" of a tiny grey version, compared with
              the share of equal bits
    raw     = 0.7 * colour + 0.3 * layout
    score   = (raw - 0.5) / 0.5, limited to 0..1
              (photos of different things usually have raw below 0.5, so they score ~0)

compare_images() returns None when a score cannot be calculated (no photo, file
missing or not readable). The caller must treat None as "not compared".
"""

import os
from functools import lru_cache

import numpy as np
from PIL import Image

import config

RAW_FLOOR = 0.5           # raw similarity below this counts as 'not similar'
COLOUR_WEIGHT = 0.7
LAYOUT_WEIGHT = 0.3


def _full_path(relative_path):
    return config.BASE_DIR / relative_path


@lru_cache(maxsize=512)
def _fingerprint_cached(full_path, modified_time):
    """Colour histogram and layout hash of one photo (cached per file version)."""
    with Image.open(full_path) as image:
        image = image.convert("RGB")
        width, height = image.size
        # Keep the centre 80% so borders and backgrounds matter less
        left, top = int(width * 0.1), int(height * 0.1)
        image = image.crop((left, top, max(left + 1, width - left), max(top + 1, height - top)))

        small = np.asarray(image.resize((64, 64)), dtype=np.int32)
        bins = (small // 64)                                    # 4 levels per channel
        index = bins[..., 0] * 16 + bins[..., 1] * 4 + bins[..., 2]
        histogram = np.bincount(index.ravel(), minlength=64).astype(float)
        histogram /= histogram.sum()

        grey = np.asarray(image.convert("L").resize((9, 8)), dtype=float)
        bits = (grey[:, 1:] > grey[:, :-1]).ravel()             # 64 bits
    return histogram, bits


def _fingerprint(relative_path):
    full_path = _full_path(relative_path)
    return _fingerprint_cached(str(full_path), os.stat(full_path).st_mtime_ns)


def compare_images(path_a, path_b):
    """
    Compare two photos given as paths relative to the project folder.
    Returns {"score": 0-1, "colour": 0-1, "layout": 0-1} or None if not comparable.
    """
    if not path_a or not path_b:
        return None
    try:
        histogram_a, bits_a = _fingerprint(path_a)
        histogram_b, bits_b = _fingerprint(path_b)
    except Exception:
        return None

    colour = float(np.minimum(histogram_a, histogram_b).sum())
    layout = 1.0 - float(np.count_nonzero(bits_a != bits_b)) / bits_a.size
    raw = COLOUR_WEIGHT * colour + LAYOUT_WEIGHT * layout
    score = max(0.0, min(1.0, (raw - RAW_FLOOR) / (1.0 - RAW_FLOOR)))
    return {"score": score, "colour": colour, "layout": layout}