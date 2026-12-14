# ========================================
# MOORE FAMILY HUB - PRODUCTION SERVER
# ========================================

import logging
import os

from waitress import serve

from app import app, init_db, init_recipe_book


def main():

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s"
    )

    logger = logging.getLogger("moore-family-hub")

    logger.info("Initializing Family Hub database")

    init_db()
    init_recipe_book()

    host = os.environ.get(
        "FAMILY_HUB_HOST", "0.0.0.0"
    )

    port = int(os.environ.get(
        "FAMILY_HUB_PORT", "5000"
    ))

    logger.info(
        "Starting Moore Family Hub on %s:%s",
        host,
        port
    )

    serve(
        app,
        host=host,
        port=port,
        threads=4,
        connection_limit=50,
        channel_timeout=120,
        max_request_body_size=16 * 1024 * 1024
    )


if __name__ == "__main__":
    main()
