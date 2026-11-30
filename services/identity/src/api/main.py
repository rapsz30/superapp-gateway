from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api.errors import pasang_penangan
from src.api.routes import ai_pemakaian, akademik, analitik, audit, auth, internal, judul, obrolan_judul, orang, panduan, pengajuan, penugasan, ringkasan, struktur
from src.domain import akun_alurkerja, asesmen_microcred


@asynccontextmanager
async def _hidup(_: FastAPI):
    # Masing-masing None bila fiturnya tidak dikonfigurasi.
    latar = [akun_alurkerja.mulai_latar(), asesmen_microcred.mulai_latar()]
    yield
    for berhenti in latar:
        if berhenti:
            berhenti.set()


app = FastAPI(title="identity", version="0.1.0", lifespan=_hidup)
pasang_penangan(app)


@app.get("/health", tags=["sistem"])
def health() -> dict:
    return {"status": "ok"}


for modul in (auth, struktur, orang, penugasan, pengajuan, panduan, akademik, audit, ringkasan, analitik, judul, obrolan_judul, internal, ai_pemakaian):
    app.include_router(modul.router)
