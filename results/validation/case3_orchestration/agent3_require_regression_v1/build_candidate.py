"""Build the separately versioned minimal correction candidate (OFFLINE, read-only on production).

No production byte is touched: the deployed file is read, the minimal correction
is applied in memory (line endings preserved byte-for-byte), and the result is
written under this candidate directory.
"""
import difflib
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[4]
DEPLOYED = ROOT / "scripts" / "hpc" / "preflight_package49_authorization.py"
CAND_DIR = pathlib.Path(__file__).resolve().parent / "candidate"
CANDIDATE = CAND_DIR / "preflight_package49_authorization.py"
DIFF_PATH = pathlib.Path(__file__).resolve().parent / "DEPLOYED_VS_CANDIDATE.diff"

EXPECTED_DEPLOYED_SHA256 = "53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F"

# Hunk 1: document the single RuntimeError contract on the surviving definition.
OLD_REQUIRE = [
    "def require(condition, message):",
    "    if not condition:",
    "        raise RuntimeError(message)",
]
NEW_REQUIRE = [
    "def require(condition, message):",
    "    # Sole require() definition of this module: every preflight contract",
    "    # failure raises RuntimeError (ValueError stays reserved for malformed",
    "    # execution metadata / JSON decoding). ORCH49's standalone SOLVE v3",
    "    # controller accidentally re-defined require() to raise ValueError and",
    "    # shadowed this definition (ORCH50 review HND-C22R-ORCH50-20261215-001,",
    "    # E_CONTROLLER_REGRESSION).",
    "    if not condition:",
    "        raise RuntimeError(message)",
]

# Hunk 2: delete the shadowing duplicate `require` that raised ValueError.
OLD_DUP = [
    "",
    "",
    "def require(ok, reason):",
    "    if not ok:",
    "        raise ValueError(reason)",
    "",
    "",
    "def digest(data):",
]
NEW_DUP = [
    "",
    "",
    "def digest(data):",
]

# Hunk 3: keep the case3_standalone_solve_pin docstring truthful about the
# restored exception type (documentation only, zero logic change).
OLD_DOC = [
    "    for any manifest that does not opt in (existing routes unchanged). Raises",
    "    ValueError whenever opt-in fields are present but wrong or incomplete, so a",
    "    partially/incorrectly marked manifest can never fall back to the generic",
    "    depends_on=[] route.",
]
NEW_DOC = [
    "    for any manifest that does not opt in (existing routes unchanged). Raises",
    "    RuntimeError whenever opt-in fields are present but wrong or incomplete, so a",
    "    partially/incorrectly marked manifest can never fall back to the generic",
    "    depends_on=[] route.",
]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def main():
    deployed_bytes = DEPLOYED.read_bytes()
    deployed_sha = sha256_bytes(deployed_bytes)
    assert deployed_sha == EXPECTED_DEPLOYED_SHA256, deployed_sha
    eol = "\r\n" if b"\r\n" in deployed_bytes else "\n"
    text = deployed_bytes.decode("utf-8")
    assert text.endswith(eol)
    for old_lines, new_lines, label in ((OLD_REQUIRE, NEW_REQUIRE, "require-doc"),
                                        (OLD_DUP, NEW_DUP, "drop-duplicate-require"),
                                        (OLD_DOC, NEW_DOC, "pin-docstring")):
        old = eol.join(old_lines) + eol
        new = eol.join(new_lines) + eol
        assert text.count(old) == 1, ("anchor not unique", label, text.count(old))
        text = text.replace(old, new, 1)

    CAND_DIR.mkdir(parents=True, exist_ok=True)
    CANDIDATE.write_bytes(text.encode("utf-8"))

    cand_bytes = CANDIDATE.read_bytes()
    diff = "".join(difflib.unified_diff(
        deployed_bytes.decode("utf-8").splitlines(keepends=True),
        text.splitlines(keepends=True),
        fromfile="a/scripts/hpc/preflight_package49_authorization.py",
        tofile="b/.../agent3_require_regression_v1/candidate/preflight_package49_authorization.py (NOT DEPLOYED)",
        n=3,
    ))
    header = (
        "# DEPLOYED (ORCH49, commit 8a06d3edb9db9b7a973e87ca8d5bc3839bc0c09d): "
        "scripts/hpc/preflight_package49_authorization.py sha256=%s\n"
        "# CANDIDATE (NOT DEPLOYED, pending new independent approval): sha256=%s\n"
        "# Line endings preserved (CRLF); file is byte-faithful apart from the hunks below.\n"
        % (deployed_sha, sha256_bytes(cand_bytes))
    )
    diff_doc = header + diff
    DIFF_PATH.write_bytes(diff_doc.encode("utf-8"))

    meta = {
        "deployed_path": "scripts/hpc/preflight_package49_authorization.py",
        "deployed_sha256": deployed_sha,
        "candidate_path": "results/validation/case3_orchestration/agent3_require_regression_v1/candidate/preflight_package49_authorization.py",
        "candidate_sha256": sha256_bytes(cand_bytes),
        "diff_path": "results/validation/case3_orchestration/agent3_require_regression_v1/DEPLOYED_VS_CANDIDATE.diff",
        "diff_sha256": sha256_bytes(diff_doc.encode("utf-8")),
        "deployed_bytes": len(deployed_bytes),
        "candidate_bytes": len(cand_bytes),
        "line_ending": "CRLF" if eol == "\r\n" else "LF",
    }
    (pathlib.Path(__file__).resolve().parent / "CANDIDATE_HASHES.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
