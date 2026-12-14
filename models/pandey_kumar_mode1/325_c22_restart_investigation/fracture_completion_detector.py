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
        node_to_elems = {}
        for i in damaged:
            for n in elements[i]:
                if n is None or n < 0:
                    continue
                node_to_elems.setdefault(n, []).append(i)

        def reachable(sources):
            seen = set(s for s in sources if s in damaged_set)
            q = deque(seen)
            while q:
                e = q.popleft()
                for n in elements[e]:
                    if n is None or n < 0:
                        continue
                    for nb in node_to_elems.get(n, ()):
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
        key = state.get("key") or (state.get("step"), state.get("increment"))
        key = str(key)  # canonical: survives to_dict/from_dict round-trip unchanged
        if key in self._seen_keys:
            return ("NOT_COMPLETE", "duplicate accepted state (restart-safe dedup)")
        self._seen_keys.add(key)
        rf = abs(float(state.get("rf2", 0.0)))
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
                    "for %d unique accepted states" % (
                        rf, self.force_fraction, self._causal_peak, self._confirmations))
                return ("COMPLETE", self._stopping_reason)
            return ("NOT_COMPLETE", "confirmation %d/%d" % (
                self._confirmations, self.confirmations_required))
        return ("NOT_COMPLETE", "topology=%s force_drop=%s" % (cond_topo, cond_force))

    # -- persistence (restart safety) ----------------------------------------
    def to_dict(self):
        return {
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
        obj = cls(d.get("damage_threshold", 0.95), d.get("force_fraction", 0.01),
                  d.get("confirmations_required", 2), d.get("enabled", False))
        obj._seen_keys = set(d.get("seen_keys", []))
        obj._confirmations = int(d.get("confirmations", 0))
        obj._causal_peak = float(d.get("causal_peak", 0.0))
        obj._complete = bool(d.get("complete", False))
        obj._stopping_reason = d.get("stopping_reason")
        return obj
