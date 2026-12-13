import json
import re
import sqlite3
import requests

from pathlib import Path
from io import BytesIO
from html import unescape
from urllib.parse import urlparse
from threading import Lock

from PIL import Image, ImageOps

BASE = Path(__file__).resolve().parent
DATABASE = BASE / "dashboard.db"
IMAGE_DIR = BASE / "static" / "meal-images"

IMAGE_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent":
        "MooreFamilyHub/1.0 "
        "(https://github.com/WaltM-Pi/moore-family-dashboard)"
}

IMAGE_LOCK = Lock()

MAX_DOWNLOAD = 8 * 1024 * 1024

ALLOWED_HOSTS = {
    "upload.wikimedia.org",
    "thumb.wikimedia.org"
}

ALLOWED_LICENSES = {
    "CC BY 2.0",
    "CC BY 2.5",
    "CC BY 3.0",
    "CC BY 4.0",
    "CC BY-SA 2.0",
    "CC BY-SA 2.5",
    "CC BY-SA 3.0",
    "CC BY-SA 4.0",
    "CC0",
    "CC0 1.0",
    "Public domain"
}

SEARCH_OVERRIDES = {
    "Homemade Lasagna": "meaty lasagna",
    "Homemade Beef Chili": "beef chili",
    "Homemade Pizza": "pizza",
    "Homemade Mac and Cheese": "macaroni and cheese",
    "Beef and Broccoli": "beef broccoli stir fry",
    "Ground Turkey Tacos": "ground turkey tacos",
    "Loaded Baked Potatoes": "loaded baked potato",
    "Turkey Meatballs and Spaghetti":
        "turkey meatballs spaghetti"
}


def clean_text(value):
    return unescape(
        re.sub(r"<[^>]+>", "", str(value))
    ).strip()


def safe_image_url(url):
    parsed = urlparse(url)

    return (
        parsed.scheme == "https"
        and parsed.hostname in ALLOWED_HOSTS
    )


def search_photographs(title):

    query = SEARCH_OVERRIDES.get(title, title)

    response = requests.get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": query + " filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": 8,
            "prop": "imageinfo",
            "iiprop": "url|mime|extmetadata",
            "iiurlwidth": 800,
            "iiextmetadatafilter":
                "Artist|LicenseShortName|LicenseUrl|Attribution"
        },
        headers=HEADERS,
        timeout=15
    )

    response.raise_for_status()

    pages = response.json().get(
        "query", {}
    ).get("pages", {})

    candidates = []

    for page in pages.values():

        info = page.get("imageinfo", [{}])[0]
        metadata = info.get("extmetadata", {})

        def field(name):
            return clean_text(
                metadata.get(name, {}).get("value", "")
            )

        license_name = field("LicenseShortName")
        image_url = info.get("thumburl", "")

        if license_name not in ALLOWED_LICENSES:
            continue

        if not safe_image_url(image_url):
            continue

        if info.get("mime") not in (
            "image/jpeg",
            "image/png",
            "image/webp"
        ):
            continue

        candidates.append({
            "title": page["title"],
            "url": image_url,
            "artist": field("Artist"),
            "attribution": field("Attribution"),
            "license": license_name,
            "license_url": field("LicenseUrl"),
            "source_url": info.get("descriptionurl", "")
        })

    return candidates


def download_photograph(candidate, meal_id):

    with requests.get(
        candidate["url"],
        headers=HEADERS,
        timeout=(5, 20),
        stream=True,
        allow_redirects=False
    ) as response:

        if response.status_code != 200:
            raise ValueError("Image download failed")

        data = bytearray()

        for chunk in response.iter_content(65536):

            data.extend(chunk)

            if len(data) > MAX_DOWNLOAD:
                raise ValueError("Image exceeds size limit")

    with Image.open(BytesIO(data)) as original:

        if original.width * original.height > 20000000:
            raise ValueError("Image dimensions too large")

        image = ImageOps.exif_transpose(original)
        image = image.convert("RGB")

        image.thumbnail(
            (800, 800),
            Image.Resampling.LANCZOS
        )

        filename = f"meal-{meal_id}.webp"
        destination = IMAGE_DIR / filename

        image.save(
            destination,
            "WEBP",
            quality=82
        )

    result = dict(candidate)

    result["image_path"] = f"/static/meal-images/{filename}"
    result["modifications"] = "Resized and converted to WebP"
    result["illustrative"] = True

    metadata_path = IMAGE_DIR / f"meal-{meal_id}.json"

    metadata_path.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8"
    )

    return result


def get_cached_image(meal_id):

    metadata_path = IMAGE_DIR / f"meal-{meal_id}.json"
    image_path = IMAGE_DIR / f"meal-{meal_id}.webp"

    if metadata_path.exists() and image_path.exists():

        return json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

    return None


def save_meal_image(meal_id, candidate):

    with IMAGE_LOCK:

        result = download_photograph(candidate, meal_id)

        with sqlite3.connect(DATABASE) as conn:

            conn.execute("""
                UPDATE meal_suggestions
                SET image_path = ?
                WHERE id = ?
            """, (result["image_path"], meal_id))

        return result
