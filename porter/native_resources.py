"""Native resource identity and final model/skeleton pairing checks."""
from collections import Counter
from .ucfb import fields


def resource_identity(tag,body):
    data=dict(fields(body))
    # SKEL NAME is a list of bone names, usually starting with DummyRoot.
    # INFO contains the owning asset name. It must identify this resource.
    if tag==b'skel':value=data[b'INFO']
    elif tag==b'entc':value=data[b'TYPE']
    else:value=data.get(b'NAME',data.get(b'TYPE',data.get(b'INFO',b'')))
    return tag,value.split(b'\0')[0]


def audit_model_skeleton_pairs(rows,required_models=()):
    rows=list(rows)
    models=Counter(resource_identity(t,b)[1] for t,b in rows if t==b'modl')
    skeletons=Counter(resource_identity(t,b)[1] for t,b in rows if t==b'skel')
    for name,count in skeletons.items():
        if count!=1:raise ValueError('Duplicate skeleton resource: '+name.decode(errors='replace'))
    for name,count in models.items():
        if count!=1:raise ValueError('Duplicate model resource: '+name.decode(errors='replace'))
        if skeletons[name]!=1:raise ValueError('Model has no matching skeleton: '+name.decode(errors='replace'))
    for name in required_models:
        name=name.encode() if isinstance(name,str) else name
        if models[name]!=1 or skeletons[name]!=1:raise ValueError('Required model/skeleton pair is absent: '+name.decode(errors='replace'))
    return dict(validated=True,models=len(models),skeletons=len(skeletons),modelNames=sorted(n.decode() for n in models))
