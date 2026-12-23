"""Vercel Serverless FastAPI Entrypoint."""

from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

ROOT = str(Path(__file__).resolve().parent.parent)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    from backend.main import app  # noqa: E402, F401
except Exception as exc:  # pragma: no cover - serverless diagnostic fallback
    _IMPORT_ERROR = {
        "error": "BACKEND_IMPORT_FAILED",
        "type": type(exc).__name__,
        "detail": str(exc),
        "traceback": traceback.format_exc(),
        "root": ROOT,
        "cwd": str(Path.cwd()),
    }

    async def app(scope, receive, send):  # type: ignore[no-redef]
        if scope["type"] == "lifespan":
            while True:
                msg = await receive()
                if msg["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif msg["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        body = json.dumps(_IMPORT_ERROR).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 500,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
