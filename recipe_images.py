# ========================================
# MOORE FAMILY HUB - RECIPE IMAGE ENGINE
# ========================================

import re
import uuid
import warnings

from pathlib import Path
from io import BytesIO
from threading import Lock

from PIL import Image, ImageOps, UnidentifiedImageError


BASE = Path(__file__).resolve().parent

IMAGE_DIR = BASE / "static" / "recipe-images"

URL_PREFIX = "/static/recipe-images/"

MAX_UPLOAD = 10 * 1024 * 1024

MAX_PIXELS = 25_000_000

MAX_DIMENSIONS = (1200, 1200)

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

IMAGE_LOCK = Lock()


def process_recipe_image(data):

    if not data:
        raise ValueError("No image supplied")

    if len(data) > MAX_UPLOAD:
        raise ValueError("Photo exceeds the 10 MB limit")

    try:

        with IMAGE_LOCK:

            with warnings.catch_warnings():

                warnings.simplefilter(
                    "error",
                    Image.DecompressionBombWarning
                )

                with Image.open(BytesIO(data)) as original:

                    if original.format not in ALLOWED_FORMATS:
                        raise ValueError(
                            "Use a JPEG, PNG or WebP image"
                        )

                    if original.width * original.height > MAX_PIXELS:
                        raise ValueError(
                            "Photo exceeds 25 megapixels"
                        )

                    if getattr(original, "is_animated", False):
                        raise ValueError(
                            "Animated images are not supported"
                        )

                    image = ImageOps.exif_transpose(original)

                    image.thumbnail(
                        MAX_DIMENSIONS,
                        Image.Resampling.LANCZOS
                    )

                    rgba = image.convert("RGBA")

                    clean = Image.new(
                        "RGB",
                        rgba.size,
                        "white"
                    )

                    clean.paste(
                        rgba,
                        mask=rgba.getchannel("A")
                    )

                    output = BytesIO()

                    clean.save(
                        output,
                        format="JPEG",
                        quality=82,
                        optimize=True
                    )

                    return output.getvalue()

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning
    ) as error:

        raise ValueError(
            "Invalid or unsupported image"
        ) from error


def store_recipe_image(
    recipe_id,
    data,
    image_dir=IMAGE_DIR
):

    processed = process_recipe_image(data)

    image_dir = Path(image_dir)

    image_dir.mkdir(parents=True, exist_ok=True)

    filename = (
        f"recipe-{recipe_id}-{uuid.uuid4().hex}.jpg"
    )

    destination = image_dir / filename

    temporary = destination.with_suffix(".tmp")

    try:

        temporary.write_bytes(processed)

        temporary.replace(destination)

    finally:

        temporary.unlink(missing_ok=True)

    return URL_PREFIX + filename


def remove_recipe_image(
    photo_path,
    image_dir=IMAGE_DIR
):

    if not isinstance(photo_path, str):
        return False

    if not photo_path.startswith(URL_PREFIX):
        return False

    filename = photo_path[len(URL_PREFIX):]

    if not re.fullmatch(
        r"recipe-\d+-[a-f0-9]{32}\.jpg",
        filename
    ):
        return False

    destination = Path(image_dir) / filename

    try:

        destination.unlink(missing_ok=True)

        return True

    except OSError:

        return False
