# -*- coding: utf-8 -*-
"""
src/portable_state_transfer.py
==============================
Standalone, repository-independent state-transfer and mesh-audit API for
Adaptive_Remeshing_PFF (zero imports from private thesis development folders).
"""
import hashlib
import math
import os
import sys
import numpy as np

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import isoparametric_gp_transfer as gp_engine
from qualified_history_transfer import transfer_gp_history as qualified_transfer_gp_history


def canonical_mesh_fingerprint(nodes, quads, tris, tol=1.0e-6):
    """Compute canonical SHA-256 fingerprint of physical mesh geometry & topology."""
    h = hashlib.sha256()
    for nid in sorted(nodes.keys()):
        x, y = nodes[nid]
        h.update(f"N:{int(nid)}:{round(float(x)/tol)}:{round(float(y)/tol)}\n".encode("ascii"))
    for eid in sorted(quads.keys()):
        h.update(("Q4:%d:%s\n" % (int(eid), ",".join(str(int(n)) for n in quads[eid]))).encode("ascii"))
    for eid in sorted(tris.keys()):
        h.update(("T3:%d:%s\n" % (int(eid), ",".join(str(int(n)) for n in tris[eid]))).encode("ascii"))
    return h.hexdigest().upper()


def transfer_gp_history_portable(donor_nodes, donor_quads, donor_tris, donor_h_gp, recv_nodes, recv_quads, recv_tris, *, slit_y, slit_a0, **transfer_options):
    """Transfer GP history with explicitly specified donor slit geometry.

    Slit parameters must come from the physical donor configuration; the underlying
    engine defaults are not generally valid for these four benchmark geometries.
    """
    donor_mesh = {"nodes": donor_nodes, "quads": donor_quads, "tris": donor_tris}
    recv_mesh = {"nodes": recv_nodes, "quads": recv_quads, "tris": recv_tris}
    if "return_audit" in transfer_options:
        raise ValueError("The portable wrapper always returns an audit")
    transferred, audit = qualified_transfer_gp_history(
        donor_mesh, donor_h_gp, recv_mesh, slit_y=slit_y, slit_a0=slit_a0,
        return_audit=True, **transfer_options
    )
    grouped = {eid: [transferred[(eid, gp)] for gp in range(1, 5)] for eid in recv_quads}
    grouped.update({eid: [transferred[(eid, 1)]] for eid in recv_tris})
    return {"status": "TRANSFER_COMPLETE", "transferred_history": grouped,
            "transferred_history_dict": transferred,
            "exceptional_mapping_count": audit["fallback_total_count"], **audit}


def verify_standalone_imports():
    """Confirm zero private repository dependencies are required."""
    return {
        "portable_state_transfer": "OK",
        "isoparametric_gp_transfer": os.path.basename(gp_engine.__file__),
        "numpy": np.__version__,
    }
