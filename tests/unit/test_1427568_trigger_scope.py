"""Frozen chronological trigger: Step-3 scope and newly connected elements."""
from scripts.validation import audit_1427568_dc_ext_r1_solve as audit


def test_trigger_ignores_pre_step3_and_quarantines_only_after_hit():
    states=[{'step':1,'inc':1},{'step':2,'inc':11},{'step':3,'inc':1},{'step':3,'inc':2}]
    metrics=[{'triggered':True},{'triggered':True},{'triggered':False},{'triggered':True}]
    part=audit.chronological_quarantine_partition(states,metrics)
    assert part['first_trigger_seq_index']==3
    assert part['predecessor_seq_index']==2
    assert part['quarantined_count']==0


def test_c2_requires_newly_connected_underresolved_element(monkeypatch):
    def marked(*args,**kwargs):
        return {'marked_elements':[], 'seed_core_elements_ge_05':[]}
    monkeypatch.setattr(audit,'evaluate_f1852_marking',marked)
    monkeypatch.setattr(audit.front,'connected_elem_front_set',lambda *a,**k: {'connected_elements':[1,2], 'tip_x_mm':1.,'tip_y_mm':0.})
    monkeypatch.setattr(audit,'element_area',lambda coords: 1.0)
    nodes={1:(0,0),2:(1,0),3:(0,1)}; elems={1:[1,2,3],2:[1,2,3]}; damage={1:.6,2:.6,3:.6}
    result=audit.evaluate_f1852_step_state(nodes,{},elems,elems,damage,{1,2},set(),1.)
    assert not result['C2_connected_front_under_resolved']
    result=audit.evaluate_f1852_step_state(nodes,{},elems,elems,damage,{1},set(),1.)
    assert result['C2_eids']==[2]
