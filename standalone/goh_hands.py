"""Select real GOH alternate hand surfaces; never pose or reshape a hand."""
import re
from .workflow import choose,question_id


MODES=('ask','source','open','closed')
POSES=('open','closed','point','kiss')


def hand_key(name):
    text=re.sub(r'([a-z])([A-Z])',r'\1_\2',name).lower()
    text=re.sub(r'(left|right)(hand|fist)',r'\1_\2',text)
    text=re.sub(r'(hand|fist)(left|right|open|closed|point|kiss)',r'\1_\2',text)
    text=re.sub(r'(open|closed|point|kiss)(hand)',r'\1_\2',text)
    tokens=[t for t in re.split(r'[^a-z0-9]+',text) if t]
    if not any(t in ('hand','hands','fist','fists') for t in tokens):return None
    index=next(i for i,t in enumerate(tokens) if t in ('hand','hands','fist','fists'))
    poseindex=next((i for i in (index-1,index+1) if 0<=i<len(tokens) and tokens[i] in POSES),None)
    state='closed' if tokens[index] in ('fist','fists') else tokens[poseindex] if poseindex is not None else 'open'
    side='left' if any(t in ('left','l') for t in tokens) else 'right' if any(t in ('right','r') for t in tokens) else 'both'
    # Retain the source's actor, mesh/part and LOD tokens. Only the alternate
    # surface tokens differ: hand_l/fist_l, l_hand/l_fist, handopen/handclosed.
    key=tuple('@hand' if t in ('hand','hands','fist','fists') else t for i,t in enumerate(tokens) if i!=poseindex)
    return key,side,state


def renderer_info(inventory,name,hierarchy):
    matches=[r for r in inventory.get('renderers',[]) if r.get('object')==name]
    if not matches:return {}
    def score(r):return sum(a==b for a,b in zip(r.get('hierarchy',[]),hierarchy))
    best=max(map(score,matches));matches=[r for r in matches if score(r)==best]
    if len(matches)>1 and any((r.get('effectiveActive'),r.get('enabled'))!=(matches[0].get('effectiveActive'),matches[0].get('enabled')) for r in matches):
        raise ValueError('Ambiguous extracted renderer metadata for '+name)
    return matches[0]


def parent_active(record,inventory):
    if record.get('parentVisible') is False:return False
    info=record['info']
    if info.get('active') is True and info.get('effectiveActive') is False:return False
    for name in info.get('hierarchy',[])[1:]:
        states={bool(o['active']) for o in inventory.get('objects',[]) if o.get('name')==name and o.get('file')==info.get('file') and 'active' in o}
        if states=={False}:return False
    return True


def source_active(record):
    info=record['info']
    if 'effectiveActive' in info and 'enabled' in info:return bool(info['effectiveActive'] and info['enabled'])
    return record.get('visible')


def select(records,inventory,mode='source',question=None,answers=None):
    if mode not in MODES:raise ValueError('GOH hands must be ask, source, open or closed')
    groups={}
    for r in records:
        key=hand_key(r['name'])
        if key is None or r.get('handEligible') is False or not parent_active(r,inventory):continue
        signature,side,state=key
        if side=='both':side=r.get('skinSide',side)
        # Do not pair alternatives in separate costumes or separate actors.
        group=groups.setdefault((tuple(r['hierarchy'][1:]),signature,side),dict(side=side,poses={}))
        group['poses'].setdefault(state,[]).append(r)
    overrides={};choices=[];ambiguous=[]
    for identity,g in sorted(groups.items(),key=lambda item:str(item[0])):
        if len(g['poses'])<2:continue
        if any(len(rs)!=1 for rs in g['poses'].values()):
            ambiguous.append([r['name'] for rs in g['poses'].values() for r in rs])
            if mode!='source':raise ValueError('More than one matching GOH hand surface: '+', '.join(ambiguous[-1]))
            continue
        pair={state:g['poses'][state][0] for state in POSES if state in g['poses']}
        active={state:source_active(r) for state,r in pair.items()}
        default=next((state for state in active if active[state] is True and all(value is False for other,value in active.items() if other!=state)),None)
        selected=mode;id=question_id('goh_hand_'+g['side'],identity)
        if mode=='ask':
            side='both hands' if g['side']=='both' else 'the '+g['side']+' hand'
            cache=answers if answers is not None else {}
            text='Choose a pose for '+side+'.'
            if default:text+=' The source default is '+pair[default]['name']+'.'
            options=[dict(value=state,label=r['name']) for state,r in pair.items()]
            if id not in cache:cache[id]=choose(question,id,text,options,default or next(iter(pair)))
            selected=cache[id]
        elif mode=='source':
            if default is None:raise ValueError('GOH hand alternatives were found, but their original enabled state is unavailable or ambiguous. Use --hands ask to choose a pose: '+next(iter(pair.values()))['name'])
            selected=default
        if selected not in pair:raise ValueError('No '+selected+' hand mesh is present for '+g['side']+'. Available poses: '+', '.join(pair)+'. Use --hands ask to choose one.')
        for state,r in pair.items():overrides[r['id']]=state==selected
        choices.append(dict(id=id,side=g['side'],available={state:r['name'] for state,r in pair.items()},sourceDefault=default,selected=selected,selectedMesh=pair[selected]['name'],decision='source' if mode=='source' else 'user',defaultEvidence='extracted renderer state' if default and all('effectiveActive' in r['info'] and 'enabled' in r['info'] for r in pair.values()) else 'FBX visibility' if default else None))
    return overrides,dict(mode=mode,choices=choices,ambiguousPairs=ambiguous,geometryChanged=False)
