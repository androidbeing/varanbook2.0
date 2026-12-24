"""
The website and the released mobile app rely on the API, so any change to its
description must be deliberate.

After an intended change, update the saved copy and review its diff:
    UPDATE_API_SNAPSHOT=1 pytest tests/test_api_contract.py --no-cov
"""

import json
import os
from pathlib import Path

from fastapi import FastAPI

SNAPSHOT = Path(__file__).parent / "snapshots" / "openapi.json"


def test_api_description_is_unchanged(app: FastAPI):
    current = json.loads(json.dumps(app.openapi()))
    del current["info"]["title"]  # APP_NAME, which each environment sets
    if os.getenv("UPDATE_API_SNAPSHOT"):
        SNAPSHOT.write_text(
            json.dumps(current, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    saved = json.loads(SNAPSHOT.read_text(encoding="utf-8"))

    # Compared piece by piece, so a failure names the address or schema.
    assert current["paths"].keys() == saved["paths"].keys()
    for path, operations in saved["paths"].items():
        assert current["paths"][path] == operations, path
    assert current == saved
