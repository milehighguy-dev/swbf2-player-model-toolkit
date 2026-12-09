"""Strict, aligned UCFB framing; leave unfamiliar payloads opaque."""
import struct


def fields(data):
    offset = 0
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError('Truncated UCFB header')
        tag, size = struct.unpack_from('<4sI', data, offset)
        end = offset + 8 + size
        next_offset = (end + 3) & ~3
        if end > len(data) or next_offset > len(data):
            raise ValueError(f'Truncated {tag!r} chunk')
        yield tag, data[offset + 8:end]
        offset = next_offset


def chunk(tag, body):
    return tag + struct.pack('<I', len(body)) + body + b'\0' * (-len(body) % 4)


def unpack(data):
    items = list(fields(data))
    if len(items) != 1 or items[0][0] != b'ucfb':
        raise ValueError('Expected a single UCFB container')
    return items[0][1]


def resources(body, depth=0):
    if depth > 32:
        raise ValueError('Excessively nested level wrappers')
    for tag, value in fields(body):
        if tag == b'lvl_':
            if len(value) < 8 or struct.unpack_from('<I', value, 4)[0] != len(value) - 8:
                raise ValueError('Invalid nested level wrapper')
            yield from resources(value[8:], depth + 1)
        else:
            yield tag, value
