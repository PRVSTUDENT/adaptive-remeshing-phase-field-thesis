"""Synthetic-fixture tests for the offline B45K forward-solve post-processing V2 module.

EVERY numeric fixture in this file is SYNTHETIC (in-test constructed) and labelled as such.
Nothing here executes Abaqus, submits PBS, contacts the scheduler or reads an ODB. Synthetic
success is NOT B45K physical validation. One test additionally performs a READ-ONLY ABI
check on the local immutable deck/UEL bytes (no execution) and one geometry parse of the
local binding deck (no execution).
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
B45K_PREP = ROOT / "results" / "validation" / "case3_reference_qualification" / "b45k_prep"
MODULE = B45K_PREP / "extract_forward_solve_v2.py"

sys.path.insert(0, str(B45K_PREP))
import extract_forward_solve_v2 as v2  # noqa: E402


# --------------------------------------------------------------------------- fixtures (SYNTHETIC)
def synthetic_sdv(damage, n=20, index=14):
    """SYNTHETIC SDV vector of the declared ABI length with one damage value."""
    vec = [0.0] * n
    vec[index - 1] = damage
    return vec


SYNTHETIC_RF_PATH = [
    # (step, inc, lpf, u2, rf2, max_damage) -- SYNTHETIC RIKS path with a u2 plateau + reversal
    (2, 1, 0.10, 0.10, 2.0, 0.0),
    (2, 2, 0.20, 0.50, 4.0, 0.0),
    (2, 3, 0.30, 1.00, 5.0, 0.0),
    (2, 4, 0.40, 1.00, 4.8, 0.1),
    (2, 5, 0.50, 0.90, 4.0, 0.2),
    (2, 6, 0.60, 0.90, 3.8, 0.3),
    (2, 7, 0.70, 1.20, 0.1, 0.9),
]

SYNTHETIC_STRIP_NODES = {1: [1, 2, 6, 5], 2: [2, 3, 7, 6], 3: [3, 4, 8, 7]}
SYNTHETIC_PAIRS = [{"name": "ligament", "a": {1, 5}, "b": {4, 8}}]


class SyntheticOdbBackend:
    """SYNTHETIC in-test ODB-like backend (NOT an Abaqus ODB; clearly synthetic)."""

    label = "SYNTHETIC_TEST_ODB_BACKEND"

    def __init__(self, sdv_by_increment):
        self._sdv = sdv_by_increment
        self._nodes = SYNTHETIC_STRIP_NODES
        self.closed = False

    def list_steps(self):
        return ["Step-1", "Step-2"]

    def element_connectivity(self, instance=None, element_set=None):
        return {k: list(v) for k, v in self._nodes.items()}

    def sdv_by_element(self, step, increment, instance=None, field="SDV"):
        return {k: list(v) for k, v in self._sdv[increment].items()}

    def close(self):
        self.closed = True


# --------------------------------------------------------------------------- self-check / API
def test_self_check_passes():
    r = subprocess.run([sys.executable, "-B", str(MODULE), "--self-check"],
                       capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "self-check: PASS" in r.stdout and "synthetic" in r.stdout.lower()


# --------------------------------------------------------------------------- repeated displacement
def test_repeated_displacement_plateaus_are_preserved():
    pl = v2.detect_repeated_displacement(SYNTHETIC_RF_PATH)
    assert len(pl) == 2
    assert pl[0]["u2_mm"] == 1.00 and pl[0]["n_increments"] == 2 and pl[0]["lpf_changed"]
    assert pl[1]["u2_mm"] == 0.90 and pl[1]["n_increments"] == 2
    assert pl[1]["step_inc"] == [(2, 5), (2, 6)]


def test_branch_split_never_u2_sorts_and_peaks_are_per_branch():
    brs = v2.split_branches_v2(SYNTHETIC_RF_PATH)
    assert brs == [[0, 1, 2, 3], [4, 5], [6]]
    peaks, running = v2.branch_peaks(SYNTHETIC_RF_PATH)
    assert [p["peak_rf2_kN"] for p in peaks] == [5.0, 4.0, 0.1]
    assert running == [2.0, 4.0, 5.0, 5.0, 5.0, 5.0, 5.0]


def test_matched_compare_flags_ambiguous_u2_branches():
    rows = v2.matched_compare_v2(SYNTHETIC_RF_PATH, SYNTHETIC_RF_PATH, [0.10, 0.90])
    amb = [r for r in rows if r["u2_mm"] == 0.90][0]
    assert amb["RF2_B45K_RIKS_kN"] is None
    assert amb["RF2_B45K_RIKS_kN_n_branch_hits"] >= 2
    una = [r for r in rows if r["u2_mm"] == 0.10][0]
    assert una["RF2_B45K_RIKS_kN"] is not None and una["RF2_B45K_RIKS_kN_branch"] == 0


# --------------------------------------------------------------------------- synthetic SDV topology
def test_sdv_topology_two_thresholds_and_fail_closed():
    sdv_intact = {e: synthetic_sdv(0.01) for e in SYNTHETIC_STRIP_NODES}
    c0 = v2.extract_crack_connectivity_v2(SYNTHETIC_STRIP_NODES, sdv_intact,
                                          thresholds=(0.5, 0.9), boundary_pairs=SYNTHETIC_PAIRS)
    assert c0["topology_broken"] is False and c0["thresholds_broken"] == []

    sdv_mid = dict(sdv_intact)
    sdv_mid[2] = synthetic_sdv(0.6)  # > 0.5 but <= 0.9
    c1 = v2.extract_crack_connectivity_v2(SYNTHETIC_STRIP_NODES, sdv_mid,
                                          thresholds=(0.5, 0.9), boundary_pairs=SYNTHETIC_PAIRS)
    assert c1["thresholds_broken"] == ["0.5"] and c1["topology_broken"] is True
    assert c1["per_threshold"]["0.9"]["both_ligaments_broken"] is False

    sdv_hot = dict(sdv_intact)
    sdv_hot[2] = synthetic_sdv(0.99)
    c2 = v2.extract_crack_connectivity_v2(SYNTHETIC_STRIP_NODES, sdv_hot,
                                          thresholds=(0.5, 0.9), boundary_pairs=SYNTHETIC_PAIRS)
    assert sorted(c2["thresholds_broken"]) == ["0.5", "0.9"]

    with pytest.raises(KeyError):
        v2.extract_crack_connectivity_v2(SYNTHETIC_STRIP_NODES, {1: synthetic_sdv(0.0)})
    with pytest.raises(ValueError):
        v2.extract_crack_connectivity_v2(SYNTHETIC_STRIP_NODES, {})
    with pytest.raises(ValueError):
        v2.authenticate_sdv_vector([0.0] * 5)          # shorter than damage index
    assert v2.authenticate_sdv_vector([0.0] * 20)["damage"] == 0.0  # valid length/shape
    out_of_range = [0.0] * 20
    out_of_range[13] = 1.5  # SDV index 14 out of [0,1]
    with pytest.raises(ValueError):
        v2.authenticate_sdv_vector(out_of_range)


# --------------------------------------------------------------------------- synthetic ABI
def test_output_abi_rejects_wrong_uel_and_missing_sdv():
    good_deck = ("*STEP, NAME=Step-1\n*OUTPUT, FIELD\n*ELEMENT OUTPUT, ELSET=umatelem\n"
                 "MISESERI, S, E, SDV\n*END STEP\n"
                 "*STEP, NAME=Step-2\n*OUTPUT, FIELD\n*ELEMENT OUTPUT, ELSET=umatelem\n"
                 "MISESERI, S, E, SDV\n*END STEP\n")
    good_uel = "C STATEV(14) = d\n        SVARS(14) = D_VAL\n"
    # SYNTHETIC: expected digest of this synthetic UEL text
    import hashlib
    synthetic_sha = hashlib.sha256(good_uel.encode()).hexdigest().upper()
    abi = v2.authenticate_output_abi(good_deck, good_uel, expected_uel_sha256=synthetic_sha)
    assert abi["authenticated"] is True, abi["failure_reasons"]

    # wrong UEL identity (historical REF-B digest is never accepted as the frozen UEL)
    bad = v2.authenticate_output_abi(good_deck, good_uel,
                                     expected_uel_sha256=v2.UEL_SHA_CURRENT_FULL)
    assert bad["authenticated"] is False
    assert "A1_uel_sha256_matches_frozen" in bad["failure_reasons"]

    # deck without SDV on element output
    no_sdv = good_deck.replace("SDV", "S")
    bad2 = v2.authenticate_output_abi(no_sdv, good_uel, expected_uel_sha256=synthetic_sha)
    assert bad2["authenticated"] is False
    assert "A2_sdv_requested_on_element_output" in bad2["failure_reasons"]


def test_authentic_local_deck_and_uel_abi_readonly():
    """READ-ONLY ABI check of the local immutable PK_C3_B45K_RIKS.inp / f42_mixed_uel.for."""
    deck = B45K_PREP / "PK_C3_B45K_RIKS.inp"
    uel = B45K_PREP / "f42_mixed_uel.for"
    if not (deck.is_file() and uel.is_file()):
        pytest.skip("local immutable deck/UEL not present next to the module")
    abi = v2.authenticate_output_abi(deck.read_text(encoding="utf-8", errors="replace"),
                                     uel.read_text(encoding="utf-8", errors="replace"))
    assert abi["authenticated"] is True, abi["failure_reasons"]
    assert abi["A1_uel_sha256"] == v2.UEL_SHA_CURRENT_FULL
    assert abi["A2_sdv_elsets"] == ["umatelem", "umatelem"]
    assert abi["damage_sdv_index"] == 14


# --------------------------------------------------------------------------- synthetic ODB front end
def test_odb_connectivity_with_synthetic_backend_and_abi_gate():
    sdv_increment_7 = {e: list(synthetic_sdv(0.01)) for e in SYNTHETIC_STRIP_NODES}
    sdv_increment_7[2] = synthetic_sdv(0.99)
    backend = SyntheticOdbBackend({7: sdv_increment_7})
    res = v2.extract_odb_connectivity_v2(
        odb_path=None, increment=7, step="Step-2", element_set="umatelem",
        boundary_pairs=SYNTHETIC_PAIRS, thresholds=(0.5, 0.9), backend=backend,
        abi={"authenticated": True})
    assert res["topology_broken"] is True
    assert sorted(res["thresholds_broken"]) == ["0.5", "0.9"]
    assert res["backend"] == "SyntheticOdbBackend"
    assert res["step"] == "Step-2" and res["increment"] == 7

    # unauthenticated ABI refuses
    with pytest.raises(ValueError):
        v2.extract_odb_connectivity_v2(None, 7, backend=backend, abi={"authenticated": False})
    # missing frame fails closed
    with pytest.raises(KeyError):
        v2.extract_odb_connectivity_v2(None, 999, backend=backend, abi={"authenticated": True})


def test_odb_absent_raises_instead_of_force_fallback(tmp_path):
    with pytest.raises(NotImplementedError):
        v2.extract_odb_connectivity_v2(str(tmp_path / "absent.odb"), increment=1)


# --------------------------------------------------------------------------- synthetic ligament
def test_ligament_corridor_and_undetermined_w0():
    centroids = {1: (0.5, 0.5), 2: (0.5, 1.5), 3: (1.5, 0.5), 4: (1.5, 1.5)}
    corridor = {"name": "strip", "longitudinal_axis": "x",
                "longitudinal_range": [0.0, 2.0], "transverse_range": [0.0, 2.0], "n_bins": 2}
    full = v2.corridor_width(centroids, {1, 2, 3, 4}, corridor)
    assert abs(full["min_width"] - 1.0) < 1e-9
    cut = v2.evaluate_ligament(centroids, {1, 3}, [corridor], {"strip": 1.0}, 0.10)
    assert cut["ligament_ok"] is True and cut["remaining_min_width"] == 0.0
    naive = v2.evaluate_ligament(centroids, {1, 3}, [corridor], {}, 0.10)
    assert naive["ligament_ok"] is None  # unregistered w0 is never silently satisfied


# --------------------------------------------------------------------------- synthetic conjunction
def test_conjunctive_severance_three_valued():
    low = SYNTHETIC_RF_PATH[:-1] + [(2, 7, 0.70, 1.20, 0.1, 0.9)]

    force_only = v2.evaluate_severance(low)
    assert force_only["conjunctive_verdict"] == "UNDETERMINED_FORCE_ONLY"
    assert force_only["severed"] is None and force_only["severed_by_force"] is True

    cx = {(2, 7): {"topology_broken": True, "thresholds_broken": ["0.9"]}}
    lg = {(2, 7): {"ligament_ok": True}}
    sev = v2.evaluate_severance(low, cx, lg)
    assert sev["conjunctive_verdict"] == "SEVERED" and sev["severed"] is True
    assert sev["first_severance"]["inc"] == 7

    partial_cx = v2.evaluate_severance(low, cx, {})
    assert partial_cx["conjunctive_verdict"] == "UNDETERMINED_FORCE_ONLY"
    assert "ligament_ok" in partial_cx["undetermined_reason"]

    partial_lg = v2.evaluate_severance(low, {}, lg)
    assert partial_lg["conjunctive_verdict"] == "UNDETERMINED_FORCE_ONLY"

    peak_path = [(2, i + 1, 0.1 * (i + 1), 0.1 * (i + 1), 4.0 + 0.1 * i, 0.0) for i in range(4)]
    ns = v2.evaluate_severance(peak_path, cx, lg)
    assert ns["conjunctive_verdict"] == "NOT_SEVERED" and ns["severed"] is False


def test_first_severance_is_first_qualifying_increment_not_last():
    rows = [(2, 1, 0.10, 0.10, 5.0, 0.0),
            (2, 2, 0.20, 0.20, 0.20, 0.5),   # force ok (0.20 < 0.05*5) and criteria met -> FIRST
            (2, 3, 0.30, 0.30, 0.10, 0.9)]
    cx = {(2, 2): {"topology_broken": True, "thresholds_broken": ["0.5"]},
          (2, 3): {"topology_broken": True, "thresholds_broken": ["0.5", "0.9"]}}
    lg = {(2, 2): {"ligament_ok": True}, (2, 3): {"ligament_ok": True}}
    res = v2.evaluate_severance(rows, cx, lg)
    assert res["conjunctive_verdict"] == "SEVERED"
    assert res["first_severance"]["inc"] == 2 and res["first_severance"]["step"] == 2


# --------------------------------------------------------------------------- real geometry parse
def test_local_deck_geometry_parses_umatelem():
    """READ-ONLY parse of the local binding deck geometry (no execution)."""
    deck = B45K_PREP / "PK_C3_B45K_RIKS.inp"
    if not deck.is_file():
        pytest.skip("local binding deck not present")
    g = v2.parse_inp_geometry(str(deck))
    assert len(g["nodes"]) == 45022
    assert len(g["wanted_element_ids"] or []) == 45009
    conn = {len(g["elements"][e]) for e in g["wanted_element_ids"]}
    assert conn == {3, 4}
