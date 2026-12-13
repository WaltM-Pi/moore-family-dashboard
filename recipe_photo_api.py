# ========================================
# MOORE FAMILY HUB - RECIPE PHOTO API
# ========================================

from contextlib import closing

from flask import Blueprint, request, jsonify

from recipe_images import (
    IMAGE_DIR,
    MAX_UPLOAD,
    store_recipe_image,
    remove_recipe_image
)


def create_recipe_photo_blueprint(
    connection_factory,
    image_dir=IMAGE_DIR
):

    api = Blueprint("recipe_photo_api", __name__)

    @api.post("/api/recipes/<int:recipe_id>/photo")
    def upload_photo(recipe_id):

        content_length = request.content_length

        if content_length is None:

            return jsonify(
                error="Upload requires a content length"
            ), 411

        if content_length > MAX_UPLOAD + 65536:

            return jsonify(
                error="Photo exceeds the 10 MB limit"
            ), 413

        photo = request.files.get("photo")

        if photo is None:

            return jsonify(
                error="Please select a photograph"
            ), 400

        data = photo.stream.read(MAX_UPLOAD + 1)

        if len(data) > MAX_UPLOAD:

            return jsonify(
                error="Photo exceeds the 10 MB limit"
            ), 413

        with closing(connection_factory()) as conn:

            existing = conn.execute(
                "SELECT id FROM recipes WHERE id = ?",
                (recipe_id,)
            ).fetchone()

        if existing is None:

            return jsonify(
                error="Recipe not found"
            ), 404

        try:

            new_path = store_recipe_image(
                recipe_id,
                data,
                image_dir
            )

        except ValueError as error:

            return jsonify(
                error=str(error)
            ), 400

        old_path = None

        try:

            with closing(connection_factory()) as conn:

                with conn:

                    conn.execute("BEGIN IMMEDIATE")

                    recipe = conn.execute("""
                        SELECT photo_path
                        FROM recipes
                        WHERE id = ?
                    """, (recipe_id,)).fetchone()

                    if recipe is None:

                        remove_recipe_image(
                            new_path,
                            image_dir
                        )

                        return jsonify(
                            error="Recipe not found"
                        ), 404

                    old_path = recipe["photo_path"]

                    conn.execute("""
                        UPDATE recipes
                        SET photo_path = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    """, (new_path, recipe_id))

        except Exception:

            remove_recipe_image(new_path, image_dir)

            raise

        remove_recipe_image(old_path, image_dir)

        return jsonify(
            message="Recipe photo saved",
            photo_path=new_path
        )

    @api.delete("/api/recipes/<int:recipe_id>/photo")
    def delete_photo(recipe_id):

        with closing(connection_factory()) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                recipe = conn.execute("""
                    SELECT photo_path
                    FROM recipes
                    WHERE id = ?
                """, (recipe_id,)).fetchone()

                if recipe is None:

                    return jsonify(
                        error="Recipe not found"
                    ), 404

                old_path = recipe["photo_path"]

                conn.execute("""
                    UPDATE recipes
                    SET photo_path = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (recipe_id,))

        remove_recipe_image(old_path, image_dir)

        return jsonify(
            message="Recipe photo removed",
            photo_path=None
        )

    return api
