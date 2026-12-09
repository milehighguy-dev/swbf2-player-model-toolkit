"""Adapted from the project's native CPU/GPU skin and surface validators."""
import bpy,sys,json,struct,collections
from pathlib import Path
from mathutils import Matrix
from mathutils.kdtree import KDTree
W=Path(__file__).resolve().parent;R=W.parent;sys.path[:0]=[str(R),str(W)]
from settings import current
CFG=current();CFG.add_dependencies()
from io_scene_swbf_msh.msh_scene_read import read_scene
from ucfb import fields,resources,unpack
S=CFG.output;rs=list(resources(unpack((S/'compiled/models.lvl').read_bytes())));names={};reports={}
for tag,b in rs:
 if tag==b'skel':
  f=dict(fields(b));name=f[b'INFO'].split(b'\0')[0].decode();names[name]=f[b'NAME'].rstrip(b'\0').decode().split('\0')
for modelname in [CFG.prefix+'_inf_'+k+suffix for k in [i['key'] for i in CFG.roster()] for suffix in ['', '_low1']]:
 with (S/'msh'/f'{modelname}.msh').open('rb') as f:source=read_scene(f)
 vertices=[];sourcew=[]
 for m in source.models:
  if m.model_type.name!='SKIN' or m.hidden:continue
  for seg in m.geometry:
   for p,ws in zip(seg.positions,seg.weights):vertices.append(p);sourcew.append({source.models[w.bone].name:w.weight for w in ws if w.weight>1e-7})
 kd=KDTree(len(vertices))
 for i,p in enumerate(vertices):kd.insert(p,i)
 kd.balance();worstcpu=0;worstgpu=0;count=0;blended=0;influence=collections.Counter();seamweights=collections.defaultdict(set)
 for tag,body in rs:
  if tag!=b'modl':continue
  fs=list(fields(body))
  if dict(fs).get(b'NAME',b'').rstrip(b'\0').decode()!=modelname:continue
  for tag,body in fs:
   if tag!=b'segm':continue
   chunks=list(fields(body));bm=dict(chunks)[b'BMAP'];palette=list(bm[4:]);vbufs=[b for t,b in chunks if t==b'VBUF'];full=next(v for v in vbufs if not struct.unpack_from('<III',v)[2]&0x1000);packed=next(v for v in vbufs if struct.unpack_from('<III',v)[2]&0x1000)
   n,stride,flags=struct.unpack_from('<III',full);gn,gs,gf=struct.unpack_from('<III',packed);assert n==gn and flags&8 and gf&8
   for i in range(n):
    at=12+i*stride;p=struct.unpack_from('<3f',full,at);_,index,distance=kd.find(p);assert distance<.00003,(modelname,p,distance)
    # The GPU indices use D3DCOLOR R/G/B order, not little-endian byte order.
    a,b=struct.unpack_from('<2f',full,at+12);word=struct.unpack_from('<I',full,at+20)[0];idx=[(word>>16)&255,(word>>8)&255,word&255];weights=[a,b,1-a-b]
    ga=12+i*gs;word=struct.unpack_from('<I',packed,ga+8)[0];a=((word>>16)&255)/255;b=((word>>8)&255)/255;gweights=[a,b,1-a-b];word=struct.unpack_from('<I',packed,ga+12)[0];gidx=[(word>>16)&255,(word>>8)&255,word&255]
    skin=dict(chunks)[b'SKIN'];sn,si=struct.unpack_from('<II',skin);assert sn==n and si==3
    record=skin[8+i*5:13+i*5]
    for j,w in enumerate(gweights):
     if w>.00001:assert record[j+2]==gidx[j],(modelname,i,list(record),gidx,gweights)
    assert abs(record[0]/255-gweights[0])<1e-6 and abs(record[1]/255-gweights[1])<1e-6
    def named(indices,weights):
     out=collections.defaultdict(float)
     for j,w in zip(indices,weights):
      assert j<len(palette),(modelname,j,len(palette))
      out[names[modelname][palette[j]]]+=w
     return out
    cpu=named(idx,weights);gpu=named(gidx,gweights)
    # Separate anatomical mesh parts can have coincident vertices with different
    # valid influences. Match among all positions inside native float tolerance.
    candidates=[candidate for _,candidate,d in kd.find_range(p,.00003)]
    index=min(candidates,key=lambda candidate:sum(abs(cpu[k]-sourcew[candidate].get(k,0)) for k in cpu.keys()|sourcew[candidate].keys()))
    want=sourcew[index];keys=cpu.keys()|want.keys()|gpu.keys()
    seamweights[index].add(tuple(sorted((k,round(v*255)) for k,v in gpu.items() if v>.00001)))
    ce=sum(abs(cpu[k]-want.get(k,0)) for k in keys);ge=sum(abs(gpu[k]-want.get(k,0)) for k in keys);worstcpu=max(worstcpu,ce);worstgpu=max(worstgpu,ge)
    assert ce<.00005,(modelname,p,want,dict(cpu),ce)
    assert ge<4/255+.00001,(modelname,p,want,dict(gpu),ge)
    number=sum(w>.00001 for w in want.values());influence[number]+=1;blended+=number>1;count+=1
 assert count>0
 mismatches={i:list(v) for i,v in seamweights.items() if len(v)>1};assert not mismatches,(modelname,'GPU weights differ across duplicated seam vertices',list(mismatches.items())[:5])
 reports[modelname]={'nativeVerticesChecked':count,'blendedVertices':blended,'influences':dict(influence),'maximumCpuWeightError':worstcpu,'maximumGpuWeightError':worstgpu,'weightedCpuAndGpuBuffers':True,'gpuSeamWeightDisagreements':len(mismatches)}
(S/'native_blended_skin_validation.json').write_text(json.dumps(reports,indent=2));print('NATIVE_BLENDED_SKIN_VALIDATED',reports,flush=True)
