"""Preserve GOH hand shapes while aligning their inverse binds to stock wrists.

The stock motions replace wrist rotations. Leaving the source palm in its
forearm's basis can fold a mixed-weight palm or turn a rigid hand backwards.
Correct the inverse bind, never scale/reshape the original hand vertices.
"""
import json
from pathlib import Path
from mathutils import Matrix,Vector
PROFILES=json.loads(Path(__file__).with_name('wrist_bind_profiles.json').read_text())

def correct(rest,profile):
    out={n:m.copy() for n,m in rest.items()}
    if profile not in PROFILES:return out
    for side in ['l','r']:
        hand=f'bone_{side}_hand';hp='hp_weapons' if side=='r' else 'hp_weapons_l'
        local=rest[hand].inverted()@rest[hp]
        rotation=Matrix(PROFILES[profile]['sides'][side]['rotation']).to_4x4()
        out[hand]=rest[hand]@rotation.inverted()
        out[hp]=out[hand]@local
    return out

def source_pivots(parts,source,inverse,profile):
    if profile not in PROFILES:return source,{}
    out={n:m.copy() for n,m in source.items()};report={}
    for side in ['l','r']:
        hand=inverse[f'bone_{side}_hand'];fore=inverse[f'bone_{side}_forearm'];points={}
        for ob in parts:
            rows=[{ob.vertex_groups[g.group].name:g.weight for g in v.groups} for v in ob.data.vertices]
            for edge in ob.data.edges:
                a,b=edge.vertices;wa=rows[a].get(hand,0);wb=rows[b].get(hand,0)
                if (wa>=.5)==(wb>=.5):continue
                if min(rows[i].get(hand,0)+rows[i].get(fore,0) for i in [a,b])<.9:continue
                p=ob.data.vertices[a].co.lerp(ob.data.vertices[b].co,(.5-wa)/(wb-wa));points[tuple(round(float(x),6) for x in p)]=p
        assert len(points)>=5,(profile,side,'No reliable wrist boundary')
        center=sum(points.values(),Vector())/len(points);old=source[hand].translation;assert (center-old).length<.16,(profile,side,'Unexpected wrist offset')
        out[hand].translation=center;report[side]=dict(originalPivot=list(old),wristBoundaryPivot=list(center),offsetMeters=(center-old).length,samples=len(points))
    return out,report

def clean_row(row,position,rest):
    """A palm follows its hand; the short wrist transition retains blending."""
    result=dict(row)
    for side in ['l','r']:
        hand=f'bone_{side}_hand';fore=f'bone_{side}_forearm';weight=result.get(hand,0);combined=weight+result.get(fore,0)
        if weight<.01 or combined<.95:continue
        a=rest[fore].translation;b=rest[hand].translation;axis=b-a;u=(position-a).dot(axis)/axis.length_squared
        if u<.9:continue
        t=max(0,min(1,(u-.9)/.1));t=t*t*(3-2*t)
        hand_weight=1.0 if weight>=.5 else max(weight,t)
        result={hand:hand_weight,fore:1-hand_weight};result={n:w for n,w in result.items() if w>1e-7}
    return result

def clean_parts(parts,rest,profile):
    if profile not in PROFILES:return 0
    changed=0
    for ob in parts:
        for v in ob.data.vertices:
            row={ob.vertex_groups[g.group].name:g.weight for g in v.groups};new=clean_row(row,v.co,rest)
            if new==row:continue
            changed+=1
            for g in ob.vertex_groups:g.remove([v.index])
            for n,w in new.items():(ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)).add([v.index],w,'REPLACE')
    return changed
