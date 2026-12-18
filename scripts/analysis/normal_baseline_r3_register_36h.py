#!/usr/bin/env python3
"""Register the exact isolated 36h benchmark profiles in branch-local pins."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
template = ROOT / 'scripts/analysis/normal_baseline_r3_register_case3.py'
source = template.read_text(encoding='utf-8')
replacements = {
    "/benchmark_candidates_refined'": "/benchmark_36h'",
    "for case in ('case3',):": "for case in ('case4', 'case3'):",
    "case.capitalize() + 'r' + kind.capitalize()": "case.capitalize() + '36h' + kind.capitalize()",
}
for old, new in replacements.items():
    if source.count(old) != 1:
        raise RuntimeError('Unexpected registration template: ' + old)
    source = source.replace(old, new)
submit = (ROOT / 'scripts/hpc/Submit-Mode1Batch.ps1').read_text(encoding='utf-8')
match = re.search(r"@\('NORMAL_BASELINE_R3_C2_C01_REG_DC_V1'[^\n]+?\)", submit)
if not match:
    raise RuntimeError('R3 contract allowlist missing')
old_assignment = re.search(r'    old = "@\(\'NORMAL_BASELINE_R3_C2_C01_REG_DC_V1\'.*?\)"', source)
if not old_assignment:
    raise RuntimeError('Registration template allowlist missing')
source = source[:old_assignment.start()] + '    old = ' + repr(match.group(0)) + source[old_assignment.end():]
namespace = {'__file__': str(template), '__name__': 'register_36h'}
exec(compile(source, str(template), 'exec'), namespace)
namespace['main']()
