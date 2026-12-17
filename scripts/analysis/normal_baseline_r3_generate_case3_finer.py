from collections import Counter,defaultdict
from pathlib import Path
import json, hashlib, os, sys, time
import numpy as np
import gmsh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
root=Path(__file__).resolve().parents[2]; out=root/'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild_finer/region_refined_mesh_review'; out.mkdir(parents=True,exist_ok=True)
sources={
'case1':('case1/method_c/PK_METHOD_C_CASE1_COARSE_PHYS.inp',.0035),
'case2':('case2/method_c/PK_METHOD_C_CASE2_COARSE_PHYS.inp',.0035),
'case3':('case3/method_c/PK_METHOD_C_CASE3_COARSE_PHYS.inp',.143),
'case5':('case5/method_c/PK_METHOD_C_CASE5_COARSE_PHYS.inp',.002),
'novel':('novel/method_c/PK_METHOD_C_NOVEL_COARSE_JOB1_PHYS.inp',.0035),
'complex1':('complex1/method_c/PK_METHOD_C_TWO_HOLE_COARSE_JOB1_PHYS.inp',.0035),
'complex2':('complex2/method_c/PK_METHOD_C_DOUBLE_NOTCH_COARSE_JOB1_PHYS.inp',.0035),
'complex3':('complex3/method_c/PK_METHOD_C_MIXED_LOAD_COARSE_JOB1_PHYS.inp',.0035)}
name=sys.argv[1]; rel,h=sources[name]; p=root/'models/computational_cost_analysis'/rel
nodes={}; edges=Counter(); mode=''
for line in p.open():
 s=line.strip()
 if not s or s.startswith('**'): continue
 if s.startswith('*'):
  u=s.upper(); mode='node' if u.startswith('*NODE') else ('element' if u.startswith('*ELEMENT') and ('CPE4' in u or 'CPE3' in u) else ''); continue
 a=[x.strip() for x in s.split(',') if x.strip()]
 if mode=='node' and len(a)>=3: nodes[int(a[0])]=(float(a[1]),float(a[2]))
 if mode=='element' and len(a)>=4:
  e=list(map(int,a[1:]));
  for x,y in zip(e,e[1:]+e[:1]): edges[tuple(sorted((x,y)))]+=1
boundary=[e for e,n in edges.items() if n==1]; adj=defaultdict(list)
for x,y in boundary: adj[x].append(y);adj[y].append(x)
assert all(len(v)==2 for v in adj.values()),'Nonmanifold boundary'
remaining={tuple(sorted(e)) for e in boundary}; loops=[]
while remaining:
 a,b=next(iter(remaining)); start=a; seq=[a]; prev=a; cur=b; remaining.remove(tuple(sorted((a,b))))
 while cur!=start:
  seq.append(cur); v=adj[cur]; nxt=v[0] if v[0]!=prev else v[1]; remaining.remove(tuple(sorted((cur,nxt))));prev,cur=cur,nxt
 loops.append(seq)
def area(seq):
 xy=np.array([nodes[n] for n in seq]); return .5*np.sum(xy[:,0]*np.roll(xy[:,1],-1)-np.roll(xy[:,0],-1)*xy[:,1])
loops.sort(key=lambda a:abs(area(a)),reverse=True)
gmsh.initialize(); gmsh.option.setNumber('General.Terminal',1); gmsh.model.add(name)
g=gmsh.model.geo; pts={n:g.addPoint(*nodes[n],0,h) for seq in loops for n in seq}; wires=[]
for i,seq in enumerate(loops):
 if (area(seq)>0)!=(i==0): seq=seq[::-1]
 ls=[g.addLine(pts[a],pts[b]) for a,b in zip(seq,seq[1:]+seq[:1])]; wires.append(g.addCurveLoop(ls))
g.addPlaneSurface(wires);g.synchronize()
regions={'case1':(.38,1.01,.35,.65,.02,.003),'case2':(.30,1.01,.35,.80,.02,.0028),'case3':(-1,66,39,79,2.0,.115),'case5':(-.01,1.01,.20,.80,.03,.002),'novel':(-.01,1.01,.40,1.01,.035,.0035),'complex1':(-.01,1.01,.40,1.01,.035,.0035),'complex2':(-.01,1.01,.40,1.01,.035,.0035),'complex3':(-.01,1.01,.40,1.01,.035,.0035)}
xmin,xmax,ymin,ymax,bg,h=regions[name]
f=gmsh.model.mesh.field.add('Box')
for key,val in [('VIn',h),('VOut',bg),('XMin',xmin),('XMax',xmax),('YMin',ymin),('YMax',ymax),('Thickness',4*h)]: gmsh.model.mesh.field.setNumber(f,key,val)
gmsh.model.mesh.field.setAsBackgroundMesh(f)
gmsh.option.setNumber('Mesh.MeshSizeFromPoints',0)
gmsh.option.setNumber('Mesh.MeshSizeFromCurvature',0)
gmsh.option.setNumber('Mesh.MeshSizeExtendFromBoundary',0)
gmsh.option.setNumber('Mesh.MeshSizeMin',h);gmsh.option.setNumber('Mesh.MeshSizeMax',bg);gmsh.option.setNumber('Mesh.MeshSizeFromCurvature',0);gmsh.option.setNumber('Mesh.MeshSizeExtendFromBoundary',0);gmsh.option.setNumber('Mesh.Algorithm',6);gmsh.option.setNumber('Mesh.MshFileVersion',2.2)
gmsh.model.mesh.generate(2)
ids,coords,_=gmsh.model.mesh.getNodes(); xy=np.asarray(coords).reshape(-1,3)[:,:2]; lookup=np.zeros(int(max(ids))+1,dtype=int);lookup[ids]=np.arange(len(ids))
types,tags,nds=gmsh.model.mesh.getElements(2); assert list(types)==[2],str(types)
tri=lookup[np.asarray(nds[0]).reshape(-1,3)]; coords3=xy[tri]; signed=np.cross(coords3[:,1]-coords3[:,0],coords3[:,2]-coords3[:,0]); area_mesh=float(np.sum(np.abs(signed))*.5)
quality=gmsh.model.mesh.getElementQualities(tags[0]); meshfile=out/(name+'_region.msh');gmsh.write(str(meshfile))
fig,axs=plt.subplots(1,2,figsize=(13,7),constrained_layout=True); segments=np.concatenate([coords3[:,[0,1]],coords3[:,[1,2]],coords3[:,[2,0]]]); xmin,ymin=xy.min(axis=0);xmax,ymax=xy.max(axis=0)
for ax in axs:
 ax.add_collection(LineCollection(segments,colors='#214965',linewidths=.15,rasterized=True));ax.set_aspect('equal');ax.set_xlabel('x (mm)');ax.set_ylabel('y (mm)');ax.set_facecolor('#fafcff')
axs[0].set_xlim(xmin,xmax);axs[0].set_ylim(ymin,ymax);axs[0].set_title('Broad fixed region; coarse outside')
axs[1].set_xlim(xmin,xmin+(xmax-xmin)*.25);axs[1].set_ylim(ymin,ymin+(ymax-ymin)*.25);axs[1].set_title('Detail: lower-left quarter')
fig.suptitle(name.upper()+' | broad fixed-region candidate\n'+format(len(tri),',')+' triangular elements; local target h = '+str(h)+' mm',fontsize=13)
fig.savefig(out/(name+'_mesh.png'),dpi=180);plt.close(fig)
source_area=abs(area(loops[0]))-sum(abs(area(s)) for s in loops[1:]);record={'case':name,'source':str(p),'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'target_h_mm':h,'nodes':len(xy),'triangles':len(tri),'boundary_loops':len(loops),'source_polygon_area':source_area,'mesh_area':area_mesh,'relative_area_difference':(area_mesh-source_area)/source_area,'min_signed_double_area':float(np.min(signed)),'min_sicn':float(min(quality)),'mesh_sha256':hashlib.sha256(meshfile.read_bytes()).hexdigest()};(out/(name+'_audit.json')).write_text(json.dumps(record,indent=2));gmsh.finalize();print(json.dumps(record),flush=True)
