"""FastAPI app: seeded replay, overlay JSON, win chance, and the agent trace."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from itg.web.service import view

STATIC = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Mission Winning", description="Synthetic match intelligence replay")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _payload(seed: int, persona: str, language: str, favorite: str | None, inject: int) -> dict:
    return view(seed=seed, persona=persona, language=language, favorite=favorite, inject=bool(inject))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/match")
def api_match(seed: int = 7, persona: str = "fan", language: str = "en",
              favorite: str | None = None, inject: int = 0) -> dict:
    return _payload(seed, persona, language, favorite, inject)


@app.get("/api/overlay")
def api_overlay(seed: int = 7, persona: str = "fan", language: str = "en",
                favorite: str | None = None, inject: int = 0) -> dict:
    data = _payload(seed, persona, language, favorite, inject)
    return {
        "seed": data["meta"]["seed"],
        "persona": data["persona"],
        "language": data["language"],
        "favorite": data["favorite"],
        "story": data["story"],
        "overlays": data["overlays"],
        "qa": data["qa"],
    }


@app.get("/api/win_prob")
def api_win_prob(seed: int = 7) -> dict:
    data = _payload(seed, "fan", "en", None, 0)
    return {
        "seed": data["meta"]["seed"],
        "winprob": data["winprob"],
        "win_prob": data["win_prob"],
    }


@app.get("/api/trace")
def api_trace(seed: int = 7, persona: str = "fan", language: str = "en",
              favorite: str | None = None, inject: int = 0) -> dict:
    data = _payload(seed, persona, language, favorite, inject)
    return {
        "seed": data["meta"]["seed"],
        "trace": data["trace"],
        "qa": data["qa"],
        "recovered": data["recovered"],
        "injected_claim": data["injected_claim"],
        "story": data["story"],
    }
