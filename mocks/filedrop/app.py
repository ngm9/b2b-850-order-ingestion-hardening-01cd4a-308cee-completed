"""Mock file-drop adapter (stands in for OIC FTP inbound) over mounted /data."""
from __future__ import annotations

import os
import shutil

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

app = FastAPI()

INBOUND = "/data/inbound"
ARCHIVE = "/data/archive"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/files")
def list_files() -> dict:
    os.makedirs(INBOUND, exist_ok=True)
    names = sorted(f for f in os.listdir(INBOUND) if f.endswith(".edi"))
    return {"files": names}


@app.get("/files/{name}", response_class=PlainTextResponse)
def read_file(name: str) -> str:
    path = os.path.join(INBOUND, name)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="not found")
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


@app.post("/files/{name}/archive")
def archive_file(name: str) -> dict:
    os.makedirs(ARCHIVE, exist_ok=True)
    src = os.path.join(INBOUND, name)
    if not os.path.isfile(src):
        raise HTTPException(status_code=404, detail="not found")
    shutil.move(src, os.path.join(ARCHIVE, name))
    return {"status": "archived", "name": name}
