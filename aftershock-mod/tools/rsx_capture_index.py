"""Index observed RPCS3 little-endian RRC v6 maps and replay references.

Layout comes from installed revision 0ca5eb0e: rsx_replay.h, rsx_serde.hpp,
serialization.hpp. The register-state tail is retained but not decoded.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
from world_census import ROOT


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, count):
        if count < 0 or self.pos + count > len(self.data):
            raise ValueError('Truncated capture')
        start = self.pos
        self.pos += count
        return self.data[start:self.pos]

    def unpack(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))

    def vle(self):
        value = 0
        for shift in range(0, 28, 7):
            byte = self.take(1)[0]
            value |= (byte & 127) << shift
            if not byte & 128:
                return value
        raise ValueError('Unsupported/invalid container length')


def index_capture(data):
    r = Reader(data)
    if r.take(12) != b'RRC\0\x06\0\0\0\x01\0\0\0':
        raise ValueError('Unsupported RRC version/endian header')
    tile_ids = set()
    tile_count = r.vle()
    for _ in range(tile_count):
        r.take(15*16 + 8*24)
        tile_ids.add(r.unpack('<Q')[0])
    blocks = {}
    for _ in range(r.vle()):
        offset, location, data_state = r.unpack('<IIQ')
        key = r.unpack('<Q')[0]
        if key in blocks:
            raise ValueError('Duplicate block ID')
        blocks[key] = dict(offset=offset, location=location, data_state=data_state)
    payloads = {}
    for _ in range(r.vle()):
        size = r.vle()
        offset = r.pos
        r.take(size)
        key = r.unpack('<Q')[0]
        if key in payloads:
            raise ValueError('Duplicate payload ID')
        payloads[key] = dict(capture_offset=offset, bytes=size,
                             sha256=hashlib.sha256(memoryview(data)[offset:offset+size]).hexdigest())
    display_ids = set()
    for _ in range(r.vle()):
        r.take(8*16+4)
        display_ids.add(r.unpack('<Q')[0])
    commands = []
    for i in range(r.vle()):
        command, argument = r.unpack('<II')
        refs = [r.unpack('<Q')[0] for _ in range(r.vle())]
        tile, display = r.unpack('<QQ')
        if any(key not in blocks for key in refs):
            raise ValueError('Command references unknown memory block')
        if tile and tile not in tile_ids:
            raise ValueError('Unknown tile reference')
        if display and display not in display_ids:
            raise ValueError(f'Unknown display reference {display:#x} at command {i}; known {display_ids}; offset {r.pos}')
        commands.append(dict(index=i, command=command, argument=argument, memory_refs=refs))
    if any(block['data_state'] not in payloads for block in blocks.values()):
        raise ValueError('Memory block references unknown payload')
    if not 0 < len(data)-r.pos < 1024*1024:
        raise ValueError('Unexpected undecoded register-state tail size')
    return dict(tiles=tile_count, memory_blocks=blocks, payloads=payloads, commands=commands,
                register_tail_offset=r.pos, register_tail_bytes=len(data)-r.pos,
                replay_references_validated=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('capture', type=Path)
    ap.add_argument('--matches', type=Path, default=ROOT/'reports/v0.3.1/capture-matches.json')
    args = ap.parse_args()
    with gzip.open(args.capture, 'rb') as stream:
        data = stream.read(512*1024*1024+1)
    if len(data) > 512*1024*1024:
        raise ValueError('Capture too large')
    result = index_capture(data)
    matches = json.loads(args.matches.read_text())
    if matches['capture_sha256'] != hashlib.sha256(args.capture.read_bytes()).hexdigest():
        raise ValueError('Match report belongs to a different capture')
    linked = []
    commands_by_block = {}
    for command in result['commands']:
        for key in command['memory_refs']:
            commands_by_block.setdefault(key, []).append(command['index'])
    for match in matches['matches']:
        for key, payload in result['payloads'].items():
            delta = match['capture_offset']-payload['capture_offset']
            if 0 <= delta <= payload['bytes']-match['bytes']:
                blocks = {k: b for k, b in result['memory_blocks'].items() if b['data_state'] == key}
                refs = sorted({i for key in blocks for i in commands_by_block.get(key, [])})
                linked.append(dict(**match, payload_id=key, payload_relative_offset=delta,
                                   guest_blocks=[dict(block_id=k, guest_offset=b['offset']+delta,
                                                      location=b['location']) for k, b in blocks.items()],
                                   replay_command_references=refs))
    result['matches'] = linked
    result['capture_sha256'] = matches['capture_sha256']
    result['interpretation'] = 'Validated capture maps/replay references; visibility and per-building draw ownership remain unverified'
    out = ROOT/'reports/v0.3.1/rsx-capture-index.json'
    out.write_text(json.dumps(result, indent=2))
    print(json.dumps(dict(memory_blocks=len(result['memory_blocks']), payloads=len(result['payloads']),
                          commands=len(result['commands']), linked_matches=len(linked),
                          reference_validation=True, register_tail_bytes=result['register_tail_bytes']), indent=2))


if __name__ == '__main__':
    main()
