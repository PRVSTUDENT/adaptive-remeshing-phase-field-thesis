from pathlib import Path
from collections import Counter
import sys,json,hashlib
import numpy as np,gmsh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
root=Path(__file__).resolve().parents[2]; out=root/'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild_1155/region_refined_paired_mesh_review'; out.mkdir(parents=True,exist_ok=True);name=sys.argv[1];src=out.parent/'region_refined_mesh_review'/(name+'_region.msh')
gmsh.initialize();gmsh.option.setNumber('General.Terminal',0);gmsh.open(str(src));ids,xyz,_=gmsh.model.mesh.getNodes();xy=np.zeros((int(max(ids))+1,2));xy[ids]=np.asarray(xyz).reshape(-1,3)[:,:2];types,tags,nds=gmsh.model.mesh.getElements(2);assert list(types)==[2];tri=np.asarray(nds[0]).reshape(-1,3).astype(np.int64);gmsh.finalize()
N=len(tri); edges=np.concatenate((tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]));owner=np.tile(np.arange(N),3);edgekeys=np.sort(edges,axis=1);order=np.lexsort((edgekeys[:,1],edgekeys[:,0]));edgekeys=edgekeys[order];owner=owner[order];matches=np.all(edgekeys[:-1]==edgekeys[1:],axis=1);idx=np.flatnonzero(matches); i=owner[idx];j=owner[idx+1];shared=edgekeys[idx];op1=(tri[i].sum(axis=1)-shared.sum(axis=1));op2=(tri[j].sum(axis=1)-shared.sum(axis=1));q=np.column_stack((op1,shared[:,0],op2,shared[:,1]));p=xy[q];edge=np.roll(p,-1,axis=1)-p;cross=edge[:,:,0]*np.roll(edge,-1,axis=1)[:,:,1]-edge[:,:,1]*np.roll(edge,-1,axis=1)[:,:,0];flip=(cross.mean(axis=1)<0);q[flip]=q[flip][:,[0,3,2,1]];p=xy[q];edge=np.roll(p,-1,axis=1)-p;length=np.linalg.norm(edge,axis=2);cross=edge[:,:,0]*np.roll(edge,-1,axis=1)[:,:,1]-edge[:,:,1]*np.roll(edge,-1,axis=1)[:,:,0];cosq=cross/(length*np.roll(length,-1,axis=1));quality=cosq.min(axis=1);aspect=length.max(axis=1)/length.min(axis=1);valid=(quality>=.30)&(aspect<=4.0); ranking=np.flatnonzero(valid);ranking=ranking[np.argsort(quality[ranking])[::-1]];used=np.zeros(N,dtype=bool);pick=[]
for k in ranking:
 a,b=i[k],j[k]
 if not used[a] and not used[b]:used[a]=used[b]=True;pick.append(k)
quads=q[pick];left=tri[~used];origboundary=edgekeys[np.r_[True,~matches]&np.r_[~matches,True]]
def boundary(groups):
 a=np.concatenate([np.sort(np.concatenate([v[:,[k,(k+1)%v.shape[1]]] for k in range(v.shape[1])]),axis=1) for v in groups if len(v)]);o=np.lexsort((a[:,1],a[:,0]));a=a[o];m=np.all(a[:-1]==a[1:],axis=1);return a[np.r_[True,~m]&np.r_[~m,True]]
post=boundary([left,quads]);assert np.array_equal(origboundary,post),'Boundary changed'
mesh=out/(name+'_paired.msh')
with mesh.open('w') as f:
 f.write('$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$Nodes\n%d\n'%len(ids))
 for nid in sorted(ids):x,y=xy[nid];f.write('%d %.16g %.16g 0\n'%(nid,x,y))
 f.write('$EndNodes\n$Elements\n%d\n'%(len(left)+len(quads)));i=1
 for typ,arr in ((2,left),(3,quads)):
  for a in arr:f.write('%d %d 2 1 1 %s\n'%(i,typ,' '.join(map(str,a))));i+=1
 f.write('$EndElements\n')
segments=np.concatenate([xy[v[:,[k,(k+1)%v.shape[1]]]] for v in (left,quads) if len(v) for k in range(v.shape[1])]);fig,axes=plt.subplots(1,2,figsize=(13,7),constrained_layout=True)
for ax in axes:ax.add_collection(LineCollection(segments,colors='#204764',linewidths=.23,rasterized=True));ax.set_aspect('equal');ax.set_xlabel('x (mm)');ax.set_ylabel('y (mm)')
xx=xy[ids];xmin,ymin=xx.min(axis=0);xmax,ymax=xx.max(axis=0);axes[0].set_xlim(xmin,xmax);axes[0].set_ylim(ymin,ymax);axes[0].set_title('Broad fixed refinement region')
if name=='case3':axes[1].set_xlim(9,12);axes[1].set_ylim(68.5,71.5)
elif name=='case5':axes[1].set_xlim(.44,.49);axes[1].set_ylim(.42,.47)
elif name.startswith('complex') or name=='novel':axes[1].set_xlim(.32,.40);axes[1].set_ylim(.82,.90)
else:axes[1].set_xlim(.46,.54);axes[1].set_ylim(.46,.54)
axes[1].set_title('Fine mesh detail');fig.suptitle(name.upper()+' | fixed-region mixed mesh\n'+format(len(left)+len(quads),',')+' elements ('+format(len(quads),',')+' quads, '+format(len(left),',')+' triangles)');fig.savefig(out/(name+'_mesh.png'),dpi=180);plt.close(fig)
record={'case':name,'source':str(src),'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'mesh_sha256':hashlib.sha256(mesh.read_bytes()).hexdigest(),'elements':len(quads)+len(left),'quads':len(quads),'triangles':len(left),'original_triangles':N,'original_node_coordinates_unchanged':True,'boundary_edge_set_unchanged':True,'minimum_quad_corner_sine':float(quality[pick].min()) if pick else None,'maximum_quad_edge_ratio':float(aspect[pick].max()) if pick else None,'note':'Preliminary geometry-preserving pairing; UEL element compatibility and full quality/convergence checks remain unverified.'};(out/(name+'_audit.json')).write_text(json.dumps(record,indent=2));print(json.dumps(record))
