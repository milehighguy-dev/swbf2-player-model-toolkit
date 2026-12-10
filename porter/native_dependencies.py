"""Preserve native resource data while loading custom skeletons before units."""
import struct
from .ucfb import fields


def property_hash(name):
    value = 2166136261
    for byte in name.lower().encode('ascii'):
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value


SKELETON_PROPERTIES = {property_hash(n) for n in ('SkeletonName', 'SkeletonLowRes', 'AnimationName')}


def unit_skeletons(tag, body):
    if tag != b'entc':
        return []
    result = []
    for key, value in fields(body):
        if key == b'PROP' and len(value) > 4 and struct.unpack_from('<I', value)[0] in SKELETON_PROPERTIES:
            words = value[4:].split(b'\0')[0].split()
            if words:
                result.append(words[0].lower())
    return result


def bank_indices(rows):
    result = {}
    for i, (tag, body) in enumerate(rows):
        if tag == b'zaf_':
            name = dict(fields(body))[b'NAME'].split(b'\0')[0].lower()
            result.setdefault(name, []).append(i)
    return result


def audit_skeleton_dependencies(rows, require_local=()):
    rows = list(rows)
    banks = bank_indices(rows)
    for name in require_local:
        key = name.encode('ascii') if isinstance(name, str) else name
        if key.lower() not in banks:
            raise ValueError('Missing local skeleton bank: ' + key.decode('ascii'))
    checked = []
    external = set()
    for i, (tag, body) in enumerate(rows):
        for name in unit_skeletons(tag, body):
            if name not in banks:
                external.add(name.decode('ascii'))
                continue
            if min(banks[name]) >= i:
                raise ValueError('Skeleton bank must load before its unit: ' + name.decode('ascii'))
            checked.append(name.decode('ascii'))
    return dict(validated=True, localReferences=len(checked), localBanks=sorted(set(checked)), externalBanks=sorted(external))


def order_skeleton_dependencies(rows):
    """Move only forward-referenced local banks; retain every payload/duplicate."""
    rows = list(rows)
    banks = bank_indices(rows)
    emitted = set()
    out = []
    for i, (tag, body) in enumerate(rows):
        for name in unit_skeletons(tag, body):
            for j in banks.get(name, []):
                if j not in emitted and j > i:
                    out.append(rows[j])
                    emitted.add(j)
        if i not in emitted:
            out.append((tag, body))
            emitted.add(i)
    audit_skeleton_dependencies(out)
    return out
