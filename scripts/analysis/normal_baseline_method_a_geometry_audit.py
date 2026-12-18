"""Measure F1852 and Method C boundary polygon differences without remeshing."""
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader

# Reuse the previously applied boundary and point-to-segment algorithms without
# executing that script's fixed-path main program.
source=ROOT/'scripts/analysis/normal_baseline_r3_case3r_polygon_audit.py'
tree=ast.parse(source.read_text(encoding='utf-8'))
nodes=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom)) or
       isinstance(n,ast.FunctionDef) and n.name in ('boundary','coarse_read','max_point_segment_distance')]
ns={}
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source),'exec'),ns)
result={'model_used':'Codex GPT-6 (exact variant not exposed)', 'master_goal_status':'OPEN',
        'uel':'EXP_V5_R3 capacity-only from R2 plus authorized source hash anchors; parity passed', 'cases':{}}
for n in (1,2,3,5):
    old=ROOT/f'models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case{n}/PK_F1859_J2_C{n}.inp'
    ref=ROOT/f'models/computational_cost_analysis/case{n}/method_c/PK_METHOD_C_CASE{n}_COARSE_PHYS.inp'
    cn,ce=ns['coarse_read'](ref); m=reader.parse_case1_inp_mesh(old)
    an=m['nodes']; ae=list(m['quads'].values())+list(m['tris'].values())
    cb,cg,cl,cp=ns['boundary'](cn,ce); ab,ag,al,ap=ns['boundary'](an,ae)
    cs=[(cn[a],cn[b]) for a,b in cb]; ass=[(an[a],an[b]) for a,b in ab]
    d1=ns['max_point_segment_distance']((an[x] for x in ag),cs)
    d2=ns['max_point_segment_distance']((cn[x] for x in cg),ass)
    result['cases'][str(n)]={'reference_sha256':hashlib.sha256(ref.read_bytes()).hexdigest().upper(),
      'f1852_solve_sha256':hashlib.sha256(old.read_bytes()).hexdigest().upper(),
      'coarse_loops':cl,'adapted_loops':al,'coarse_perimeter_mm':cp,'adapted_perimeter_mm':ap,
      'adapted_vertices_to_coarse_segments_max_mm':d1,'coarse_vertices_to_adapted_segments_max_mm':d2,
      'status':'MATCH_1E-7' if cl==al and d1<=1e-7 and d2<=1e-7 else 'GEOMETRIC_DIFFERENCE'}
    print(n,result['cases'][str(n)],flush=True)
out=ROOT/'project_coordination/NORMAL_BASELINES_METHOD_A_GEOMETRY_AUDIT_20261218.json'
if out.exists(): raise RuntimeError('Refuse to overwrite')
out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
