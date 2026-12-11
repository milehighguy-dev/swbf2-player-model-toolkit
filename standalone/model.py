"""Source-neutral geometry in metres, right-handed Z-up authoring space."""
from dataclasses import dataclass,field
from pathlib import Path
import numpy as np

@dataclass
class Material:
 name:str
 texture:Path|None=None
 flags:int=0
 rendertype:int=0
 data:tuple=(0,0)
 specular_color:tuple=(0.,0.,0.)
 specular_power:float=50.
 texture1:Path|None=None
 texture2:Path|None=None
 texture3:Path|None=None
 effects:dict=field(default_factory=dict)

@dataclass
class Mesh:
 name:str
 positions:np.ndarray
 normals:np.ndarray
 uv:np.ndarray
 triangles:np.ndarray
 weights:list
 material:str
 lod:int=0
 hidden:bool=False

@dataclass
class Source:
 meshes:list[Mesh]
 materials:dict[str,Material]
 world:dict[str,np.ndarray]
 parents:dict[str,str|None]
 metadata:dict=field(default_factory=dict)

def normalized(v):
 v=np.asarray(v,dtype=float);n=np.linalg.norm(v,axis=-1,keepdims=True)
 return v/np.maximum(n,1e-15)

def transform(points,matrix):
 return np.asarray(points)@matrix[:3,:3].T+matrix[:3,3]

def normal_transform(normals,matrix):
 return normalized(np.asarray(normals)@np.linalg.inv(matrix[:3,:3]))

def matrix(q=(0,0,0,1),t=(0,0,0)):
 from scipy.spatial.transform import Rotation
 m=np.eye(4);m[:3,:3]=Rotation.from_quat(q).as_matrix();m[:3,3]=t;return m

def quantize(row,limit=3):
 row=sorted(((n,float(w)) for n,w in row.items() if w>1e-8),key=lambda p:(-p[1],p[0]))[:limit]
 if not row:raise ValueError('Unweighted source vertex')
 total=sum(w for n,w in row);q=[255*w/total for n,w in row];v=[int(x) for x in q]
 for i in sorted(range(len(v)),key=lambda i:(-(q[i]-v[i]),row[i][0]))[:255-sum(v)]:v[i]+=1
 return {n:x/255 for (n,w),x in zip(row,v) if x}
