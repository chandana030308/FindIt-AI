"""
utils/helpers.py - Safe image saving and small helpers for the report pages.

Safety rules used when saving an upload:
  * only .jpg, .jpeg and .png files are accepted
  * the file must be a real image (checked with Pillow, not just the name)
  * the size is limited by MAX_UPLOAD_SIZE_MB in config.py
  * the original file name is never used; a random name is generated instead
"""

import io
from pathlib import Path
from uuid import uuid4

from PIL import Image

import config

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
EXPECTED_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}


def validate_image(uploaded_file):
    """Return None if the upload is a valid image, otherwise an error message."""
    if uploaded_file is None:
        return None

    extension = Path(uploaded_file.name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        return "Please upload a JPG, JPEG or PNG image."

    max_bytes = config.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    data = uploaded_file.getvalue()
    if len(data) == 0:
        return "The uploaded file is empty."
    if len(data) > max_bytes:
        return f"The image is too large. The maximum size is {config.MAX_UPLOAD_SIZE_MB} MB."

    try:
        with Image.open(io.BytesIO(data)) as image:
            image_format = image.format
            image.verify()
    except Exception:
        return "This file is not a valid image. Please upload a different one."

    if image_format != EXPECTED_FORMATS[extension]:
        return "The file type does not match its extension. Please upload a real JPG or PNG image."
    return None


def save_uploaded_image(uploaded_file, folder, prefix):
    """
    Save a validated upload into `folder` under a random file name.
    Returns the path relative to the project folder (stored in the database),
    for example 'uploads/lost_items/lost_3f9c...a1.jpg'.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    extension = Path(uploaded_file.name).suffix.lower()
    file_path = folder / f"{prefix}_{uuid4().hex}{extension}"
    file_path.write_bytes(uploaded_file.getvalue())
    return file_path.relative_to(config.BASE_DIR).as_posix()


def delete_saved_file(relative_path):
    """Remove a file saved by save_uploaded_image (used when the database save fails)."""
    if not relative_path:
        return
    try:
        (config.BASE_DIR / relative_path).unlink(missing_ok=True)
    except OSError:
        pass


def make_reference(prefix, item_id):
    """Readable unique ID built from the database id, e.g. LOST-00012."""
    return f"{prefix}-{int(item_id):05d}"