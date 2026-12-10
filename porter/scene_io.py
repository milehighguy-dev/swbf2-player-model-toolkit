import copy
from mathutils import Matrix
from io_scene_swbf_msh.msh_scene_read import read_scene
from io_scene_swbf_msh.msh_scene_save import save_scene

def read(p):
    with p.open('rb') as f:
        sc = read_scene(f)
    for m in sc.models:
        used = sorted({w.bone for seg in m.geometry or [] for row in seg.weights or [] for w in row if w.weight > 0})
        if used:
            m.bone_map = [sc.models[i].name for i in used]
    return sc

def save(p, sc):
    out = copy.deepcopy(sc)
    for m in out.models:
        if not m.bone_map:
            continue
        for s in m.geometry or []:
            for row in s.weights or []:
                for w in row:
                    w.bone = m.bone_map.index(out.models[w.bone].name)
    with p.open('wb') as f:
        save_scene(f, out)
    return read(p)
