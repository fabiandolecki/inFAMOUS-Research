"""Recover state at selected RRC draw commands from captured FIFO writes."""
import struct
from collections import defaultdict

from a32_draw_states import FIELDS


def as_float(word):
    return struct.unpack('<f', struct.pack('<I', word))[0]


def draw_states(frame, wanted):
    commands = frame['commands']
    registers, constants, program = {}, {}, {}
    constant_base = program_base = None
    result = {}
    i = 0
    while i < len(commands) and len(result) < len(wanted):
        command = commands[i]
        header = command['command']
        method = header & 0xfffc
        count = (header >> 18) & 0x7ff
        if count > 1 and any(c['command'] for c in commands[i+1:i+count]):
            raise ValueError(f'Unexpected packet continuation at {i}')
        for j in range(count):
            register = method if header & 0x40000000 else method + 4*j
            value = commands[i+j]['argument']
            registers[register] = value
            if register == 0x1efc:
                constant_base = value
            elif register == 0x1e9c:
                program_base = value
        if 0x1f00 <= method < 0x1f80 and constant_base is not None:
            offset = (method - 0x1f00)//4
            for j in range(count):
                constants[constant_base*4+offset+j] = as_float(commands[i+j]['argument'])
        if 0xb80 <= method < 0xc00 and program_base is not None:
            offset = (method - 0xb80)//4
            for j in range(count):
                program[program_base*4+offset+j] = commands[i+j]['argument']
            if not header & 0x40000000:
                program_base += (offset + count)//4
        if i in wanted:
            result[i] = (registers.copy(), constants.copy(), program.copy())
        i += max(count, 1)
    return result


def state_summary(registers):
    return {name: registers.get(offset) for offset, name in FIELDS.items()}


def position_matrix(state):
    """Recognize position-only MUL/MAD/MAD/ADD chains in the vertex shader."""
    registers, constants, program = state
    start = registers.get(0x1ea0, 0)
    chains = {}
    for index in range(start, start + 512):
        words = [program.get(index*4+j) for j in range(4)]
        if None in words:
            break
        a, b, d, e = words
        opcode, input_slot, constant = (b >> 22) & 31, (b >> 8) & 15, (b >> 12) & 1023
        temp, destination = (a >> 15) & 63, (e >> 2) & 31
        sources = ((b & 255) << 9 | d >> 23, (d >> 6) & 0x1ffff, (d & 63) << 11 | e >> 21)
        if (a >> 10) & 7 == 7 and (e >> 13) & 15 == 15 and not e & 2:
            if input_slot == 0 and sources[0] in (0x00002, 0x05502, 0x0aa02) and sources[1] == 0x01b03:
                axis = (sources[0] >> 8) // 0x55
                if opcode == 2:
                    chains[temp] = {axis: constant}
                    continue
                if opcode == 4 and sources[2] & 0x1ff03 == 0x01b01:
                    prior = chains.get((sources[2] >> 2) & 63)
                    if prior and axis not in prior:
                        chains[temp] = {**prior, axis: constant}
                        continue
            if opcode == 3 and destination == 0 and a & (1 << 30) and sources[0] == 0x01b03 and sources[2] & 0x1ff03 == 0x01b01:
                prior = chains.get((sources[2] >> 2) & 63)
                if prior and set(prior) == {0, 1, 2}:
                    slots = [prior[j] for j in range(3)] + [constant]
                    try:
                        return slots, [[constants[slot*4+j] for j in range(4)] for slot in slots]
                    except KeyError:
                        return None
        chains.pop(temp, None)
        if e & 1:
            break
    return None


def clip_triangle(triangle):
    polygon = triangle
    for axis in range(3):
        for sign in (-1, 1):
            clipped = []
            for a, b in zip(polygon, polygon[1:] + polygon[:1]):
                first, second = a[3]+sign*a[axis], b[3]+sign*b[axis]
                if first >= 0:
                    clipped.append(a)
                if (first < 0) != (second < 0):
                    fraction = first/(first-second)
                    clipped.append(tuple(x+fraction*(y-x) for x, y in zip(a, b)))
            polygon = clipped
    return polygon


def project(points, triangles, matrix, registers):
    cols = list(zip(*matrix))
    clip_points = [tuple(sum(a*b for a, b in zip((*point, 1), col)) for col in cols)
                   for point in points]
    offset = [as_float(registers[key]) for key in (0xa20, 0xa24)]
    scale = [as_float(registers[key]) for key in (0xa30, 0xa34)]
    polygons = []
    for triangle in triangles:
        polygon = clip_triangle([clip_points[i] for i in triangle])
        if len(polygon) >= 3 and min(point[3] for point in polygon) > 0:
            polygons.append([(point[0]/point[3]*scale[0]+offset[0],
                              point[1]/point[3]*scale[1]+offset[1]) for point in polygon])
    return polygons


def bounds(polygons):
    points = [point for polygon in polygons for point in polygon]
    if points:
        x, y = zip(*points)
        return [round(v, 2) for v in (min(x), min(y), max(x), max(y))]
    return None
