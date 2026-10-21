"""QA agent: checks the story against shared state so we never broadcast a wrong fact."""
import re

def check(meta: dict, story: str) -> dict:
    s = meta["final_score"]
    h, a = meta["home"], meta["away"]
    issues = []
    m = re.search(r"(\d+)-(\d+)", story)
    if not m or (int(m[1]), int(m[2])) != (s[h], s[a]):
        issues.append("score mismatch")
    return {"ok": not issues, "issues": issues}
