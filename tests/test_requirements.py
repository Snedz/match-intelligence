"""The install contract: what a judge types, and what it has to give them.

A judge clones this repository and runs two commands:

    pip install -r requirements.txt
    python -m pytest -q

If the first command does not install what the code imports, the second one
fails to collect, and the entry reads as broken before a judge has seen a
single frame of the demo. That is a Stage One viability risk, so the contract
is pinned here rather than left to chance.

These tests are about the *declared* dependency set, not about whether the
packages happen to be installed in this environment.
"""
import ast
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
EXTRA_REQUIREMENTS = ROOT / "requirements-agent-framework.txt"

#: Third-party modules the code imports, mapped to the requirement line that
#: is supposed to provide them.
THIRD_PARTY = {
    "fastapi": "fastapi",
    "uvicorn": "uvicorn",
    "pytest": "pytest",
}

#: Optional packages that are guarded imports and live in the extra file.
#: The entry runs without them; the extra file adds the hero technology.
OPTIONAL_THIRD_PARTY = {
    "agent_framework": "agent-framework",
    "azure": "azure-identity",
}


def _requirement_names(path: Path) -> set:
    """The distribution names declared in a requirements file.

    Comments, blank lines and inline options are ignored: ``httpx>=0.27`` is
    the requirement ``httpx``. A ``-r other.txt`` line is followed, so the
    names the extra file inherits are included.
    """
    names = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith(("-r ", "--requirement ")):
            reference = line.split(None, 1)[1].strip()
            names |= _requirement_names((path.parent / reference).resolve())
            continue
        if line.startswith("-"):
            continue
        name = line.split(";", 1)[0].strip()
        for separator in ("==", ">=", "<=", "~=", ">", "<", "["):
            name = name.split(separator, 1)[0]
        names.add(name.strip().lower())
    return names


def _stdlib_names() -> set:
    """The standard library module names for this interpreter.

    ``sys.stdlib_module_names`` only exists from Python 3.10 and this project
    supports 3.9, so the list is read off the standard library directory and
    the interpreter's own built-in modules.

    Extension modules count as standard library too: ``math`` is a C
    extension, so it is in neither ``sys.builtin_module_names`` nor the
    ``.py`` files, and missing it would make this test accuse the project
    of importing an undeclared third-party package.
    """
    names = set(sys.builtin_module_names)
    stdlib = Path(sysconfig.get_paths()["stdlib"])
    extension_suffixes = (".so", ".pyd", ".dll", ".dylib")
    try:
        entries = list(stdlib.iterdir())
    except OSError:  # pragma: no cover - only on an unusual install
        return names
    for entry in entries:
        if entry.suffix == ".py":
            names.add(entry.stem)
        elif entry.is_dir() and (entry / "__init__.py").exists():
            names.add(entry.name)
    for directory in (stdlib, stdlib / "lib-dynload"):
        if not directory.is_dir():
            continue
        for entry in directory.iterdir():
            if entry.suffix in extension_suffixes:
                names.add(entry.name.split(".")[0])
    return names


def _imported_modules() -> set:
    """Every top-level module imported by the package and its tests."""
    found = set()
    for path in sorted(ROOT.glob("itg/**/*.py")) + sorted(ROOT.glob("tests/*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    found.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.level:  # a relative import, inside this project
                    continue
                if node.module:
                    found.add(node.module.split(".")[0])
    return found


def test_both_httpx_flavours_are_declared():
    """Both HTTP clients are declared, because starlette changed its mind.

    starlette's TestClient — what ``tests/test_web.py`` uses — imports an
    HTTP client whose name depends on the starlette version:

    * starlette < 1.0 imports ``httpx`` and fails without it;
    * starlette >= 1.0 prefers ``httpx2`` and falls back to ``httpx`` with a
      deprecation warning.

    Which starlette a judge gets depends on their Python version, so
    declaring only one of them breaks the suite for half of them. Declaring
    only ``httpx2`` is what this repository used to do, and it failed to
    collect with "ModuleNotFoundError: No module named 'httpx'" on
    starlette 0.49 — the suite could not even start, on the exact path a
    judge is told to take.
    """
    declared = _requirement_names(REQUIREMENTS)
    assert "httpx" in declared, "httpx must be declared: starlette < 1.0 imports it"
    assert "httpx2" in declared, "httpx2 must be declared: starlette >= 1.0 prefers it"


def test_every_third_party_import_is_declared():
    """Nothing the code imports may be missing from requirements.txt."""
    declared = _requirement_names(REQUIREMENTS)
    stdlib = _stdlib_names()
    local = {"itg"}
    optional = set(OPTIONAL_THIRD_PARTY)

    undeclared = []
    for module in sorted(_imported_modules() - stdlib - local - optional):
        requirement = THIRD_PARTY.get(module)
        if requirement is None:
            undeclared.append("%s (no requirement is mapped to it)" % module)
        elif requirement.lower() not in declared:
            undeclared.append("%s (needs '%s')" % (module, requirement))
    assert not undeclared, (
        "these imports have no matching requirement in requirements.txt: "
        + ", ".join(undeclared)
    )


def test_the_optional_extra_declares_the_agent_framework():
    """The hero technology is installed by the extra file, and it says so."""
    extra = _requirement_names(EXTRA_REQUIREMENTS)
    assert "agent-framework" in extra
    # The extra file starts with "-r requirements.txt", so the base
    # requirements are part of it.
    assert "fastapi" in extra, "the extra file must pull in the base requirements"


def test_the_default_install_has_no_local_paths():
    """A requirement that points at this machine does not install for a judge."""
    text = REQUIREMENTS.read_text(encoding="utf-8")
    for line in text.splitlines():
        stripped = line.split("#", 1)[0].strip()
        if not stripped:
            continue
        assert not stripped.startswith(("-e", "--editable")), stripped
        assert "://" not in stripped, stripped
        assert not Path(stripped).is_absolute(), stripped


def test_the_app_imports_on_the_interpreter_running_the_tests():
    """The route annotations must not use syntax that needs Python 3.10+.

    FastAPI evaluates route annotations when the app is imported, so a
    ``str | None`` parameter broke the whole app on Python 3.9 with a
    pydantic TypeError — before a judge saw anything. This asserts the app
    imports on the interpreter that is running the tests, whatever that is.
    """
    from itg.web import app  # noqa: F401  - the import is the assertion

    assert sys.version_info >= (3, 9), "this project supports Python 3.9 and newer"
