"""Static export of the live demo, so a judge can open it with no server.

The live app is FastAPI: ``python -m itg.web`` serves ``index.html`` and the
page asks the server for one match per request. A hackathon judge needs a link
they can open without Python, without a key, and without a cloud account, so
this module renders the same page as a static site with the match data
precomputed.

What the export does
--------------------
1. Calls ``itg.web.service.view()`` once per variant with the offline template
   path forced, so no API key and no network are involved.
2. Copies ``itg/web/static/app.js`` and patches it: the single
   ``fetch("/api/match?...")`` call site becomes a loader that resolves the
   payload from an embedded map, and the absolute ``/static/`` asset paths in
   the HTML and CSS become relative so the site works at any directory depth.
3. Stores the heavy, variant-independent part of the payload once (the 1,970
   seeded events, the roster, the win-chance series) and shares it between the
   five variants, which only differ in story, overlays, QA verdict and trace.

The five variants use the query-parameter names the live page already uses
(``seed``, ``persona``, ``language``, ``favorite``, ``inject``):

===========  =======  ========  =========  ========
variant      seed     persona   language   inject
===========  =======  ========  =========  ========
``default``  7        fan       en         no
``analyst``  7        analyst   en         no
``es``       7        fan       es         no
``fr``       7        fan       fr         no
``inject``   7        fan       en         yes
===========  =======  ========  =========  ========

Behaviour notes
---------------
* The controls keep working. Play/pause/scrub, the next/previous moment
  buttons, the persona and language toggles and the inject checkbox all drive
  the same code as the live page; only the source of the match data changed.
* The favourite player is applied on the client: the exported page highlights
  that player's actions on the pitch, but the recap text is the precomputed one,
  because a static build cannot re-run the story template per player.
* Only seed 7 exists in a static build. Another seed, or a combination that was
  not precomputed (an analyst recap in Spanish, say), falls back to the closest
  variant and says so in the status line instead of failing.

Determinism
-----------
The same inputs produce byte-identical output, so a judge or a CI job can diff
the artifact. One field in the payload cannot be reproduced: the agent trace
records wall-clock milliseconds, and two runs of the same pipeline differ by a
few tenths of a millisecond. The export therefore freezes the reference
profile in ``REFERENCE_TRACE_MS`` -- real measurements of the offline template
path, not invented numbers -- instead of writing the measured value. Everything
else in the payload is a pure function of the seed.

Usage
-----
    python -m itg.export                      # writes itg/web/exported/
    python -m itg.export --out DIR            # writes DIR
    python -m itg.export --check              # fails if DIR is stale
    python -m http.server --directory DIR     # serve it, any static host will do
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from contextlib import contextmanager
from pathlib import Path

from itg.web.service import view

ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "web" / "static"
DEFAULT_OUT = ROOT / "web" / "exported"

#: The precomputed variants, in the order they are written.
VARIANTS: dict[str, dict] = {
    "default": {"seed": 7, "persona": "fan", "language": "en", "inject": False},
    "analyst": {"seed": 7, "persona": "analyst", "language": "en", "inject": False},
    "es": {"seed": 7, "persona": "fan", "language": "es", "inject": False},
    "fr": {"seed": 7, "persona": "fan", "language": "fr", "inject": False},
    "inject": {"seed": 7, "persona": "fan", "language": "en", "inject": True},
}

#: Payload keys that are identical for every variant: they depend on the seed
#: alone. Everything else differs between variants and is stored per variant.
SHARED_KEYS = ("meta", "roster", "events", "winprob", "duration_s", "speed")
VARIANT_KEYS = (
    "overlays", "win_prob", "story", "qa", "persona", "language",
    "favorite", "trace", "recovered", "injected_claim",
)

#: Frozen wall-clock profile for the agent trace, in milliseconds. Measured
#: from a real offline template run of the pipeline on 2026-10-26. Frozen
#: because wall-clock cannot be reproduced, and a static artifact that a CI
#: job diffs has to be byte-identical.
REFERENCE_TRACE_MS: dict[tuple[str, str], float] = {
    ("Data", "ok"): 22.759,
    ("Analysis", "ok"): 4.904,
    ("WinProb", "ok"): 3.802,
    ("Story", "ok"): 0.038,
    ("Story", "injected"): 0.234,
    ("Story", "template_fallback"): 0.035,
    ("QA", "ok"): 9.812,
    ("QA", "rejected"): 11.760,
}
#: Used when the pipeline grows a step the frozen profile does not know.
UNKNOWN_STEP_MS = 0.0

#: The environment variables that switch the pipeline to a model backend.
MODEL_ENV_VARS = (
    "FOUNDRY_PROJECT_ENDPOINT", "FOUNDRY_MODEL",
    "LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY",
)

_MISSING = object()


@contextmanager
def offline_templates():
    """Force the offline template path: no key, no network, no model.

    ``itg.llm.backend()`` picks a model backend from the environment, so the
    export would otherwise produce different text on a machine that has a
    Foundry endpoint configured. The model settings are removed for the
    duration of the build and the story agent is pinned to its template
    fallback, which is the same text the tests and the no-key demo use.
    """
    from itg import llm
    from itg.agents import story_agent

    saved = {name: os.environ.pop(name, _MISSING) for name in MODEL_ENV_VARS}
    original = story_agent.complete
    story_agent.complete = lambda system, prompt, fallback: fallback
    try:
        if llm.backend() != "offline":
            raise RuntimeError("the export must run on the offline template path")
        yield
    finally:
        story_agent.complete = original
        for name, value in saved.items():
            if value is not _MISSING:
                os.environ[name] = value


def freeze_trace_timings(trace: list[dict]) -> None:
    """Replace measured step durations with the frozen reference profile."""
    for step in trace:
        key = (step["agent"], step["status"])
        if key not in REFERENCE_TRACE_MS:
            print(
                "warning: no reference timing for %s/%s; using %.2f ms"
                % (key[0], key[1], UNKNOWN_STEP_MS),
                file=sys.stderr,
            )
        step["ms"] = REFERENCE_TRACE_MS.get(key, UNKNOWN_STEP_MS)


def build_payloads() -> dict[str, dict]:
    """Compute the payload of every variant on the offline template path."""
    payloads: dict[str, dict] = {}
    with offline_templates():
        for name, spec in VARIANTS.items():
            payloads[name] = view(
                seed=spec["seed"],
                persona=spec["persona"],
                language=spec["language"],
                inject=spec["inject"],
            )
    for payload in payloads.values():
        freeze_trace_timings(payload["trace"])
    return payloads


def build_site_data(payloads: dict[str, dict]) -> dict:
    """Split the payloads into one shared match and five variant overlays."""
    shared: dict | None = None
    variants: dict[str, dict] = {}
    for name, payload in payloads.items():
        chunk = {key: payload[key] for key in SHARED_KEYS}
        if shared is None:
            shared = chunk
        elif chunk != shared:
            raise RuntimeError("variant %s does not share the seed-7 match data" % name)
        variants[name] = {key: payload[key] for key in VARIANT_KEYS}
    assert shared is not None
    return {"shared": shared, "variants": variants}


def _json_for_js(payload: dict) -> str:
    """JSON that is safe to paste into a JavaScript string literal."""
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return text.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def rewrite_static_paths(text: str) -> str:
    """Turn absolute ``/static/`` asset paths into relative ones."""
    return text.replace('"/static/', '"').replace("'/static/", "'")


# The single fetch call site of the live page. The patch replaces it with a
# loader that resolves the precomputed payload from the embedded map.
FETCH_CALL = '''  let response;
  try {
    response = await fetch("/api/match?" + params.toString());
  } catch (err) {
    setStatus("The replay service did not respond.", true);
    return;
  }
  if (mine !== ticket) return;
  if (!response.ok) {
    setStatus("Could not load this seed.", true);
    return;
  }
  const data = await response.json();
'''

STATIC_LOAD = '''  // Static build: the payload comes from the embedded map, not from a server.
  const resolved = loadStaticMatch(seed, state.persona, state.language, els.inject.checked, favorite);
  if (mine !== ticket) return;
  if (!resolved) {
    setStatus("This static build has no precomputed match for those controls.", true);
    return;
  }
  const data = resolved.data;
'''

# The request parameters are not needed without a server.
PARAMS_BLOCK = '''  const params = new URLSearchParams({
    seed: String(seed),
    persona: state.persona,
    language: state.language,
    inject: els.inject.checked ? "1" : "0",
  });
  if (favorite) params.set("favorite", favorite);
'''

PARAMS_STATIC = '''  // Static build: no request is built. loadStaticMatch() resolves the
  // precomputed payload for seed/persona/language/inject locally.
'''

STATUS_LINE = '''  setStatus(data.meta.competition + " · seed " + data.meta.seed + " · " + data.events.length + " events");
'''

STATUS_STATIC = '''  setStatus(data.meta.competition + " · seed " + data.meta.seed + " · " + data.events.length + " events"
    + (staticNote ? " · " + staticNote : ""));
'''

STATIC_PROLOGUE = '''
/* ---------------------------------------------------------------------------
 * Static build, added by itg/export.py.
 *
 * The live build asks the server for one match per request. This build has no
 * server: the five precomputed payloads are embedded here and are resolved
 * from the query parameters the live page already uses (seed, persona,
 * language, favorite, inject).
 * ------------------------------------------------------------------------- */
const ITG_STATIC = __SITE_DATA__;
const ITG_STATIC_VARIANTS = __VARIANTS__;
let staticNote = "";

function staticVariantKey(persona, language, inject) {
  const keys = Object.keys(ITG_STATIC_VARIANTS);
  if (inject) {
    const injected = keys.find((key) => ITG_STATIC_VARIANTS[key].inject);
    if (injected) return injected;
  }
  const exact = keys.find((key) => {
    const row = ITG_STATIC_VARIANTS[key];
    return !row.inject && row.persona === persona && row.language === language;
  });
  if (exact) return exact;
  const sameLanguage = keys.find((key) => {
    const row = ITG_STATIC_VARIANTS[key];
    return !row.inject && row.language === language;
  });
  return sameLanguage || "default";
}

function loadStaticMatch(seed, persona, language, inject, favorite) {
  const key = staticVariantKey(persona, language, inject);
  const row = ITG_STATIC_VARIANTS[key];
  if (!row) return null;
  const data = Object.assign({}, ITG_STATIC.shared, ITG_STATIC.variants[key]);
  const notes = [];
  if (Number(seed) !== row.seed) {
    notes.push("seed " + seed + " is not in this static build, showing seed " + row.seed);
  }
  if (row.persona !== persona || row.language !== language) {
    notes.push(row.persona + "/" + row.language.toUpperCase() + " is precomputed, showing that view");
  }
  const known = Boolean(favorite) && data.roster.some((player) => player.name === favorite);
  data.favorite = known ? favorite : null;
  if (favorite && !known) notes.push(favorite + " is not on the team sheet");
  staticNote = notes.join(" · ");
  return { data: data, note: staticNote };
}
'''


def _replace_once(text: str, old: str, new: str, what: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError("expected one %s in app.js, found %d" % (what, count))
    return text.replace(old, new)


def patch_app_js(source: str, site_data: dict) -> str:
    """Patch the live app.js into a server-free build.

    The transformation is explicit and testable: the one fetch call site
    becomes a local loader, the request parameters are dropped, the status line
    gains the note from the loader, and the embedded payload map is added.
    """
    text = source
    text = _replace_once(text, FETCH_CALL, STATIC_LOAD, "fetch call site")
    text = _replace_once(text, PARAMS_BLOCK, PARAMS_STATIC, "request parameter block")
    text = _replace_once(text, STATUS_LINE, STATUS_STATIC, "status line")
    prologue = STATIC_PROLOGUE.replace("__SITE_DATA__", _json_for_js(site_data))
    prologue = prologue.replace("__VARIANTS__", _json_for_js(VARIANTS))
    marker = '"use strict";\n'
    if text.count(marker) != 1:
        raise RuntimeError("expected one 'use strict' header in app.js")
    text = text.replace(marker, marker + prologue, 1)
    return rewrite_static_paths(text)


EXPORT_FOOTER = """
    <p>The reason is computed, not written: every number on screen is re-derived
    from match state before it is shown, and the win chance is calibrated on
    held-out matches.</p>
    <p><a href="inside-the-game-demo.mp4">Demo video (1:18)</a> &middot;
    <a href="inside-the-game-deck.pdf">Slide deck (PDF)</a> &middot;
    <a href="https://github.com/Snedz/match-intelligence">Repository</a> &middot;
    the same match state over MCP: <code>python -m itg.mcp --demo</code></p>"""


def patch_index_html(source: str) -> str:
    """Make the asset paths relative, and point the judge at the rest of the entry.

    The live page keeps a plain footer, because the live app serves the app and
    not the deck or the video. The export is the artifact a judge opens from a
    URL, and it is the one place they can reach the video, the deck, the
    repository and the MCP server, so the export is where the links go.
    """
    text = rewrite_static_paths(source)
    if "Fictional clubs only" not in text:
        return text
    return re.sub(
        r"(<p>Synthetic match\. Fictional clubs only\.[^<]*</p>)",
        lambda match: match.group(1) + EXPORT_FOOTER,
        text,
        count=1,
    )


def build_files() -> dict[str, bytes]:
    """Build every file of the static site and return it as bytes."""
    site_data = build_site_data(build_payloads())
    app_js = patch_app_js((STATIC_DIR / "app.js").read_text(encoding="utf-8"), site_data)
    index_html = patch_index_html((STATIC_DIR / "index.html").read_text(encoding="utf-8"))
    app_css = rewrite_static_paths((STATIC_DIR / "app.css").read_text(encoding="utf-8"))
    data_json = json.dumps(site_data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    return {
        "index.html": index_html.encode("utf-8"),
        "app.css": app_css.encode("utf-8"),
        "app.js": app_js.encode("utf-8"),
        "data.json": data_json.encode("utf-8"),
    }


def export(out_dir: Path) -> dict[str, bytes]:
    """Write the static site to ``out_dir`` and return the files written."""
    files = build_files()
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, blob in files.items():
        (out_dir / name).write_bytes(blob)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export the demo as a static site that needs no server",
    )
    parser.add_argument(
        "--out", default=str(DEFAULT_OUT),
        help="output directory (default: itg/web/exported)",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="do not write; fail if the output directory differs from a fresh build",
    )
    args = parser.parse_args(argv)
    out = Path(args.out).expanduser().resolve()
    if args.check:
        files = build_files()
        stale = [
            name for name, blob in files.items()
            if not (out / name).exists() or (out / name).read_bytes() != blob
        ]
        if stale:
            print("static export is stale: " + ", ".join(sorted(stale)), file=sys.stderr)
            return 1
        print("static export is up to date: %s" % out)
        return 0
    files = export(out)
    print("static export written to %s" % out)
    for name in sorted(files):
        print("  %-12s %9d bytes" % (name, len(files[name])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
