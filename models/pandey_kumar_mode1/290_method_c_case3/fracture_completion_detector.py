# -*- coding: utf-8 -*-
"""Candidate fracture-completion detector for Method C Case 3 (freeze candidate V1).

Status: DISABLED-BY-DEFAULT candidate. Production activation requires separate
independent review. Provisional offline-regression configuration only:
damage threshold 0.95, force fraction 0.01, 2 unique accepted-state
confirmations (reviewer-selected engineering values, NOT owner-approved
production acceptance thresholds).

Design (per validated Decision B HND-C22R-FINAL-20261214-001):
- Evaluated at the accepted-state checkpoint BEFORE mesh generation/transfer.
- COMPLETE requires BOTH (a) verified separation topology on element adjacency
  (notch-seed component reaches hole AND hole-to-far-boundary component exists,
  i.e. loaded region disconnected from fixed region), and (b) causal force drop:
  |RF| < frac * peak|RF| over eligible accepted states seen SO FAR (no future).
- Confirmations require UNIQUE eligible accepted states (deduplicated by
  (step, increment) key); rejected/duplicate/restart-collapsed states never count.
- Returns COMPLETE / NOT_COMPLETE / INDETERMINATE explicitly.
- Independent of remeshing indicator; preserves +-5% transfer gate/no-healing
  (those remain caller responsibilities; detector only gates continuation).
- No historical cycle numbers or displacements hardcoded.
"""
from collections import deque


class FractureCompletionDetector(object):
    """Stateful detector; persist state via to_dict()/from_dict() for restart safety."""

    def __init__(self, damage_threshold=0.95, force_fraction=0.01,
                 confirmations_required=2, enabled=False):
        self.damage_threshold = float(damage_threshold)
        self.force_fraction = float(force_fraction)
        self.confirmations_required = int(confirmations_required)
        self.enabled = bool(enabled)          # disabled-by-default candidate
        self._seen_keys = set()               # (step, inc) of counted/eligible states
        self._confirmations = 0
        self._causal_peak = 0.0
        self._complete = False
        self._stopping_reason = None

    # -- topology ------------------------------------------------------------
    @staticmethod
    def separation_topology(elements, coords, damage, seed_elems, hole_elems,
                            far_boundary_elems, threshold):
        """True if damaged graph connects seed->hole AND hole->far boundary.

        elements: list of node-index tuples (padding -1 ignored).
        coords: node_id -> (x, y). damage: element index -> d in [0,1].
        seed/hole/far sets: element indices defining regions.
        Edge-adjacency via shared nodes. Returns None if inputs incomplete.
        """
        if not elements or not coords or damage is None:
            return None
        try:
            damaged = [i for i, d in enumerate(damage) if d is not None and d >= threshold]
        except TypeError:
            return None
        if not damaged:
            return False
        damaged_set = set(damaged)
        # Edge adjacency (R3-03): elements connect only via a shared node
        # PAIR (element edge), not a single shared vertex.
        def edges_of(i):
            ns = [n for n in elements[i] if n is not None and n >= 0]
            es = set()
            for a in range(len(ns)):
                for b in range(a + 1, len(ns)):
                    es.add((min(ns[a], ns[b]), max(ns[a], ns[b])))
            return es
        edge_to_elems = {}
        elem_edges = {}
        for i in damaged:
            es = edges_of(i)
            elem_edges[i] = es
            for e in es:
                edge_to_elems.setdefault(e, []).append(i)

        def reachable(sources):
            seen = set(s for s in sources if s in damaged_set)
            q = deque(seen)
            while q:
                e = q.popleft()
                for ed in elem_edges.get(e, ()):
                    for nb in edge_to_elems.get(ed, ()):
                        if nb not in seen:
                            seen.add(nb)
                            q.append(nb)
            return seen

        seed_reach = reachable(seed_elems)
        if not (seed_reach & set(hole_elems)):
            return False
        hole_reach = reachable(hole_elems)
        return bool(hole_reach & set(far_boundary_elems))

    # -- main evaluation ------------------------------------------------------
    def evaluate(self, state):
        """state keys: step, increment, rf2, accepted(bool), topology_verified(bool/None),
        provenance_ok(bool), transfer_collapsed(bool), key optional override.
        Returns (classification, reason)."""
        if not self.enabled:
            return ("DISABLED", "candidate detector disabled (default)")
        if self._complete:
            return ("COMPLETE", self._stopping_reason or "already confirmed")
        if state is None or not state.get("accepted", False):
            return ("NOT_COMPLETE", "state not an accepted solver state")
        if state.get("transfer_collapsed"):
            return ("NOT_COMPLETE", "transfer-collapse state not eligible")
        if not state.get("provenance_ok", False):
            return ("INDETERMINATE", "phase-field provenance missing/invalid")
        if state.get("topology_verified") is None:
            return ("INDETERMINATE", "topology unverifiable from supplied fields")
        # R3-02: missing/nonfinite RF must never be read as zero force.
        _rf_raw = state.get("rf2", None)
        try:
            _rf_val = float(_rf_raw)
            if _rf_val != _rf_val or _rf_val in (float("inf"), float("-inf")):
                raise ValueError("nonfinite")
        except (TypeError, ValueError):
            return ("INDETERMINATE", "RF2 missing/nonfinite: no state change")
        # R3-05: dedup identity bound to lineage/cycle/job when supplied.
        _lin = state.get("lineage") or state.get("job") or state.get("cycle")
        key = state.get("key") or (state.get("step"), state.get("increment"))
        key = str((_lin, key)) if _lin is not None else str(key)
        if key in self._seen_keys:
            return ("NOT_COMPLETE", "duplicate accepted state (restart-safe dedup)")
        self._seen_keys.add(key)
        rf = abs(_rf_val)
        self._causal_peak = max(self._causal_peak, rf)
        cond_topo = bool(state.get("topology_verified"))
        cond_force = (self._causal_peak > 0.0 and
                      rf < self.force_fraction * self._causal_peak)
        if cond_topo and cond_force:
            self._confirmations += 1
            if self._confirmations >= self.confirmations_required:
                self._complete = True
                self._stopping_reason = (
                    "separation topology + RF %.6g < %.3g*causal-peak %.6g "
                    "for %d consecutive unique accepted states" % (
                        rf, self.force_fraction, self._causal_peak, self._confirmations))
                return ("COMPLETE", self._stopping_reason)
            return ("NOT_COMPLETE", "confirmation %d/%d" % (
                self._confirmations, self.confirmations_required))
        # R3-01: an eligible state failing either condition breaks the
        # consecutive-confirmation streak (duplicates/rejected/missing-evidence
        # states return above without touching the counter).
        self._confirmations = 0
        return ("NOT_COMPLETE", "topology=%s force_drop=%s (streak reset)" % (cond_topo, cond_force))

    # -- persistence (restart safety) ----------------------------------------
    SCHEMA_VERSION = 2

    def to_dict(self):
        return {
            "schema_version": self.SCHEMA_VERSION,
            "damage_threshold": self.damage_threshold,
            "force_fraction": self.force_fraction,
            "confirmations_required": self.confirmations_required,
            "enabled": self.enabled,
            "seen_keys": sorted(str(k) for k in self._seen_keys),
            "confirmations": self._confirmations,
            "causal_peak": self._causal_peak,
            "complete": self._complete,
            "stopping_reason": self._stopping_reason,
        }

    @classmethod
    def from_dict(cls, d):
        """R3-08: versioned schema + consistency validation. Raises ValueError
        on any inconsistency (caller must treat as INDETERMINATE, never adopt)."""
        if not isinstance(d, dict):
            raise ValueError("persisted detector state is not a mapping")
        ver = d.get("schema_version", 1)
        if ver not in (1, 2):
            raise ValueError("unsupported detector schema_version %r" % (ver,))
        thr = float(d.get("damage_threshold", 0.95))
        frac = float(d.get("force_fraction", 0.01))
        req = int(d.get("confirmations_required", 2))
        if not (0.0 < thr <= 1.0 and 0.0 < frac <= 1.0 and req >= 1):
            raise ValueError("persisted detector parameters out of bounds")
        conf = int(d.get("confirmations", 0))
        peak = float(d.get("causal_peak", 0.0))
        complete = bool(d.get("complete", False))
        if conf < 0 or conf > req:
            raise ValueError("confirmation count %r outside [0, %d]" % (conf, req))
        if peak != peak or peak < 0:
            raise ValueError("causal peak nonfinite/negative")
        if complete and conf < req:
            raise ValueError("COMPLETE latch inconsistent with confirmation count")
        obj = cls(thr, frac, req, d.get("enabled", False))
        obj._seen_keys = set(str(k) for k in d.get("seen_keys", []))
        obj._confirmations = conf
        obj._causal_peak = peak
        obj._complete = complete
        obj._stopping_reason = d.get("stopping_reason")
        return obj
