# -*- coding: utf-8 -*-
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import irr_common as C
import c07_v5_operative_and_closure as v5main

KFU = v5main.phase_element_system
L0, GC = C.L0, C.GC

# single Q4 heterogeneous scan
q = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
for h in ([60, 60, 0.001, 0.001], [200, 200, 0.001, 0.001], [4000, 4000, 0.002, 0.002],
          [20000, 20, 0.002, 0.002], [20000, 2000, 0.002, 0.002]):
    K, F = KFU(1, q, h, L0, GC)
    u = np.linalg.solve(K, F)
    print("Q4", h, np.round(u, 6))

# two T3 patch: nodes 1,2,3,4 ; elems (1,2,3) and (2,4,3)
coords = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (0.0, 1.0), 4: (1.0, 1.2)}
t1 = [1, 2, 3]; t2 = [2, 4, 3]
def assemble(tris, Hs):
    n = 4
    K = np.zeros((n, n)); F = np.zeros(n)
    for tri, h in zip(tris, Hs):
        co = [coords[i] for i in tri]
        Ke, Fe = KFU(3, co, h, L0, GC)
        idx = [i - 1 for i in tri]
        for a in range(3):
            F[idx[a]] += Fe[a]
            for b in range(3):
                K[idx[a], idx[b]] += Ke[a, b]
    return K, F
for h1, h2 in ([[4000.0], [0.002]], [[40000.0], [0.002]], [[4000.0], [4.0]], [[40000.0], [40.0]],
               [[2.0], [40000.0]]):
    K, F = assemble([t1, t2], [h1, h2])
    u = np.linalg.solve(K, F)
    print("T3patch", h1, h2, np.round(u, 6))
