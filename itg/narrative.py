"""Offline recap templates (EN/ES/FR). Match intelligence only: no wagering language.

The Story agent speaks these strings when no model is configured, and uses them
as the grounded fallback when a model call fails. Numbers come from match state.
"""
from __future__ import annotations

_LANG = {
    "en": "en",
    "english": "en",
    "es": "es",
    "spanish": "es",
    "español": "es",
    "espanol": "es",
    "fr": "fr",
    "french": "fr",
    "français": "fr",
    "francais": "fr",
}

_OUTCOME = {
    "en": {"saved": "saved", "off_target": "off target", "blocked": "blocked", "goal": "a goal"},
    "es": {"saved": "parada", "off_target": "fuera", "blocked": "bloqueado", "goal": "gol"},
    "fr": {"saved": "arrêtée", "off_target": "à côté", "blocked": "contrée", "goal": "un but"},
}

TEMPLATES = {
    "en": {
        "score": "{home} {hs}-{as_} {away}.",
        "analyst_stats": (
            "xG {xh}-{xa}; pass accuracy {ph:.0%}/{pa:.0%}; "
            "mean pass difficulty {dh:.2f}/{da:.2f}; xT {xth:+.2f}/{xta:+.2f}."
        ),
        "final_wp": "Full-time win chance for {home}: {p:.0%} (draw {d:.0%}, {away} {pa:.0%}).",
        "goal": "Goal by {player}, making it {scoreline}.",
        "big_chance": "A {pct}% chance (xG {xg}) was {outcome}.",
        "pressure": "{team} applied {count} pressures from {minute_from}' to {minute_to}': control gave way to chaos.",
        "momentum": "{team} momentum minutes {minute_from}-{minute_to}: xT {xt:+.2f}, {press_phrase}, {hx_phrase}.",
        "pass_difficulty": "{player} completed a pass of difficulty {difficulty:.2f} over {distance_m:.1f} m to {receiver}.",
        "swing": "{t0}'→{t1}': {home} win chance {p0:.0%}→{p1:.0%}, tilted to {who} by {bits}.",
        "bit_goal": "a goal by {player}",
        "bit_hx_press": "{n} {hx} under sustained press ({p} {pr})",
        "bit_hx": "{n} {hx}",
        "bit_press": "{p} {pr}",
        "bit_xg": "xG added {v}",
        "bit_clock": "the score staying {h}-{a}",
        "fav": "{name} covered {km:.1f} km, top speed {spd:.0f} km/h, {carries} carries.",
        "fav_missing": "{name} is not on the team sheet for this match.",
    },
    "es": {
        "score": "{home} {hs}-{as_} {away}.",
        "analyst_stats": (
            "xG {xh}-{xa}; precisión de pase {ph:.0%}/{pa:.0%}; "
            "dificultad media de pase {dh:.2f}/{da:.2f}; xT {xth:+.2f}/{xta:+.2f}."
        ),
        "final_wp": "Probabilidad de victoria final de {home}: {p:.0%} (empate {d:.0%}, {away} {pa:.0%}).",
        "goal": "Gol de {player}; marcador {scoreline}.",
        "big_chance": "Una ocasión del {pct}% (xG {xg}) acabó {outcome}.",
        "pressure": "{team} aplicó {count} presiones de {minute_from}' a {minute_to}': el control dio paso al caos.",
        "momentum": "Impulso de {team} minutos {minute_from}-{minute_to}: xT {xt:+.2f}, {press_phrase}, {hx_phrase}.",
        "pass_difficulty": "{player} completó un pase de dificultad {difficulty:.2f} sobre {distance_m:.1f} m hacia {receiver}.",
        "swing": "{t0}'→{t1}': probabilidad de victoria de {home} {p0:.0%}→{p1:.0%}, a favor de {who} por {bits}.",
        "bit_goal": "un gol de {player}",
        "bit_hx_press": "{n} {hx} bajo presión sostenida ({p} {pr})",
        "bit_hx": "{n} {hx}",
        "bit_press": "{p} {pr}",
        "bit_xg": "xG sumado {v}",
        "bit_clock": "el marcador se mantuvo {h}-{a}",
        "fav": "{name} recorrió {km:.1f} km, velocidad máxima {spd:.0f} km/h, {carries} conducciones.",
        "fav_missing": "{name} no está en la convocatoria de este partido.",
    },
    "fr": {
        "score": "{home} {hs}-{as_} {away}.",
        "analyst_stats": (
            "xG {xh}-{xa} ; précision de passe {ph:.0%}/{pa:.0%} ; "
            "difficulté moyenne de passe {dh:.2f}/{da:.2f} ; xT {xth:+.2f}/{xta:+.2f}."
        ),
        "final_wp": "Probabilité de victoire finale de {home} : {p:.0%} (nul {d:.0%}, {away} {pa:.0%}).",
        "goal": "But de {player}, score {scoreline}.",
        "big_chance": "Une occasion à {pct}% (xG {xg}) s'est terminée {outcome}.",
        "pressure": "{team} a exercé {count} pressions de {minute_from}' à {minute_to}' : le contrôle a cédé le pas au chaos.",
        "momentum": "Dynamique de {team} minutes {minute_from}-{minute_to} : xT {xt:+.2f}, {press_phrase}, {hx_phrase}.",
        "pass_difficulty": "{player} a réussi une passe de difficulté {difficulty:.2f} sur {distance_m:.1f} m vers {receiver}.",
        "swing": "{t0}'→{t1}' : probabilité de victoire de {home} {p0:.0%}→{p1:.0%}, en faveur de {who} grâce à {bits}.",
        "bit_goal": "un but de {player}",
        "bit_hx_press": "{n} {hx} sous un pressing continu ({p} {pr})",
        "bit_hx": "{n} {hx}",
        "bit_press": "{p} {pr}",
        "bit_xg": "xG ajouté {v}",
        "bit_clock": "le score resté à {h}-{a}",
        "fav": "{name} a parcouru {km:.1f} km, vitesse maximale {spd:.0f} km/h, {carries} courses balle au pied.",
        "fav_missing": "{name} ne figure pas sur la feuille de match.",
    },
}


def normalize_lang(language: str | None) -> str:
    return _LANG.get((language or "en").strip().lower(), "en")


def normalize_persona(persona: str | None) -> str:
    p = (persona or "fan").strip().lower()
    if p in {"analyst", "analysis"}:
        return "analyst"
    return "fan"


_PRESS_NOUN = {
    "en": ("pressure", "pressures"),
    "es": ("presión", "presiones"),
    "fr": ("pression", "pressions"),
}
_HX_NOUN = {
    "en": ("high-xG chance", "high-xG chances"),
    "es": ("ocasión de alto xG", "ocasiones de alto xG"),
    "fr": ("occasion à haut xG", "occasions à haut xG"),
}


def _noun(n: int, pair: tuple[str, str]) -> str:
    return pair[0] if int(n) == 1 else pair[1]


def _count_line(n: int, pair: tuple[str, str]) -> str:
    return f"{int(n)} {_noun(n, pair)}"


def render_moment(moment: dict, language: str) -> str:
    lang = normalize_lang(language)
    kind = moment["kind"]
    facts = dict(moment["facts"])
    bucket = TEMPLATES[lang]
    if kind == "goal":
        return bucket["goal"].format(**facts)
    if kind == "big_chance":
        facts["outcome"] = _OUTCOME[lang][facts["outcome"]]
        facts["pct"] = int(round(float(facts["xg"]) * 100))
        return bucket["big_chance"].format(**facts)
    if kind == "pressure_surge":
        return bucket["pressure"].format(**facts)
    if kind == "momentum":
        facts["press_phrase"] = _count_line(facts["pressures"], _PRESS_NOUN[lang])
        facts["hx_phrase"] = _count_line(facts["high_xg"], _HX_NOUN[lang])
        return bucket["momentum"].format(**facts)
    if kind == "pass_difficulty":
        return bucket["pass_difficulty"].format(**facts)
    raise ValueError(f"unknown moment kind: {kind}")


def _claim(swing: dict, kind: str) -> dict | None:
    for item in swing.get("claims") or []:
        if item.get("kind") == kind:
            return item
    return None


def _swing_bits(swing: dict, lang: str) -> str:
    bucket = TEMPLATES[lang]
    bits = []
    goal = _claim(swing, "goal")
    if goal:
        bits.append(bucket["bit_goal"].format(player=goal["player"]))
    high = _claim(swing, "high_xg")
    press = _claim(swing, "pressure")
    if high and press:
        bits.append(bucket["bit_hx_press"].format(
            n=high["count"], p=press["count"],
            hx=_noun(high["count"], _HX_NOUN[lang]), pr=_noun(press["count"], _PRESS_NOUN[lang]),
        ))
    elif high:
        bits.append(bucket["bit_hx"].format(n=high["count"], hx=_noun(high["count"], _HX_NOUN[lang])))
    elif press:
        bits.append(bucket["bit_press"].format(p=press["count"], pr=_noun(press["count"], _PRESS_NOUN[lang])))
    added = _claim(swing, "xg_added")
    if added:
        bits.append(bucket["bit_xg"].format(v=f"{float(added['value']):.2f}"))
    clock = _claim(swing, "clock")
    if clock:
        bits.append(bucket["bit_clock"].format(h=clock["score"][0], a=clock["score"][1]))
    return "; ".join(bits)


def render_swing(swing: dict, language: str) -> str:
    lang = normalize_lang(language)
    return TEMPLATES[lang]["swing"].format(
        t0=int(swing["minute_from"]),
        t1=int(swing.get("minute_to", swing["minute"])),
        home=swing["home"],
        away=swing["away"],
        p0=swing["p_home_prev"],
        p1=swing["p_home"],
        who=swing["beneficiary"],
        bits=_swing_bits(swing, lang),
    )


def render_favorite(name: str, state: dict, language: str) -> str:
    lang = normalize_lang(language)
    player = (state.get("players") or {}).get(name)
    if not player:
        return TEMPLATES[lang]["fav_missing"].format(name=name)
    return TEMPLATES[lang]["fav"].format(
        name=name,
        km=player["distance_m"] / 1000.0,
        spd=player["max_speed_kmh"],
        carries=player["carries"],
    )


def _fmt_num(state: dict, key: str, team: str, digits: int = 2) -> str:
    value = (state.get(key) or {}).get(team, 0)
    return f"{float(value):.{digits}f}"


def render_recap(meta, state, moments, swings, persona, language, favorite_player, final) -> str:
    lang = normalize_lang(language)
    who = normalize_persona(persona)
    home, away = meta["home"], meta["away"]
    score = meta["final_score"]
    bucket = TEMPLATES[lang]
    parts = [bucket["score"].format(home=home, hs=score[home], as_=score[away], away=away)]
    if who == "analyst":
        parts.append(bucket["analyst_stats"].format(
            xh=_fmt_num(state, "xg", home),
            xa=_fmt_num(state, "xg", away),
            ph=(state.get("pass_accuracy") or {}).get(home, 0),
            pa=(state.get("pass_accuracy") or {}).get(away, 0),
            dh=(state.get("pass_difficulty") or {}).get(home, 0),
            da=(state.get("pass_difficulty") or {}).get(away, 0),
            xth=float((state.get("xt") or {}).get(home, 0)),
            xta=float((state.get("xt") or {}).get(away, 0)),
        ))
    for moment in moments[:3]:
        parts.append(f"{moment['minute']}': {render_moment(moment, lang)}")
    shown = sorted(swings or [], key=lambda row: -abs(row["p_home"] - row["p_home_prev"]))[:3]
    for swing in sorted(shown, key=lambda row: (row["minute_from"], row.get("minute", 0))):
        parts.append(render_swing(swing, lang))
    if final:
        parts.append(bucket["final_wp"].format(
            home=home, p=final["p_home"], d=final["p_draw"], away=away, pa=final["p_away"],
        ))
    if favorite_player:
        parts.append(render_favorite(favorite_player, state, lang))
    return " ".join(parts)
