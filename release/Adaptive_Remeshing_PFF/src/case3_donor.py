"""Case 3 checkpoint integrity loader; scientific eligibility remains separate.

Recorded loader extracted from Package 312 source SHA-256 B83338FEC1F48C323735E3A7CAE6D51893CA84A2C273F33A2496B54B85FD684A.
The parser binding and function name are adapted for the standalone package.
"""
import math
import os
import re
import numpy as np
from qualified_case3_deck import compute_sha256, parse_case3_mesh_and_sets_from_inp

def _recorded_load_verified_donor_state(donor_inp_path, donor_npz_path, expected_npz_sha256=None, expected_inp_sha256=None):
    """
    Fail-closed donor state loader (P309-HPC-DONOR-02 + N1-RAW-BOUNDS-01):
      - Verifies on-disk SHA-256 of donor NPZ and donor INP;
      - Validates finite, exact [0.0, 1.0] raw terminal damage, H >= 0.0, 100% GP coverage,
        finite scalar u2/RF2, and max_d >= 0.5 driver trigger.
    """
    if not os.path.isfile(donor_inp_path):
        raise FileNotFoundError("Missing donor input deck: %s" % donor_inp_path)
    if not os.path.isfile(donor_npz_path):
        raise FileNotFoundError("Missing donor NPZ: %s" % donor_npz_path)

    inp_sha = compute_sha256(donor_inp_path)
    npz_sha = compute_sha256(donor_npz_path)
    if expected_inp_sha256 and inp_sha != str(expected_inp_sha256).upper():
        raise ValueError("Donor INP SHA-256 mismatch: %s != %s" % (inp_sha, expected_inp_sha256))
    if expected_npz_sha256 and npz_sha != str(expected_npz_sha256).upper():
        raise ValueError("Donor NPZ SHA-256 mismatch: %s != %s" % (npz_sha, expected_npz_sha256))

    mesh = parse_case3_mesh_and_sets_from_inp(donor_inp_path)
    nodes, quads, tris = mesh["nodes"], mesh["quads"], mesh["tris"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))

    npz = np.load(donor_npz_path)
    all_nids_npz = [int(x) for x in npz["all_nids"]]
    phase_nids_npz = [int(x) for x in npz["phase_nids"]]
    if sorted(phase_nids_npz) != phase_nids:
        raise ValueError("Donor NPZ phase_nids (%d) != deck phase nodes (%d)" % (len(phase_nids_npz), len(phase_nids)))
    if sorted(all_nids_npz) != sorted(nodes.keys()):
        raise ValueError("Donor NPZ all_nids (%d) != deck nodes (%d)" % (len(all_nids_npz), len(nodes)))

    u_arr = np.asarray(npz["u_term"], dtype=np.float64)
    d_arr = np.asarray(npz["d_term"], dtype=np.float64)
    lb_arr = np.asarray(npz["lb_term"], dtype=np.float64)
    lam_arr = np.asarray(npz["lam_term"], dtype=np.float64)
    h_arr = np.asarray(npz["h_term"], dtype=np.float64)
    gp_eids = [int(x) for x in npz["gp_eids"]]
    gp_kpts = [int(x) for x in npz["gp_kpts"]]

    if not (np.all(np.isfinite(u_arr)) and np.all(np.isfinite(d_arr)) and np.all(np.isfinite(lb_arr)) and np.all(np.isfinite(lam_arr)) and np.all(np.isfinite(h_arr))):
        raise ValueError("Donor NPZ contains non-finite state values")
    if float(np.min(d_arr)) < 0.0 or float(np.max(d_arr)) > 1.0:
        raise ValueError("N1-RAW-BOUNDS-01: raw d_term outside exact [0.0, 1.0]: [%.3e, %.9f]" % (float(np.min(d_arr)), float(np.max(d_arr))))
    if float(np.min(lb_arr)) < 0.0 or float(np.max(lb_arr)) > 1.0:
        raise ValueError("Donor lb_term outside exact [0.0, 1.0]")
    if float(np.max(d_arr)) < 0.5:
        raise ValueError("Donor max_d=%.4f < 0.5 F1852 damage threshold" % float(np.max(d_arr)))
    if float(np.min(h_arr)) < 0.0:
        raise ValueError("Donor H_term contains negative value %.3e" % float(np.min(h_arr)))

    expected_gp_keys = set((e, g) for e in quads for g in range(1, 5)) | set((e, 1) for e in tris)
    h_gp = {}
    for e, k, hv in zip(gp_eids, gp_kpts, h_arr):
        h_gp[(int(e), int(k))] = float(hv)
    if set(h_gp.keys()) != expected_gp_keys:
        raise ValueError("Donor GP coverage mismatch: got %d, expected %d" % (len(h_gp), len(expected_gp_keys)))

    u2_mm = float(npz["terminal_u2_mm"])
    rf2_kN = float(npz["terminal_rf2_kN"])
    if not (math.isfinite(u2_mm) and math.isfinite(rf2_kN)):
        raise ValueError("Non-finite terminal scalar u2/RF2")

    return {
        "inp_path": donor_inp_path,
        "inp_sha256": inp_sha,
        "npz_path": donor_npz_path,
        "npz_sha256": npz_sha,
        "mesh": mesh,
        "u_by_nid": {int(n): (float(uv[0]), float(uv[1])) for n, uv in zip(all_nids_npz, u_arr)},
        "d_by_nid": {int(n): float(v) for n, v in zip(phase_nids_npz, d_arr)},
        "lb_by_nid": {int(n): float(v) for n, v in zip(phase_nids_npz, lb_arr)},
        "lam_by_nid": {int(n): float(v) for n, v in zip(phase_nids_npz, lam_arr)},
        "h_gp": h_gp,
        "terminal_step": int(npz["terminal_step"]),
        "terminal_increment": int(npz["terminal_increment"]),
        "terminal_u2_mm": u2_mm,
        "terminal_rf2_kN": rf2_kN,
    }


def load_case3_donor(donor_inp_path, donor_npz_path, *, expected_inp_sha256,
                     expected_npz_sha256, expected_step, expected_increment):
    """Check explicit hashes, cutoff, array shape and recorded donor integrity.

    This checks artifact consistency, not who produced the checkpoint or whether
    it was scientifically accepted. Those independent provenance gates remain open.
    """
    for value in (expected_inp_sha256, expected_npz_sha256):
        if not isinstance(value, str) or not re.fullmatch(r'[0-9A-Fa-f]{64}', value):
            raise ValueError('Both expected SHA-256 values are required')
    if any(isinstance(v,bool) or not isinstance(v,int) or v<1 for v in (expected_step,expected_increment)):
        raise ValueError('Expected step and increment must be positive integers')
    if not os.path.isfile(donor_inp_path) or not os.path.isfile(donor_npz_path):
        raise FileNotFoundError('Donor deck or checkpoint missing')
    if compute_sha256(donor_inp_path)!=expected_inp_sha256.upper() or compute_sha256(donor_npz_path)!=expected_npz_sha256.upper():
        raise ValueError('Donor artifact hash mismatch')
    with np.load(donor_npz_path,allow_pickle=False) as z:
        all_nids=np.asarray(z['all_nids']);phase=np.asarray(z['phase_nids']);ge=np.asarray(z['gp_eids']);gk=np.asarray(z['gp_kpts'])
        if any(a.ndim!=1 for a in (all_nids,phase,ge,gk)):
            raise ValueError('Donor ID arrays must be one-dimensional')
        if any(a.dtype.kind not in 'iu' for a in (all_nids,phase,ge,gk)):
            raise ValueError('Donor IDs must be integer arrays')
        if len(set(all_nids.tolist()))!=len(all_nids) or len(set(phase.tolist()))!=len(phase):
            raise ValueError('Duplicate donor node IDs')
        if len(ge)!=len(gk) or len(set(zip(ge.tolist(),gk.tolist())))!=len(ge):
            raise ValueError('Duplicate or mismatched donor GP IDs')
        if np.asarray(z['u_term']).shape!=(len(all_nids),2): raise ValueError('Donor displacement shape mismatch')
        for key in ('d_term','lb_term','lam_term'):
            if np.asarray(z[key]).shape!=(len(phase),): raise ValueError('Donor phase state shape mismatch: '+key)
        if np.asarray(z['h_term']).shape!=(len(ge),): raise ValueError('Donor history shape mismatch')
        for key,expected in (('terminal_step',expected_step),('terminal_increment',expected_increment)):
            val=np.asarray(z[key])
            if val.shape!=() or val.dtype.kind not in 'iu' or int(val)!=expected:
                raise ValueError('Donor cutoff mismatch: '+key)
    donor=_recorded_load_verified_donor_state(donor_inp_path,donor_npz_path,
                                               expected_npz_sha256=expected_npz_sha256,
                                               expected_inp_sha256=expected_inp_sha256)
    donor['integrity_status']='HASH_AND_CUTOFF_CHECKED_NOT_SCIENTIFICALLY_ACCEPTED'
    return donor
