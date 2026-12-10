"""Map activated receiver polygons to the causal donor mesh by geometric overlap."""
import json
from pathlib import Path
from shapely.geometry import Polygon
from shapely.strtree import STRtree
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v

ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); donor=v._load_donor_124_raw()
recv=dict(m['quads']); recv.update(m['tris'])
de=dict(donor['quads']); de.update(donor['tris'])
ids=list(de); polygons=[Polygon([donor['nodes'][n] for n in de[e]]) for e in ids]; tree=STRtree(polygons)
summary=json.loads((ev/'selected_fields_1427382_codex_summary_r1.json').read_text(encoding='utf-8'))
activated=summary['states']['Step-2-Advance_48']['activated_receiver_element_ids']
rows=[]
for eid in activated:
    poly=Polygon([m['nodes'][n] for n in recv[eid]])
    overlaps=[]
    for i in tree.query(poly):
        area=poly.intersection(polygons[int(i)]).area
        if area > poly.area*1e-8: overlaps.append({'donor_element':ids[int(i)],'area_fraction':area/poly.area})
    overlaps.sort(key=lambda x:x['area_fraction'],reverse=True)
    assert abs(sum(x['area_fraction'] for x in overlaps)-1)<1e-6, (eid,overlaps)
    rows.append({'receiver_element':eid,'donor_overlap':overlaps})
out={'donor':'1427313 Step 2 increment 124','receiver_activation_state':'1427382 Step 2 increment 48; activation occurred no later than 48','method':'polygon overlap; geometric ancestry, not a stored refinement-parent identity','elements':rows}
(ev/'halo_activation_geometric_lineage_1427382.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print('mapped',len(rows),'receiver elements; multi-parent overlaps',sum(len(r['donor_overlap'])>1 for r in rows))
