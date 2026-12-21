"""
config.py - Central settings for FindIt AI.

Every other file (app.py, database.py, future pages) should import its
settings from here, so a value only has to be changed in one place.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Project information
# ---------------------------------------------------------------------------
PROJECT_NAME = "FindIt AI"
PROJECT_TAGLINE = "Lost Something? Let AI Find It."
PROJECT_FULL_NAME = "FindIt AI - Lost and Found Matching System"
PROJECT_VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Folder and file paths (all relative to the folder that contains config.py)
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = DATA_DIR / "findit_ai.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"   # used by SQLAlchemy

UPLOAD_DIR = BASE_DIR / "uploads"
LOST_UPLOAD_DIR = UPLOAD_DIR / "lost_items"
FOUND_UPLOAD_DIR = UPLOAD_DIR / "found_items"

# ---------------------------------------------------------------------------
# Application settings
# ---------------------------------------------------------------------------
REPORT_TYPES = ["Lost", "Found"]
ITEM_STATUSES = ["Open", "Matched", "Recovered"]
DEFAULT_ITEM_STATUS = "Open"

# Where a found item is right now (chosen by the finder on the Report Found Item page)
FOUND_CUSTODY_OPTIONS = [
    "Safe with me",
    "Submitted to college/security office",
    "Handed over to authorities",
]

ITEM_CATEGORIES = [
    "Electronics",
    "Documents",
    "Accessories",
    "Bags",
    "Clothing",
    "Jewellery",
    "Books",
    "Others",
]

# Image uploads
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_UPLOAD_SIZE_MB = 5

# Accounts
MIN_PASSWORD_LENGTH = 6
PASSWORD_HASH_ITERATIONS = 200_000

# Matching (used later when the AI matching is built)
# The three weights should add up to 1.0
MATCH_WEIGHTS = {"text": 0.5, "image": 0.3, "location": 0.2}
MATCH_THRESHOLD = 0.60            # minimum final score to show a match
MAX_MATCH_DISTANCE_KM = 5.0       # items further apart score 0 for location
DATE_FULL_SCORE_DAYS = 3          # found within 3 days of being lost = full date score
DATE_ZERO_SCORE_DAYS = 30         # found 30 or more days later = date score 0


# ---------------------------------------------------------------------------
# Create the required folders automatically
# ---------------------------------------------------------------------------
def create_required_folders():
    """Create the data and upload folders if they do not exist yet."""
    for folder in (DATA_DIR, UPLOAD_DIR, LOST_UPLOAD_DIR, FOUND_UPLOAD_DIR):
        folder.mkdir(parents=True, exist_ok=True)


# Runs as soon as any file imports config
create_required_folders()


if __name__ == "__main__":
    print(f"{PROJECT_NAME}: {PROJECT_TAGLINE}")
    print("Database      :", DATABASE_PATH)
    print("Lost uploads  :", LOST_UPLOAD_DIR)
    print("Found uploads :", FOUND_UPLOAD_DIR)