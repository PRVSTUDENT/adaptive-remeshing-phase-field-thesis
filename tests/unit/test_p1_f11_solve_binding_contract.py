"""Offline contract tests for the P1_F11 SOLVE binding/deploy mismatch.

Originally two known, currently-unfixed defects in the mode1-qualified-batch-v2
SOLVE submission path were pinned here with static file-text assertions.
After the B45K standalone SOLVE controller deployment (ORCH49,
B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3) the producer now carries
an explicit opt-in pinned standalone contract
(CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1) for the registered identities
C07 and B45K.  The generic mode1-qualified-batch-v2 SOLVE path (e.g. P1_F11)
is still unregistered, so its binding deploy remains unreachable and its
generic $bindObj still lacks job_id; test_defect1/2 assert the repaired
standalone contract and the still-pending generic P1_F11 pin.

No qsub, SSH, PowerShell subprocess, or network is used.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

PS1_REL = Path("scripts") / "hpc" / "Submit-Mode1Batch.ps1"
# 56-line runtime copy: the job_id consumer assertion is exactly on line 52.
# (An identical copy lives at
#  results/validation/case3_factorial_campaign/p1_binding_fix_proposal/.)
PBS_REL = (
    Path("models")
    / "pandey_kumar_mode1"
    / "326_case3_factorial_p1"
    / "prep_p1_f11"
    / "submit_P1_F11_SOLVE.pbs"
)

QUALIFIED_V2 = "mode1-qualified-batch-v2"
METHODC_ADAPTERS = ("mode1-case3-methodc-v1", "mode1-case3-methodc-incr-u-v1")
SOLVE_BINDING_NAME = "M1_MC_C3_SOLVE_BINDING.json"
EXPECTED_JOB_ID = "P1_F11_SOLVE"


def _read_repo_file(rel: Path) -> str:
    path = REPO_ROOT / rel
    assert path.is_file(), f"required production file is missing: {path}"
    # utf-8-sig also accepts a BOM-prefixed file.
    return path.read_text(encoding="utf-8-sig")


def _collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def test_defect1_qualified_v2_solve_deployment_is_case3_gated() -> None:
    ps_text = _read_repo_file(PS1_REL)
    norm = _collapse_ws(ps_text)

    # The producer still contains the Case-3 SOLVE binding deploy step ...
    assert SOLVE_BINDING_NAME in norm, (
        "expected the M1_MC_C3_SOLVE_BINDING.json deploy line to exist in "
        "Submit-Mode1Batch.ps1"
    )

    # ... and the outer gate guarding the whole DC/SOLVE block admits only the
    # two Case-3 methodc adapters, the $isBootstrapDc predicate, or the
    # explicit opt-in pinned standalone contract predicate ($standalonePred).
    gate_re = re.compile(
        r"if\s*\(\s*\(\s*\$batch\.adapter\s+-in\s+@\((?P<adapters>[^)]*)\)\s*\)"
        r"\s*-or\s+\$isBootstrapDc\s*-or\s+\$standalonePred\s*\)\s*\{"
    )
    gate = gate_re.search(norm)
    assert gate is not None, (
        "could not locate the outer Case-3 adapter gate with the standalone "
        "predicate (Submit-Mode1Batch.ps1 around line 95)"
    )
    outer_adapters = set(re.findall(r"'([^']+)'", gate.group("adapters")))
    assert outer_adapters == set(METHODC_ADAPTERS), sorted(outer_adapters)
    assert QUALIFIED_V2 not in outer_adapters, (
        "qualified-batch-v2 must not be a direct member of the methodc-only "
        "outer gate list"
    )

    # The standalone predicate is opt-in and fail-closed: it starts false and
    # is set true ONLY after the pinned contract validation succeeds.
    assert re.search(r"\$standalonePred\s*=\s*\$false", norm)
    assert re.search(
        r"if\s*\(\s*\$batch\.PSObject\.Properties\['standalone_solve_contract'\]", norm
    )
    m_set = re.search(
        r"if\s*\(\s*-not\s+\$ok\s*\)\s*\{\s*throw\s+'Standalone SOLVE manifest does not match the pinned external-predecessor contract'\s*\}\s*\$standalonePred\s*=\s*\$true",
        norm,
    )
    assert m_set is not None, (
        "the standalone predicate must be set true only after the exact pinned "
        "contract check passes"
    )

    # qualified-batch-v2 is admitted ONLY through the bootstrap predicate ...
    boot_re = re.compile(
        r"\$isBootstrapDc\s*=\s*\((?P<pred>.*?)\)\s*if\s*\(", re.S
    )
    boot = boot_re.search(norm)
    assert boot is not None, (
        "could not locate the $isBootstrapDc predicate "
        "(Submit-Mode1Batch.ps1 around line 94)"
    )
    predicate = boot.group("pred")
    assert "$j.job_kind -eq 'DATACHECK_BOOTSTRAP'" in predicate
    assert QUALIFIED_V2 in predicate, (
        "qualified-batch-v2 is expected to appear in the bootstrap adapter list"
    )
    # ... and that predicate is AND-gated on a DATACHECK_BOOTSTRAP job with no
    # depends_on, so a SOLVE job can never satisfy it.

    # Textual nesting: the standalone and generic SOLVE binding deploys, and
    # the generic SOLVE branch, all sit inside the gated DC/SOLVE block.
    i_gate = gate.start()
    i_solve_branch = norm.index("elseif($j.job_kind -eq 'SOLVE')")
    i_deploy_first = norm.index(SOLVE_BINDING_NAME)
    i_deploy_last = norm.rindex(SOLVE_BINDING_NAME)
    assert i_gate < i_deploy_first
    assert i_gate < i_solve_branch < i_deploy_last

    # Static reachability model of the predicates for the affected generic
    # P1_F11 SOLVE job class (no standalone_solve_contract opt-in).
    adapter, job_kind, depends_on = QUALIFIED_V2, "SOLVE", None
    outer_direct = adapter in outer_adapters
    is_bootstrap_dc = (
        job_kind == "DATACHECK_BOOTSTRAP"
        and adapter in (set(METHODC_ADAPTERS) | {QUALIFIED_V2})
        and not depends_on
    )
    standalone_pred = False  # manifest without standalone_solve_contract
    gate_open = outer_direct or is_bootstrap_dc or standalone_pred

    # DOCUMENTED REMAINING GAP: the generic qualified-batch-v2 SOLVE job
    # (P1_F11) is still unregistered, so its binding deploy remains
    # unreachable until a scoped Agent-3 pin is added.
    assert outer_direct is False
    assert is_bootstrap_dc is False
    assert gate_open is False, (
        "generic qualified-batch-v2 SOLVE must not be admitted without an "
        "explicit pinned standalone contract"
    )


def test_defect2_solve_binding_lacks_job_id_but_pbs_requires_it() -> None:
    ps_text = _read_repo_file(PS1_REL)
    lines = ps_text.splitlines()

    # Two $bindObj shapes now exist: the repaired standalone branch carries
    # standalone_contract + job_id=$Job; the generic SOLVE branch still lacks
    # job_id.
    solve_bind_lines = [
        ln
        for ln in lines
        if "$bindObj=@{" in ln and "solve_reservation_id" in ln
    ]
    assert len(solve_bind_lines) == 2, (
        f"expected two SOLVE $bindObj lines (generic + standalone), found {len(solve_bind_lines)}"
    )

    standalone_lines = [ln for ln in solve_bind_lines if "standalone_contract=" in ln]
    generic_lines = [ln for ln in solve_bind_lines if "standalone_contract=" not in ln]
    assert len(standalone_lines) == 1 and len(generic_lines) == 1

    # Repaired standalone binding carries job_id=$Job and the standalone pin.
    standalone_line = standalone_lines[0]
    assert "job_id=$Job" in standalone_line
    assert "standalone_contract=$standaloneContract" in standalone_line
    assert "external_predecessor_pbs_job_id=" in standalone_line

    # Generic SOLVE binding (still used by unregistered v2 manifests) has no
    # job_id key (documented remaining P1_F11 defect).
    solve_line = generic_lines[0]
    brace_start = solve_line.index("@{")
    brace_end = solve_line.index("}", brace_start)
    inner = solve_line[brace_start + 2 : brace_end]
    keys: list[str] = []
    for part in inner.split(";"):
        part = part.strip()
        if "=" in part:
            keys.append(part.split("=", 1)[0].strip())

    assert "solve_reservation_id" in keys
    assert "manifest_sha256" in keys
    assert "job_id" not in keys, keys
    assert re.search(r"(?<![A-Za-z0-9_])job_id\s*=", solve_line) is None

    # Contrast: the DC bootstrap binding in the same script DOES set job_id,
    # showing the producer already emits the key for the sibling branch.
    dc_bind_lines = [
        ln for ln in lines if "$bindObj=@{" in ln and "job_id=$Job" in ln
    ]
    assert dc_bind_lines, "DC bootstrap binding should set job_id=$Job"

    # Consumer side: the PBS preamble fails closed unless job_id matches.
    pbs_text = _read_repo_file(PBS_REL)
    consumer_assertion = re.compile(
        r'b\.get\(\s*["\']job_id["\']\s*\)\s*==\s*["\']'
        + re.escape(EXPECTED_JOB_ID)
        + r'["\']'
    )
    assert consumer_assertion.search(pbs_text) is not None, (
        'submit_P1_F11_SOLVE.pbs must assert '
        'b.get("job_id")=="P1_F11_SOLVE"'
    )
