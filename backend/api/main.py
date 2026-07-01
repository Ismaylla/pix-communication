"""FastAPI bridge between the audit log (written by the consumer) and the
Next.js dashboard.

Endpoints
---------
GET  /health                 -> service status
GET  /api/audit?limit=N      -> last N parsed log entries (default 100)
WS   /ws/audit               -> streams new audit entries as JSON in real time
"""
from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from common.config import API_HOST, API_PORT, AUDIT_LOG_PATH

LOG_LINE_RE = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s+"
    r"(?P<txId>\S+)\s+\|\s+"
    r"(?P<sender>[^|]+?)\s+\|\s+"
    r"(?P<receiver>[^|]+?)\s+\|\s+"
    r"(?P<amount>[\d.]+)\s*$"
)


def parse_line(line: str) -> dict[str, Any] | None:
    match = LOG_LINE_RE.match(line.strip())
    if not match:
        return None
    return {
        "timestamp": match.group("ts"),
        "transactionId": match.group("txId"),
        "senderBank": match.group("sender").strip(),
        "receiverBank": match.group("receiver").strip(),
        "amount": float(match.group("amount")),
        "raw": line.rstrip("\n"),
    }


app = FastAPI(title="Central Bank Audit API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _log_path() -> Path:
    return Path(AUDIT_LOG_PATH).resolve()


@app.get("/health")
def health() -> dict[str, Any]:
    path = _log_path()
    return {
        "status": "ok",
        "auditLog": str(path),
        "exists": path.exists(),
        "sizeBytes": path.stat().st_size if path.exists() else 0,
    }


@app.get("/api/audit")
def list_audit(limit: int = 100) -> dict[str, Any]:
    """Return the last ``limit`` parsed entries from the audit log."""
    path = _log_path()
    if not path.exists():
        return {"count": 0, "entries": []}

    with path.open("r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    tail = lines[-max(1, limit):] if limit > 0 else lines
    entries = [e for e in (parse_line(ln) for ln in tail) if e is not None]
    return {"count": len(entries), "entries": entries}


async def _tail_file(path: Path, poll_interval: float = 0.5):
    """Async generator yielding new lines appended to ``path``."""
    # Wait until the file exists.
    while not path.exists():
        await asyncio.sleep(poll_interval)

    with path.open("r", encoding="utf-8", errors="replace") as fh:
        fh.seek(0, 2)  # seek to end -> only yield new lines
        while True:
            line = fh.readline()
            if not line:
                await asyncio.sleep(poll_interval)
                continue
            yield line


@app.websocket("/ws/audit")
async def ws_audit(websocket: WebSocket) -> None:
    await websocket.accept()
    path = _log_path()

    # Send a small backlog so clients see recent activity immediately.
    if path.exists():
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            backlog = fh.readlines()[-20:]
        for line in backlog:
            entry = parse_line(line)
            if entry:
                await websocket.send_json({"type": "entry", "data": entry})

    try:
        async for line in _tail_file(path):
            entry = parse_line(line)
            if entry:
                await websocket.send_json({"type": "entry", "data": entry})
    except WebSocketDisconnect:
        return
    except Exception as exc:  # noqa: BLE001
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        finally:
            await websocket.close()


def main() -> None:
    import uvicorn

    uvicorn.run(
        "api.main:app",
        host=API_HOST,
        port=API_PORT,
        reload=False,
    )


if __name__ == "__main__":
    main()
