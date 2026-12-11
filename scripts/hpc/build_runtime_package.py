"""Build the self-contained Python runtime tree for adapter mode1-python-coupled-newton-v1.

Walks the transitive import closure of the coupled-Newton solver, mirroring the repo
directory structure under the package ``runtime/`` dir (so the solver's own
``REPO_ROOT = dirname(dirname(__file__))`` bootstrap keeps resolving ``scripts.validation.*``
and ``models/pandey_kumar_mode1/312_.../src/*``).

Aider-owned files are recursed into (for their imports) but are NEVER staged: they are
frozen with their final hashes only after Aider's derivative-verification repair completes.

Usage:
  python scripts/hpc/build_runtime_package.py --dry-run   # print closure only
  python scripts/hpc/build_runtime_package.py --stage     # copy into runtime/ and print hashes JSON
"""
import argparse
import ast
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PKG = REPO / 'models/pandey_kumar_mode1/313_method_c_case3_python_coupled_newton_hpc'
RUNTIME = PKG / 'runtime'
SRC_RELPATH = 'models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src'
SRC = REPO / SRC_RELPATH

# Aider-owned: recurse for imports, never stage.
AIDER_EXCLUDE = {
    'scripts/validation/diagnose_1427568_consistent_coupled_newton.py',
    'scripts/validation/generate_1427139_forensics_and_figure.py',
    'tests/unit/test_1427568_consistent_newton_regression.py',
}

SEEDS = [
    'scripts/validation/diagnose_1427568_consistent_coupled_newton.py',
    'scripts/validation/generate_1427139_forensics_and_figure.py',
    # Dynamically loaded at import time by state_transfer_and_deck.py via
    # importlib.util.spec_from_file_location (not visible to static import walking).
    'models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n_preflight_and_transfer.py',
    'models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/stage_n3_orchestrator_hardened.py',
    'models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/case3_stage_c_orchestrator_patched_r2.py',
]


def resolve(name):
    parts = name.split('.')
    head = parts[0]
    if head in ('scripts', 'models'):
        rel = '/'.join(parts) + '.py'
        if (REPO / rel).is_file():
            return rel
        return None
    cand = SRC / (head + '.py')
    if cand.is_file():
        return SRC_RELPATH + '/' + head + '.py'
    cand = REPO / (head + '.py')
    if cand.is_file():
        return head + '.py'
    return None


def package_inits(rel):
    # Ensure parent package __init__.py files are staged where they exist.
    out = []
    parts = Path(rel).parts[:-1]  # drop the .py
    for i in range(1, len(parts) + 1):
        init = '/'.join(parts[:i]) + '/__init__.py'
        if (REPO / init).is_file():
            out.append(init)
    return out


def local_imports(rel):
    tree = ast.parse((REPO / rel).read_text(encoding='utf-8'), filename=rel)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                r = resolve(a.name)
                if r:
                    found.add(r)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            mod = node.module or ''
            for a in node.names:
                full = (mod + '.' + a.name) if mod else a.name
                r = resolve(full)
                if r:
                    found.add(r)
            if mod:
                r = resolve(mod)
                if r:
                    found.add(r)
    return found


def compute_closure():
    closure = set()
    queue = list(SEEDS)
    seen = set()
    while queue:
        rel = queue.pop()
        if rel in seen:
            continue
        seen.add(rel)
        if rel not in AIDER_EXCLUDE:
            closure.add(rel)
        for dep in local_imports(rel):
            if dep not in seen and dep not in closure:
                queue.append(dep)
    # Add package __init__ files
    inits = set()
    for rel in list(closure):
        inits.update(package_inits(rel))
    closure.update(inits)
    return sorted(closure)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--stage', action='store_true')
    args = ap.parse_args()
    closure = compute_closure()
    print('RUNTIME_CLOSURE (%d files, Aider-owned excluded from staging):' % len(closure))
    for rel in closure:
        marker = 'AIDER-PENDING' if rel in AIDER_EXCLUDE else 'stage'
        print('  [%s] %s' % (marker, rel))
    if args.stage:
        if RUNTIME.exists():
            import shutil
            shutil.rmtree(RUNTIME)
        hashes = {}
        for rel in closure:
            if rel in AIDER_EXCLUDE:
                continue
            src = REPO / rel
            dst = RUNTIME / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
            hashes[rel] = hashlib.sha256(src.read_bytes()).hexdigest()
        print('\nRUNTIME_SOURCE_HASHES_JSON_BEGIN')
        print(json.dumps(hashes, indent=2, sort_keys=True))
        print('RUNTIME_SOURCE_HASHES_JSON_END')
    return 0


if __name__ == '__main__':
    sys.exit(main())
