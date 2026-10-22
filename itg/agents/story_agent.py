"""Story agent: persona, language, and favourite-player recaps from grounded facts.

Offline templates in itg/narrative.py are the default. A configured model may
rephrase them; the QA agent checks the result and this agent falls back to the
template when the check fails.
"""
from __future__ import annotations

from itg import narrative
from itg.llm import complete


def recap(meta: dict, state: dict, moments: list[dict], swings: list[dict] | None = None,
          persona: str = "fan", language: str = "English", favorite_player: str | None = None,
          final: dict | None = None, allow_model: bool = True) -> str:
    fallback = narrative.render_recap(
        meta, state, moments, swings or [], persona, language, favorite_player, final,
    )
    if not allow_model:
        return fallback
    lang = narrative.normalize_lang(language)
    who = narrative.normalize_persona(persona)
    system = (
        "You write short football match intelligence for a "
        f"{who}. Answer in {lang}. Use only the facts given. "
        "Do not mention betting, odds, wagers, or bookmakers."
    )
    return complete(system, "Write a short recap from these facts:\n" + fallback, fallback)
