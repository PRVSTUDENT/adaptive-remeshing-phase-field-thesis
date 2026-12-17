import sys
from pathlib import Path
root=Path.cwd()
sys.path.insert(0,str(root/'scripts/analysis'))
import normal_baseline_r3_case3_boundary_builder as b
c=next(dict(x) for x in b.CONFIGS if x['id']=='case3')
c['msh']=root/'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild_116/region_refined_paired_mesh_review/case3_local_refined.msh'
c['out_dir']=root/'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild/case3_source'
c['out_dir'].mkdir(parents=True,exist_ok=True)
c['expected_elements']=220566
c['l0']=0.285
c['gc']=0.00228
b.build_deck(c)