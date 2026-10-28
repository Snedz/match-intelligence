"""The deployment surface: the container, the docs, and the numbers they quote.

Three things can rot quietly here.

The Dockerfile can name a path that no longer exists, and a judge who runs
`docker build` gets an error instead of a demo. The Azure document can start
claiming a deployment that never happened. And the calibration document can
quote a number that no longer matches the artifact it was measured from.

None of those are visible from the code alone, so they are asserted here.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = ROOT / "Dockerfile"
AZURE_DOC = ROOT / "docs" / "AZURE.md"
CALIBRATION_DOC = ROOT / "docs" / "CALIBRATION.md"
BACKTEST = ROOT / "predictions" / "winprob-backtest.json"


def _dockerfile_text() -> str:
    return DOCKERFILE.read_text(encoding="utf-8")


def _copy_sources() -> list:
    sources = []
    for line in _dockerfile_text().splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].upper() == "COPY":
            for token in parts[1:-1]:
                if not token.startswith("--"):
                    sources.append(token.rstrip("/"))
    return sources


def test_the_dockerfile_exists():
    assert DOCKERFILE.exists()


def test_everything_the_dockerfile_copies_actually_exists():
    """A COPY of a path that is not in the repository breaks the build."""
    missing = []
    for source in _copy_sources():
        if source.startswith("--"):
            continue
        if not (ROOT / source).exists():
            missing.append(source)
    assert not missing, "the Dockerfile copies paths that do not exist: %s" % missing


def test_the_dockerfile_copies_no_secrets():
    """`.env` holds keys. It must never end up in an image."""
    text = _dockerfile_text()
    for source in _copy_sources():
        assert not source.startswith(".env"), source
        assert source != ".", "copying the whole tree would copy .env if it existed"
    assert "secret" not in text.lower()


def test_the_container_runs_as_a_non_root_user():
    """A container that runs the app does not need root."""
    text = _dockerfile_text()
    assert "USER " in text
    user_line = [line for line in text.splitlines() if line.strip().startswith("USER ")][-1]
    assert "root" not in user_line.lower()


def test_the_container_entrypoint_is_a_module_that_exists():
    """`python -m itg.web` has to be a real module with the flags we pass."""
    text = _dockerfile_text()
    cmd_line = [line for line in text.splitlines() if line.strip().startswith("CMD")][-1]
    # The CMD is in exec form: CMD ["python", "-m", "itg.web", ...]
    argv = json.loads(cmd_line.split(None, 1)[1].strip())
    assert "-m" in argv
    module = argv[argv.index("-m") + 1]
    # `python -m itg.web` runs a package, so the target is either a module
    # file or a package directory with a __main__.py.
    as_path = ROOT / module.replace(".", "/")
    is_module = (as_path.with_suffix(".py")).exists()
    is_package = as_path.is_dir() and (as_path / "__main__.py").exists()
    assert is_module or is_package, "python -m %s has nothing to run" % module
    assert module == "itg.web"


def test_the_azure_document_does_not_claim_a_deployment():
    """Honesty is a testable property, and this is the file where it is stated."""
    text = AZURE_DOC.read_text(encoding="utf-8")
    assert "not deployed on Azure" in text
    # No live azure URL may be presented as ours.
    assert "azurecontainerapps.io" not in text
    assert "https://" not in text.replace("https://aka.ms", "") or "az containerapp" in text


def test_the_azure_document_keeps_the_foundry_path_honest():
    text = AZURE_DOC.read_text(encoding="utf-8")
    assert "never executed" in text
    assert "no subscription" in text.lower()


def test_the_calibration_document_quotes_the_committed_numbers():
    """A document that quotes a measurement that moves needs a guard.

    The numbers in docs/CALIBRATION.md have to match
    predictions/winprob-backtest.json, or the document is a rumour.
    """
    data = json.loads(BACKTEST.read_text(encoding="utf-8"))
    test = data["test"]
    baseline = data["baseline_no_strength_no_xg"]
    text = CALIBRATION_DOC.read_text(encoding="utf-8")

    assert str(test["brier"]) in text, "the Brier score in the doc does not match the artifact"
    assert str(test["logloss"]) in text, "the log-loss in the doc does not match the artifact"
    assert str(baseline["brier"]) in text
    assert str(baseline["logloss"]) in text
    # The doc writes large counts with a thousands separator.
    assert ("%d" % test["n"]) in text or ("{:,}".format(test["n"])) in text
    assert str(data["fitted"]["prior_weight"]) in text
    assert str(data["fitted"]["xg_scale"]) in text


def test_the_calibration_document_marks_the_largest_reliability_gap():
    """The doc quotes the worst gap; it has to be the real worst gap."""
    data = json.loads(BACKTEST.read_text(encoding="utf-8"))
    worst = max(data["test"]["reliability"], key=lambda row: abs(row["pred"] - row["actual"]))
    gap = round(abs(worst["pred"] - worst["actual"]), 3)
    text = CALIBRATION_DOC.read_text(encoding="utf-8")
    assert "%.1f points" % (gap * 100) in text


def test_the_readme_documents_the_mcp_server():
    """The MCP server is a judge-facing feature; it has to be findable."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "itg.mcp" in readme
    assert "MCP" in readme


def test_the_documents_do_not_quote_an_exact_passing_count():
    """A count that moves every time a test is added is not a fact.

    The README, the deck and the submission packet all used to say "69
    passed". Two hours later the suite reported 71, and nothing in the
    repository had noticed. The exact count is the badge on the repository,
    which cannot rot; the documents say the suite is green and on which
    interpreters instead.
    """
    for name in ("README.md", "DECK.md", "SUBMISSION.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        # "N passed", "N tests pass", "N passing" -- the wording varies, and a
        # guard that only catches one phrasing is a guard with a hole in it.
        assert not re.search(r"\b\d+\s+(?:passed|passing|tests? pass|tests?)\b", text), (
            "%s quotes an exact passing count. That number moves every time a "
            "test is added, and the last time it did, the document was stale "
            "within the hour. Quote the badge instead." % name
        )


def test_the_documents_say_the_suite_is_green_and_where_it_runs():
    """The replacement for the number has to say something true."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "pytest -q" in readme
    for version in ("3.9", "3.12", "3.14"):
        assert version in readme, "the README should say which interpreters run"


def test_the_ci_workflow_exists_and_tests_the_install_the_judge_runs():
    """CI has to run the judge's command, not a different one."""
    workflow = ROOT / ".github" / "workflows" / "tests.yml"
    assert workflow.exists(), "there is no CI workflow to look at"
    text = workflow.read_text(encoding="utf-8")
    assert "pip install -r requirements.txt" in text
    assert "python -m pytest -q" in text


def test_the_ci_matrix_has_no_interpreter_below_the_supported_floor():
    """The README says Python 3.9 or newer; CI must not contradict it.

    The matrix is the set of interpreters the suite has been verified on by
    hand. Adding one that has never been run is how a green badge becomes a
    lie, so the floor is asserted rather than trusted.
    """
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    matrix = re.search(r"python-version:\s*\[([^\]]+)\]", workflow)
    assert matrix, "could not read the python-version matrix"
    versions = [part.strip().strip('"').strip("'") for part in matrix.group(1).split(",")]
    assert versions, "the matrix is empty"
    for version in versions:
        assert tuple(int(p) for p in version.split(".")) >= (3, 9), (
            "the CI matrix includes Python %s, but the project supports 3.9 and "
            "newer" % version
        )

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "3.9" in readme, "the README should state the supported floor"


def test_the_deck_pdf_is_not_stale():
    """A PDF is a binary; nothing in it says which markdown produced it.

    The deck PDF ships in the repository and the judge reads it. If DECK.md
    changes and the PDF is not regenerated, the deck quietly says something
    the project no longer believes -- which is exactly what happened twice
    today. The manifest records the hash of the deck the PDF was built from,
    and this compares it against the deck in the tree.
    """
    import hashlib
    import json

    manifest_path = ROOT / "inside-the-game-deck.manifest.json"
    pdf_path = ROOT / "inside-the-game-deck.pdf"
    deck_path = ROOT / "DECK.md"
    assert manifest_path.exists(), "the deck manifest is missing"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    digest = hashlib.sha256(deck_path.read_bytes()).hexdigest()
    assert manifest["deck_sha256"] == digest, (
        "the deck PDF was built from a different DECK.md -- regenerate it with "
        "python tools/md2pdf.py DECK.md inside-the-game-deck.pdf '<footer>'"
    )
    assert manifest["deck"] == deck_path.name
    assert manifest["generator"] == "tools/md2pdf.py"


def test_the_deck_pdf_has_one_page_per_slide():
    """The PDF and the manifest have to agree on how many slides there are."""
    import json

    data = (ROOT / "inside-the-game-deck.pdf").read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    manifest = json.loads((ROOT / "inside-the-game-deck.manifest.json").read_text(encoding="utf-8"))
    assert pages == manifest["slides"], (
        "the deck PDF has %d pages but the manifest says %d slides" % (pages, manifest["slides"])
    )


def test_the_deck_generator_ships_with_the_repository():
    """A PDF nobody can regenerate is a hand-written file in disguise.

    The generator has to be in the repository, not only on the machine that
    built the PDF, or a judge has no way to check the deck against the deck.
    """
    generator = ROOT / "tools" / "md2pdf.py"
    assert generator.exists(), "tools/md2pdf.py is missing"
    text = generator.read_text(encoding="utf-8")
    assert "def main" in text
    assert "write_manifest" in text


def test_the_definition_of_done_map_points_at_shots_that_exist():
    """The map sends a judge to a timestamp; the timestamp has to be a shot.

    The video gets re-rendered, and the shot list moves with it. A map that
    sends a judge to 0:41 when there is no shot at 0:41 is worse than no map.
    """
    text = (ROOT / "SUBMISSION.md").read_text(encoding="utf-8")
    shot_list = text.split("## 7. Demo video shot list")[1].split("## 8.")[0]
    shots = set(re.findall(r"\| (\d+:\d{2}) \|", shot_list))
    assert shots, "could not read the shot list"

    mapped = text.split("## 1c.")[1].split("## 2.")[0]
    cited = set(re.findall(r"\| (\d+:\d{2}) \|", mapped))
    assert cited, "the definition-of-done map cites no timestamps"

    # The video's YouTube description quotes the same timestamps, and a
    # timestamp in it that is not a shot sends a judge to nothing.
    upload = text.split("## 7b.")[1].split("## 8.")[0]
    described = set(re.findall(r"^(\d+:\d{2})  ", upload, flags=re.M))
    assert described, "the upload packet's description cites no timestamps"
    cited |= described

    unknown = sorted(cited - shots)
    assert not unknown, "the map points at timestamps that are not shots: %s" % unknown


def test_the_agent_guide_names_only_things_that_exist():
    """`.github/copilot-instructions.md` is what an agent reads first.

    It tells a reader (or an agent) how to run this repository and what the
    rules are. A path or a command in it that does not exist sends the reader
    down a hole, so the paths it names are checked against the tree.
    """
    guide = ROOT / ".github" / "copilot-instructions.md"
    assert guide.exists(), "the agent guide is missing"
    text = guide.read_text(encoding="utf-8")

    import re

    paths = set(re.findall(r"`((?:itg|tests|docs|tools)/[\w./-]+)`", text))
    assert paths, "the guide names no paths to check"
    missing = sorted(p for p in paths if not (ROOT / p).exists())
    assert not missing, "the agent guide names paths that do not exist: %s" % missing

    # The commands it tells the reader to run have to be real commands.
    for command in ("python -m itg.web", "python -m itg.mcp --demo",
                    "python -m itg.export --out _site", "python -m pytest -q"):
        assert command in text, "the guide should tell the reader to run %r" % command


def test_the_agent_guide_says_the_rules_that_actually_hold():
    """The guide states the house rules. They have to be the real ones."""
    text = (ROOT / ".github" / "copilot-instructions.md").read_text(encoding="utf-8")
    assert "requirements.txt" in text, "the guide must mention the install contract"
    assert "match state" in text, "the guide must explain the one source of truth"
    assert "synthetic" in text, "the guide must say the data is synthetic"
    assert "docs/AZURE.md" in text and "deployed on Azure" in text, (
        "the guide must tell the reader that nothing here is deployed on Azure, "
        "and where that is stated"
    )


def test_every_dependency_is_disclosed_in_the_notice_with_a_licence():
    """Rule 4.11 lets us use open-source software, provided we comply with
    its licence. A package added to requirements without a NOTICE entry is a
    licence gap, so the suite refuses to let one in silently."""
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")

    declared = set()
    for req in ("requirements.txt", "requirements-agent-framework.txt"):
        for raw in (ROOT / req).read_text(encoding="utf-8").splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith("-"):
                continue
            name = re.split(r"[<>=!~\[; ]", line)[0].strip().lower()
            if name:
                declared.add(name)
    assert declared, "no dependencies parsed -- this guard would pass vacuously"

    known = ("mit", "bsd", "apache", "isc", "mpl", "python software foundation")
    for name in sorted(declared):
        assert name in notice.lower(), (
            "%s is installed but is not named in NOTICE" % name
        )
        # The name has to be followed by whitespace, so "httpx" does not match
        # the "httpx2" row.
        row = re.search(r"^\s*" + re.escape(name) + r"\s{2,}(\S+)", notice,
                        re.M | re.I)
        assert row, "%s has no row in the NOTICE table" % name
        assert any(k in row.group(1).lower() for k in known), (
            "%s is listed in NOTICE without a recognised licence: %r"
            % (name, row.group(1))
        )
