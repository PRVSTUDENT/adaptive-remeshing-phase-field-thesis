# Read-only extraction from the completed ODB, with explicit increment identities.
from __future__ import print_function
import json
import sys
from odbAccess import openOdb

path = '/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/attempts/n2_solve_1427382.mmaster02/PK_C3_N3_EARLY_R1_INCR_U.odb'
odb = openOdb(path, readOnly=True)
if len(sys.argv) > 1 and sys.argv[-1] == 'historymeta':
    result = {}
    for step_name in ('Step-1-Hold','Step-2-Advance'):
        step=odb.steps[step_name]; regions={}
        for key in step.historyRegions.keys():
            region=step.historyRegions[key]
            regions[key]={name:[[float(t),float(v)] for t,v in region.historyOutputs[name].data] for name in region.historyOutputs.keys()}
        result[step_name]=regions
    odb.close()
    print('JSON_BEGIN'); print(json.dumps(result,separators=(',',':'))); print('JSON_END')
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[-1] in ('turn','worst'):
    result = {}
    requested = (47,48,49) if sys.argv[-1]=='turn' else (355,356)
    for frame in odb.steps['Step-2-Advance'].frames:
        if frame.incrementNumber not in requested: continue
        result[str(frame.incrementNumber)] = {field:[[int(v.nodeLabel),[float(x) for x in v.data]] for v in frame.fieldOutputs[field].values] for field in ('U','RF')}
    odb.close()
    print('JSON_BEGIN'); print(json.dumps(result,separators=(',',':'))); print('JSON_END')
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[-1] == 'hold':
    frame = next(f for f in odb.steps['Step-1-Hold'].frames if f.incrementNumber == 1)
    result = {}
    for field in ('U', 'RF'):
        result[field] = [[int(v.nodeLabel), [float(x) for x in v.data]] for v in frame.fieldOutputs[field].values]
    odb.close()
    print('JSON_BEGIN')
    print(json.dumps(result, separators=(',', ':')))
    print('JSON_END')
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[-1] == 'fields':
    blocks = {}
    for step_name, targets in (('Step-1-Hold', (1,)), ('Step-2-Advance', (11, 48, 60, 183, 450))):
        for frame in odb.steps[step_name].frames:
            if frame.incrementNumber not in targets:
                continue
            data = {}
            for name in ('SDV1', 'SDV2'):
                vals = frame.fieldOutputs[name].values
                data[name] = [[int(v.elementLabel), int(v.integrationPoint), float(v.data)] for v in vals]
            blocks[step_name + '_' + str(frame.incrementNumber)] = data
    odb.close()
    print('JSON_BEGIN')
    print(json.dumps(blocks, separators=(',', ':')))
    print('JSON_END')
    sys.exit(0)
result = {'odb': path, 'steps': {}}
for name in ('Step-1-Hold', 'Step-2-Advance'):
    step = odb.steps[name]
    rows = []
    for frame in step.frames:
        row = {'increment': int(frame.incrementNumber), 'frame_value': float(frame.frameValue)}
        for field in ('U', 'RF'):
            if field in frame.fieldOutputs:
                vals = [v for v in frame.fieldOutputs[field].values if v.nodeLabel == 999999]
                if len(vals) == 1:
                    row[field] = [float(x) for x in vals[0].data]
                else:
                    row[field + '_matches'] = len(vals)
        rows.append(row)
    result['steps'][name] = rows
odb.close()
print('JSON_BEGIN')
print(json.dumps(result, sort_keys=True))
print('JSON_END')
