import hashlib
import io
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps
from pydantic import BaseModel

from app.exams.schemas import MAX_IMAGE_SIDE

LOSSY_QUALITY = 90
# Lossless is kept while it is at most this many times the lossy size.
LOSSLESS_MAX_RATIO = 2


class StoredImage(BaseModel):
    hash: str
    width: int
    height: int


@dataclass(frozen=True)
class ConvertedImage:
    stored: StoredImage
    data: bytes


def convert(path: Path) -> ConvertedImage:
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened)
    has_alpha = image.mode in ("RGBA", "LA") or "transparency" in image.info
    image = image.convert("RGBA" if has_alpha else "RGB")
    image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)

    lossless = encode(image, lossless=True)
    lossy = encode(image, lossless=False)
    data = lossless if len(lossless) <= LOSSLESS_MAX_RATIO * len(lossy) else lossy
    hash = hashlib.sha256(data).hexdigest()
    return ConvertedImage(
        StoredImage(hash=hash, width=image.width, height=image.height), data
    )


def encode(image: Image.Image, *, lossless: bool) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", lossless=lossless, quality=LOSSY_QUALITY, method=6)
    return buffer.getvalue()


def save(media_dir: Path, image: ConvertedImage) -> bool:  # True when the file is new
    target = media_dir / f"{image.stored.hash}.webp"
    if target.exists():
        return False
    media_dir.mkdir(parents=True, exist_ok=True)
    # Written aside and renamed, so an interrupted import never leaves half a file.
    fd, temporary = tempfile.mkstemp(dir=media_dir, suffix=".tmp")
    os.fchmod(fd, 0o644)  # mkstemp makes it private, and nginx reads it as another user
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(image.data)
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return True


def media_url(hash: str) -> str:
    return f"/media/{hash}.webp"
