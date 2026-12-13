import sqlite3
import tempfile
import unittest

from pathlib import Path
from io import BytesIO
from contextlib import closing

from PIL import Image
from flask import Flask
from recipe_api import create_recipe_blueprint

from recipe_database import initialize_recipe_database

from recipe_images import (
    MAX_UPLOAD,
    process_recipe_image,
    remove_recipe_image
)

from recipe_photo_api import create_recipe_photo_blueprint


class RecipePhotoTests(unittest.TestCase):

    def setUp(self):

        self.directory = tempfile.TemporaryDirectory()

        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)

        self.database = self.root / "test.db"

        self.images = self.root / "images"

        with closing(self.connect()) as conn:

            with conn:

                initialize_recipe_database(conn)

                conn.execute("""
                    INSERT INTO recipes(title)
                    VALUES ('Test Recipe')
                """)

        app = Flask(__name__)

        app.config["TESTING"] = True

        app.register_blueprint(
            create_recipe_photo_blueprint(
                self.connect,
                self.images
            )
        )

        app.register_blueprint(
            create_recipe_blueprint(
                self.connect,
                self.images
            )
        )

        self.client = app.test_client()

    def connect(self):

        conn = sqlite3.connect(self.database)

        conn.row_factory = sqlite3.Row

        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    def make_image(
        self,
        size=(1600, 900),
        fmt="JPEG",
        color="green"
    ):

        output = BytesIO()

        image = Image.new("RGB", size, color)

        image.save(output, format=fmt)

        return output.getvalue()

    def upload(self, data=None, recipe_id=1):

        if data is None:
            data = self.make_image()

        from werkzeug.test import EnvironBuilder

        with closing(BytesIO(data)) as upload:

            with closing(EnvironBuilder(
                path=f"/api/recipes/{recipe_id}/photo",
                method="POST",
                data={
                    "photo": (upload, "test.jpg")
                },
                content_type="multipart/form-data"
            )) as builder:

                environ = builder.get_environ()

                with closing(environ["wsgi.input"]):

                    return self.client.open(environ)

    def saved_path(self):

        with closing(self.connect()) as conn:

            return conn.execute("""
                SELECT photo_path
                FROM recipes WHERE id = 1
            """).fetchone()["photo_path"]

    def test_jpeg_processing(self):

        result = process_recipe_image(
            self.make_image()
        )

        with Image.open(BytesIO(result)) as image:

            self.assertEqual(image.format, "JPEG")

    def test_image_resize(self):

        result = process_recipe_image(
            self.make_image((2400, 1800))
        )

        with Image.open(BytesIO(result)) as image:

            self.assertEqual(image.size, (1200, 900))

    def test_small_image_not_enlarged(self):

        result = process_recipe_image(
            self.make_image((400, 300))
        )

        with Image.open(BytesIO(result)) as image:

            self.assertEqual(image.size, (400, 300))

    def test_png_conversion(self):

        result = process_recipe_image(
            self.make_image(fmt="PNG")
        )

        with Image.open(BytesIO(result)) as image:

            self.assertEqual(image.format, "JPEG")

    def test_webp_conversion(self):

        result = process_recipe_image(
            self.make_image(fmt="WEBP")
        )

        with Image.open(BytesIO(result)) as image:

            self.assertEqual(image.format, "JPEG")

    def test_metadata_removed(self):

        source = BytesIO()

        image = Image.new(
            "RGB", (300, 200), "green"
        )

        exif = Image.Exif()

        exif[270] = "Private family photograph"

        image.save(
            source,
            format="JPEG",
            exif=exif
        )

        result = process_recipe_image(
            source.getvalue()
        )

        with Image.open(BytesIO(result)) as saved:

            self.assertEqual(len(saved.getexif()), 0)

    def test_orientation_corrected(self):

        source = BytesIO()

        image = Image.new(
            "RGB", (300, 200), "green"
        )

        exif = Image.Exif()

        exif[274] = 6

        image.save(
            source,
            format="JPEG",
            exif=exif
        )

        result = process_recipe_image(
            source.getvalue()
        )

        with Image.open(BytesIO(result)) as saved:

            self.assertEqual(saved.size, (200, 300))

    def test_invalid_image_rejected(self):

        with self.assertRaises(ValueError):

            process_recipe_image(
                b"This is not an image"
            )

    def test_unsupported_format(self):

        with self.assertRaises(ValueError):

            process_recipe_image(
                self.make_image(fmt="BMP")
            )

    def test_oversized_upload(self):

        result = self.upload(
            b"x" * (MAX_UPLOAD + 1)
        )

        self.assertEqual(result.status_code, 413)

    def test_empty_image_rejected(self):

        result = self.upload(b"")

        self.assertEqual(result.status_code, 400)

    def test_upload_photo(self):

        response = self.upload()

        self.assertEqual(response.status_code, 200)

        path = response.get_json()["photo_path"]

        self.assertEqual(path, self.saved_path())

        self.assertTrue(
            (self.images / Path(path).name).exists()
        )

    def test_replace_photo(self):

        first = self.upload().get_json()["photo_path"]

        second = self.upload(
            self.make_image(color="red")
        ).get_json()["photo_path"]

        self.assertNotEqual(first, second)

        self.assertFalse(
            (self.images / Path(first).name).exists()
        )

        self.assertTrue(
            (self.images / Path(second).name).exists()
        )

    def test_remove_photo(self):

        path = self.upload().get_json()["photo_path"]

        response = self.client.delete(
            "/api/recipes/1/photo"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsNone(self.saved_path())

        self.assertFalse(
            (self.images / Path(path).name).exists()
        )

    def test_invalid_replacement_preserves_photo(self):

        path = self.upload().get_json()["photo_path"]

        result = self.upload(b"Invalid replacement")

        self.assertEqual(result.status_code, 400)

        self.assertEqual(self.saved_path(), path)

        self.assertTrue(
            (self.images / Path(path).name).exists()
        )

    def test_missing_recipe(self):

        result = self.upload(recipe_id=999)

        self.assertEqual(result.status_code, 404)

    def test_unsafe_photo_path_rejected(self):

        result = remove_recipe_image(
            "/static/recipe-images/../../test.db",
            self.images
        )

        self.assertFalse(result)

        self.assertTrue(self.database.exists())

    def test_remove_missing_photo(self):

        response = self.client.delete(
            "/api/recipes/1/photo"
        )

        self.assertEqual(response.status_code, 200)


    def test_delete_recipe_removes_photo(self):

        path = self.upload().get_json()["photo_path"]

        response = self.client.delete("/api/recipes/1")

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            (self.images / Path(path).name).exists()
        )

        result = self.client.get("/api/recipes/1")

        self.assertEqual(result.status_code, 404)


if __name__ == "__main__":
    unittest.main()
