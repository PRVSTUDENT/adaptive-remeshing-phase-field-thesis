"""Offline contract tests for the P1_F11 SOLVE binding/deploy mismatch.

Two known, currently-unfixed defects in the mode1-qualified-batch-v2 SOLVE
submission path are pinned here with static file-text assertions.  No qsub,
SSH, PowerShell subprocess, or network is used:

* ``scripts/hpc/Submit-Mode1Batch.ps1`` has a ``-DryRun`` switch, but it returns
  at line 15 *before* the Case-3 adapter gate (line 32) and the SOLVE binding
  deploy (lines 40-53), so a dry run cannot exercise defect 1; the non-dry path
  performs live ``Invoke-GuardedSsh`` / ``qsub`` calls.  Static reads are
  therefore the deterministic, offline choice the assignment permits.

Defect 1 - For a ``mode1-qualified-batch-v2`` SOLVE job the outer gate that
guards the DC/SOLVE block admits only the two Case-3 ``methodc`` adapters, or a
``DATACHECK_BOOTSTRAP`` job (``$isBootstrapDc``).  ``mode1-qualified-batch-v2``
appears only inside the bootstrap predicate, which is AND-gated on
``$j.job_kind -eq 'DATACHECK_BOOTSTRAP'``, so it is false for a SOLVE job.  The
``M1_MC_C3_SOLVE_BINDING.json`` deploy is consequently unreachable for that
adapter/job-kind combination.

Defect 2 - The SOLVE ``$bindObj`` written by that branch
(``Submit-Mode1Batch.ps1:49``) has no ``job_id`` key, whereas the consumer
``submit_P1_F11_SOLVE.pbs`` fails closed unless
``b.get("job_id") == "P1_F11_SOLVE"`` (line 52 of the 56-line runtime copy).

Orientation: these are characterization/contract tests.  They PASS while the
two documented defects are present and FAIL once the producer is corrected;
after the fix they should be updated to assert the repaired contract.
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

    # ... but the outer gate guarding the whole DC/SOLVE block admits only the
    # two Case-3 methodc adapters, or the $isBootstrapDc predicate.
    gate_re = re.compile(
        r"if\s*\(\s*\(\s*\$batch\.adapter\s+-in\s+@\((?P<adapters>[^)]*)\)\s*\)"
        r"\s*-or\s+\$isBootstrapDc\s*\)\s*\{"
    )
    gate = gate_re.search(norm)
    assert gate is not None, (
        "could not locate the outer Case-3 adapter gate "
        "(Submit-Mode1Batch.ps1 around line 32)"
    )
    outer_adapters = set(re.findall(r"'([^']+)'", gate.group("adapters")))
    assert outer_adapters == set(METHODC_ADAPTERS), sorted(outer_adapters)
    assert QUALIFIED_V2 not in outer_adapters, (
        "qualified-batch-v2 must not be a direct member of the methodc-only "
        "outer gate list for this defect to hold"
    )

    # qualified-batch-v2 is admitted ONLY through the bootstrap predicate ...
    boot_re = re.compile(
        r"\$isBootstrapDc\s*=\s*\((?P<pred>.*?)\)\s*if\s*\(", re.S
    )
    boot = boot_re.search(norm)
    assert boot is not None, (
        "could not locate the $isBootstrapDc predicate "
        "(Submit-Mode1Batch.ps1 around line 31)"
    )
    predicate = boot.group("pred")
    assert "$j.job_kind -eq 'DATACHECK_BOOTSTRAP'" in predicate
    assert QUALIFIED_V2 in predicate, (
        "qualified-batch-v2 is expected to appear in the bootstrap adapter list"
    )
    # ... and that predicate is AND-gated on a DATACHECK_BOOTSTRAP job with no
    # depends_on, so a SOLVE job can never satisfy it.

    # Textual nesting: the SOLVE branch and its deploy sit inside that block.
    i_gate = gate.start()
    i_solve_branch = norm.index("elseif($j.job_kind -eq 'SOLVE')")
    i_deploy = norm.index(SOLVE_BINDING_NAME)
    assert i_gate < i_solve_branch < i_deploy

    # Static reachability model of the two PowerShell predicates for the
    # affected job class (no PowerShell execution; mirrors -and/-or/-in/-not).
    adapter, job_kind, depends_on = QUALIFIED_V2, "SOLVE", None
    outer_direct = adapter in outer_adapters
    is_bootstrap_dc = (
        job_kind == "DATACHECK_BOOTSTRAP"
        and adapter in (set(METHODC_ADAPTERS) | {QUALIFIED_V2})
        and not depends_on
    )
    gate_open = outer_direct or is_bootstrap_dc

    # DOCUMENTED DEFECT 1 (characterization): the gate is closed for a
    # qualified-batch-v2 SOLVE job, so the binding deploy is unreachable.
    assert outer_direct is False
    assert is_bootstrap_dc is False
    assert gate_open is False, (
        "Defect 1 no longer reproduces: a mode1-qualified-batch-v2 SOLVE job "
        "now reaches the M1_MC_C3_SOLVE_BINDING.json deploy; update this test "
        "to assert the repaired contract."
    )


def test_defect2_solve_binding_lacks_job_id_but_pbs_requires_it() -> None:
    ps_text = _read_repo_file(PS1_REL)
    lines = ps_text.splitlines()

    # The SOLVE bind object is the single-line $bindObj that carries
    # solve_reservation_id (the DC bootstrap one carries reservation_id).
    solve_bind_lines = [
        ln
        for ln in lines
        if "$bindObj=@{" in ln and "solve_reservation_id" in ln
    ]
    assert len(solve_bind_lines) == 1, (
        f"expected exactly one SOLVE $bindObj line, found {len(solve_bind_lines)}"
    )
    solve_line = solve_bind_lines[0]

    # Parse the single-line PowerShell hashtable into its exact key set.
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

    # DOCUMENTED DEFECT 2 (characterization): the SOLVE binding object has no
    # job_id key.  The exact-key parse avoids the expected_dc_pbs_job_id
    # substring false positive; the regex is a second standalone-key guard.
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
