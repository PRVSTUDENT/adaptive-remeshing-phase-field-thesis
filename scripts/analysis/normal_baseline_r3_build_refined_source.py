import sys
from pathlib import Path
root=Path.cwd()
sys.path.insert(0,str(root/'scripts/cost_analysis'))
import build_all_area_refined_decks as b
c=next(dict(x) for x in b.CONFIGS if x['id']=='case2')
c['msh']=root/'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild/region_refined_paired_mesh_review/case2_paired.msh'
c['out_dir']=root/'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild/case2_source'
c['out_dir'].mkdir(parents=True,exist_ok=True)
c['expected_elements']=50024
b.build_deck(c)