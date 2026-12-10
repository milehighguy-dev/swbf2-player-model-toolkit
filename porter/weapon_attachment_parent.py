"""Preserve custom grip offsets while inheriting native stock hp_weapons tracks.

SoldierAnimatorClass enables translation animation on hp_weapons. Zephyr uses
that absolute clip translation, not custom bind + clip delta. Factor the bind
difference into one unanimated parent so stock motion can remain unchanged.
"""
from mathutils import Matrix
NAME='hp_grip_parent'

def ordered(parents):
 result=[];busy=set()
 def visit(n):
  if n in result:return
  assert n not in busy,'Skeleton parent cycle'
  busy.add(n);p=parents[n]
  if p in parents:visit(p)
  busy.remove(n);result.append(n)
 for n in parents:visit(n)
 return result

def wrap(rest,parents,reference):
 out={n:m.copy() for n,m in rest.items()};pp=dict(parents)
 if NAME in out:
  assert pp['hp_weapons']==NAME
  return out,pp
 hp='hp_weapons';parent=pp[hp];assert parent in out and parent in reference
 nativeLocal=reference[parent].inverted()@reference[hp]
 desiredLocal=out[parent].inverted()@out[hp]
 offset=desiredLocal@nativeLocal.inverted()
 out[NAME]=out[parent]@offset;pp[NAME]=parent;pp[hp]=NAME
 # The original bind and every deforming bone remain exactly as supplied.
 assert max(abs(a-b) for x,y in zip(out[NAME]@nativeLocal,out[hp]) for a,b in zip(x,y))<1e-5
 return out,pp
