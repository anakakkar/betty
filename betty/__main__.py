"""Start the web service: python -m betty

Listens on $PORT (set by hosts like Railway), or 8000 locally.
"""
import logging
import os

import uvicorn

from .app import create_app

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    port = int(os.environ.get("PORT", "8000"))
    logging.getLogger("betty").info(
        "Starting Betty on port %s, database %s",
        port,
        os.environ.get("BETTY_DB_PATH", "betty.db"),
    )
    uvicorn.run(create_app(), host="0.0.0.0", port=port)
