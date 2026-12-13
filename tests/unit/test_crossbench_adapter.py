"""Synthetic-fixture tests for the cross-benchmark adapter (offline only).

No real-input solver execution. Verifies: deck parsing incl. wrapped
NSET cards, single-DOF BC map vs Case-3 both-DOF contrast, RP exclusion
+ top condensation, per-case PROPS matching, GP shapes, strict vs
experimental vs production threshold separation, 3-repeat determinism
pattern (identical classifications), fail-closed NaN handling.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/crossbench"))
import crossbench_adapter as cb  # noqa: E402

F1758 = ROOT / "models/pandey_kumar_mode1/227_f1739_case1_adapted_fracture/PK_F1758_CASE_1_PROD.inp"


@pytest.fixture(scope="module")
def f1758_model():
    return cb.parse_pk_deck(F1758)


def test_f1758_hash_and_sets(f1758_model):
    assert f1758_model.deck_sha256 == "C188E955328848EABFFA6FED7D42D9D1EC916548BE8A53361A090BB7A06107AF"
    assert len(f1758_model.nsets["N_BOTTOM"]) == 51
    assert len(f1758_model.nsets["N_TOP"]) == 51
    assert f1758_model.nsets["N_PIN"] == [11]
    assert f1758_model.nsets["N_RP"] == [999999]


def test_f1758_props_match_case1_not_case3(f1758_model):
    assert cb.deck_props_match_case(f1758_model, "case1_mode1")
    assert not cb.deck_props_match_case(f1758_model, "case3_reference")
    assert not cb.deck_props_match_case(f1758_model, "case4_seven_hole")


def test_f1758_connectivity_present(f1758_model):
    assert len(f1758_model.quads) > 1000
    assert len(f1758_model.tris) > 10
    # RP must not pollute quad connectivity
    for conn in list(f1758_model.quads.values())[:200]:
        assert 999999 not in conn


def test_rp_condensation_excludes_rp_and_prescribes_top(f1758_model):
    mesh, fixed, prescribed = cb.rp_condensed_free_dofs(f1758_model, pull_amp=0.0075)
    assert 999999 not in mesh
    # Bottom: U2 only fixed; U1 free (single-DOF semantics).
    # (Node 11 is both N_BOTTOM[0] and N_PIN, so pick a non-pin bottom node.)
    b0 = next(n for n in f1758_model.nsets["N_BOTTOM"] if n not in f1758_model.nsets["N_PIN"])
    assert fixed[(b0, 2)] == 0.0
    assert (b0, 1) not in fixed
    # Pin: U1 only
    pin = f1758_model.nsets["N_PIN"][0]
    assert fixed[(pin, 1)] == 0.0
    # Top: U1 fixed, U2 condensed to pull amplitude
    t0 = f1758_model.nsets["N_TOP"][0]
    assert fixed[(t0, 1)] == 0.0
    assert prescribed[(t0, 2)] == 0.0075


def test_case3_bc_contrast_is_both_dof():
    # Guards against accidentally applying Case-3 both-DOF map to PK decks.
    assert set(cb.BC_MAP["N_BOTTOM"]) == {2}
    assert set(cb.CASE3_BC_MAP["N_LOWER_HOLE"]) == {1, 2}


def test_gp_shapes():
    assert cb.gp_history_shapes(100, 7) == ((100, 4), (7,))


def test_threshold_separation():
    # strict fail / experimental pass (Case-3 plateau analogue)
    r = cb.classify_thresholds(mech=5e-11, phase=1e-13, proj=1e-13, combined=5e-11)
    assert not r["pass_strict_1e-12"] and r["pass_experimental_1e-10"]
    # production stationarity ok but strict+experimental fail
    r2 = cb.classify_thresholds(mech=1e-5, phase=1e-7, proj=1e-5, combined=1e-5)
    assert not r2["pass_strict_1e-12"] and not r2["pass_experimental_1e-10"]
    assert r2["production_stationarity_ok_1e-6"]
    # boundary: strict is < not <=
    r3 = cb.classify_thresholds(mech=1e-12, phase=0.0, proj=0.0, combined=1e-12)
    assert not r3["pass_strict_1e-12"]


def test_nan_fails_closed():
    r = cb.classify_thresholds(mech=float("nan"), phase=0.0, proj=0.0, combined=0.0)
    assert not r["pass_strict_1e-12"] and not r["pass_experimental_1e-10"]


def test_three_repeat_determinism():
    args = dict(mech=3e-13, phase=2e-13, proj=4e-13, combined=4e-13)
    results = [cb.classify_thresholds(**args) for _ in range(3)]
    assert results[0] == results[1] == results[2]
    assert results[0]["pass_strict_1e-12"]


def test_manifests_parse_and_declare_limits():
    import json
    for rel, case in [
        ("models/pandey_kumar_mode1/320_crossbench_case1/CASE1_DONOR_MANIFEST.json", "case1_mode1"),
        ("models/pandey_kumar_mode1/321_crossbench_case2/CASE2_DONOR_MANIFEST.json", "case2_offaxis_hole"),
        ("models/pandey_kumar_mode1/322_crossbench_case4/CASE4_DONOR_MANIFEST.json", "case4_seven_hole"),
    ]:
        d = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        assert d["case_key"] == case
        assert d["thresholds"]["strict"] == 1e-12
        assert d["thresholds"]["experimental"] == 1e-10
        assert d["thresholds"]["production_stationarity"] == 1e-6
        assert "u2_total_mm" in str(d["npz_contract"])
