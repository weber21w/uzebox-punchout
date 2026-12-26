#!/usr/bin/env python3
"""Execute the experimental 85-byte framebuffer raster on AVR instructions.

Uses the unchanged shipped mixer/HSYNC and a completed-transfer SPI model.
Compares every output timestamp with the existing six-clock scene renderer.
This is a renderer component test, not a playable or allocated game image.
"""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import tool
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'default/training-runtime'


@lru_cache(maxsize=2)
def linked(folder):
    return load(folder / 'raster.elf')


class TimedSPI:
    """SPI receive buffer changes only after the 16-clock transfer completes."""
    def __init__(self, image, mem):
        self.image = image
        self.mem = mem
        self.port = mem[0x22]
        self.pending = None
        self.incoming = 0
        self.phase = 0
        self.address = 0
        self.reads = []
        self.last_write = None
        self.minimum_write_gap = 999999
        self.minimum_read_gap = 999999

    def advance(self, cycle):
        if self.pending is not None and cycle >= self.pending[0]:
            self.incoming = self.pending[1]
            self.pending = None

    def read(self, at, cycle):
        self.advance(cycle)
        if at == 0x4d:
            return (self.mem[at] & 0x7f) | (0x80 if self.pending is None else 0)
        if at != 0x4e:
            return self.mem[at]
        assert self.pending is None, ('SPDR read before receive complete', cycle, self.pending)
        assert self.last_write is not None
        self.minimum_read_gap = min(self.minimum_read_gap, cycle - self.last_write)
        return self.incoming

    def write(self, at, value, cycle):
        self.advance(cycle)
        if at == 0x22:
            assert (value & ~16) == (self.port & ~16)
            if value & 16:
                assert self.pending is None, ('CS raised during transfer', cycle)
                self.phase = 0
            self.port = value
        if at != 0x4e:
            return
        assert not self.port & 16
        assert self.pending is None, ('SPI write collision', cycle, self.pending)
        if self.last_write is not None:
            self.minimum_write_gap = min(self.minimum_write_gap, cycle - self.last_write)
        self.last_write = cycle
        reply = 0
        if self.phase == 0:
            assert value == 3, ('Read-only raster issued a write', value)
            self.phase = 1
        elif self.phase == 1:
            assert value < 2
            self.address = value << 16
            self.phase = 2
        elif self.phase == 2:
            self.address |= value << 8
            self.phase = 3
        elif self.phase == 3:
            self.address |= value
            self.phase = 4
        else:
            assert 0 <= self.address < len(self.image)
            reply = self.image[self.address]
            self.reads.append(self.address)
            self.address = (self.address + 1) & (len(self.image) - 1)
        self.pending = cycle + 16, reply


def build(out,colors_at=0x400):
    assert 0x100<=colors_at<=4352-32 and colors_at&255<=224
    _, shipping = load(NATIVE / 'Playable.elf')
    sound = (ROOT / 'kernel/uzeboxSoundEngineCore.s').read_text()
    begin = sound.index('.macro WAIT ')
    wait = sound[begin:sound.index('.endm', begin) + len('.endm')]
    kernel = (ROOT / 'kernel/uzeboxVideoEngineCore.s').read_text()
    hsync = kernel[kernel.index('hsync_pulse:'):kernel.index('.section .text.GetVsyncFlag')]
    flags = ['-mmcu=atmega644', '-DF_CPU=28636360UL', '-DVIDEO_MODE=0',
             '-DVIDEO_MODE_PATH=PlayableMode', '-DSOUND_MIXER=3',
             '-DAUDIO_OUT_HSYNC_CYCLES=175', '-DAUDIO_OUT_VSYNC_CYCLES=66',
             '-DINTRO_LOGO=0', '-DUART=0', '-DPO_PACKET_COLORS='+hex(colors_at)]
    params = dict(po_packet_front=0x800700, po_packet_bank=0x800702,
                  po_packet_rows=0x800703, po_packet_mode=0x800704)
    symbols = dict(shipping, **params)
    for variant in ('reference', 'packet'):
        folder = out / variant
        mode = folder / 'PlayableMode'
        mode.mkdir(parents=True, exist_ok=True)
        for name in ('videoMode.h', 'videoMode.def.h', 'mac_rows.inc', 'packed_pixels.inc'):
            (mode / name).write_bytes((NATIVE / 'PlayableMode' / name).read_bytes())
        (folder / '2a03_inline.s').write_bytes((NATIVE / '2a03_inline.s').read_bytes())
        source = '#include <avr/io.h>\n#include <defines.h>\n' + wait
        source += '\n#include "2a03_inline.s"\n.text\n' + hsync
        if variant == 'reference':
            source += (NATIVE / 'PlayableMode/videoMode.s').read_text()
            entry = 'sub_video_realtime'
        else:
            source += (ROOT / 'src/native_packet_raster.inc').read_text()
            entry = 'po_packet_raster'
        (folder / 'raster.S').write_text(source)
        subprocess.run([tool('avr-gcc'), *flags, '-I' + str(folder), '-I' + str(ROOT / 'kernel'),
                        '-c', str(folder / 'raster.S'), '-o', str(folder / 'raster.o')], check=True)
        undefined = subprocess.check_output([tool('avr-nm'), '-u', str(folder / 'raster.o')], text=True)
        defines = []
        for line in undefined.splitlines():
            name = line.split()[-1]
            assert name in symbols, name
            defines.append('-Wl,--defsym=' + name + '=' + hex(symbols[name]))
        subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', *defines,
                        '-Wl,--gc-sections,--undefined=' + entry,
                        str(folder / 'raster.o'), '-o', str(folder / 'raster.elf')], check=True)
        subprocess.run([tool('avr-objcopy'), '-O', 'binary', '-R', '.eeprom',
                        str(folder / 'raster.elf'), str(folder / 'raster.bin')], check=True)


def execute(folder, packets, palette, colors, mode, blue, audio_state, base, reference=False):
    program, symbols = linked(folder)
    mem = bytearray(65536)
    def put(name, value, size=1):
        at = symbols[name] & 65535
        mem[at:at + size] = value.to_bytes(size, 'little')
    count = len(packets)
    for name, value in audio_state.items():
        if name in symbols:
            put(name, value)
    put('po_epoch', 77)
    put('sync_pulse', 250)
    mem[0x22] = 0xb5
    mem[0x25] = 1
    mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
    mem[0x100:0x400] = bytes(palette)
    local_at = symbols.get('po_packet_colors',0x400) & 65535
    mem[local_at:local_at+32] = bytes(colors)
    image = bytearray(131072)
    if reference:
        put('po_enabled', 1)
        put('po_scene', 1)
        put('po_scene_palette', 1)
        put('render_lines_count', count)
        entry = 'sub_video_realtime'
    else:
        put('po_blue', blue)
        put('po_packet_rows', count)
        put('po_packet_front', base & 65535, 2)
        put('po_packet_bank', base >> 16)
        put('po_packet_mode', mode * 16)
        raw = b''.join(packets)
        assert len(raw) == count * 85 and base + len(raw) <= len(image)
        image[base:base + len(raw)] = raw
        entry = 'po_packet_raster'
    before = bytes(mem)
    bus = TimedSPI(image, mem)
    video, sync, audio, watermarks = [], [], [], []
    def write(at, value, cycle):
        bus.write(at, value, cycle)
        if at == 0x28:
            video.append((cycle, value))
        if at == 0x25:
            sync.append((cycle, value & 1))
    def instruction(pc, cycle, registers, memory):
        op, args, _, _ = program[pc]
        if op == 'sts' and int(args[0], 0) == 0xb3:
            audio.append((cycle + 2, registers[int(args[1][1:])]))
        watermarks.append(memory[0x5d] | memory[0x5e] << 8)
    result = run(program, symbols[entry], mem, 0, 0, 0, 0,
                 registers={i:0 for i in range(32)}, preserved_registers=(),
                 io_read=bus.read, io_write=write, instruction_hook=instruction,
                 hardware_stack=True, max_steps=count * 2000 + 20000)
    origin = sync[0][0]
    video = [(clock - origin, value) for clock, value in video]
    sync = [(clock - origin, value) for clock, value in sync]
    audio = [(clock - origin, value) for clock, value in audio]
    assert (mem[0x5d] | mem[0x5e] << 8) == 4351
    assert mem[symbols['po_epoch'] & 65535] == 78
    if not reference:
        assert bus.reads == list(range(base, base + count * 85)), ('Unexpected SPI reads', len(bus.reads))
        assert bytes(image[base:base + count * 85]) == b''.join(packets)
        allowed = {0x22, 0x25, 0x28, 0x4e, 0x5d, 0x5e, 0xb3,
                   symbols['sync_pulse'] & 65535, symbols['po_epoch'] & 65535}
        allowed.update(range(min(watermarks) + 1, 4352))
        allowed.update(address & 65535 for name, address in symbols.items() if name.startswith('Apu'))
        allowed.add((symbols['ApuNoiseLfsr'] + 1) & 65535)
        allowed.update(symbols[name] & 65535 for name in ('po_pcm_read', 'po_pcm_div') if name in symbols)
        allowed.update(256 * page + slot for page in (1, 2, 3) for slot in (240, 241))
        unexpected = [hex(i) for i in range(len(mem)) if i not in allowed and mem[i] != before[i]]
        assert not unexpected, ('Unexpected SRAM mutation', unexpected[:16])
    return dict(video=video, sync=sync, audio=audio, cycles=result[1],
                stack=4351 - min(watermarks), read_gap=bus.minimum_read_gap,
                write_gap=bus.minimum_write_gap)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--source', type=Path, help='Bound sparse-palette row probe')
    p.add_argument('--modes', type=int, choices=(0, 1), nargs='+', default=[0, 1])
    p.add_argument('--colors-at', type=lambda x:int(x,0), default=0x400)
    p.add_argument('--smoke', action='store_true')
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output / 'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    build(a.output,a.colors_at)
    rng = random.Random(0x4694702)
    _, shipping = load(NATIVE / 'Playable.elf')
    state = {n:rng.randrange(256) for n in shipping if n.startswith('Apu')}
    colors = bytes(rng.randrange(256) for _ in range(32))
    blue = colors[0]
    palette = bytearray(rng.randrange(256) for _ in range(768))
    packets, expected = [], []
    for row in range(3 if a.smoke else 192):
        phase = row % 3
        keys = [rng.randrange(4096), rng.randrange(4096)]
        codes = bytes(rng.choice((rng.randrange(240), 240, 241)) for _ in range(80))
        packets.append(bytes((phase,)) + b''.join(k.to_bytes(2, 'little') for k in keys) + codes)
        local = [list(palette[c + 256 * i] for i in range(3)) for c in range(256)]
        for index, key in enumerate(keys):
            local[240 + index] = [colors[(key >> (4 * k)) & 15] for k in range(3)]
        expected.extend(([blue] * phase + [color for c in codes for color in local[c]])[:240] + [0])
    reference = execute(a.output / 'reference', packets, palette, colors, 0, blue, state, 0, True)
    actual = execute(a.output / 'packet', packets, palette, colors, 0, blue, state, 0xff00)
    assert [c for c, _ in actual['video']] == [c for c, _ in reference['video']], ('Pixel timestamps', actual['video'][:4], reference['video'][:4], actual['video'][238:244], reference['video'][238:244])
    assert [v for _, v in actual['video']] == expected, 'Pixel values'
    assert actual['sync'] == reference['sync'], ('Sync', actual['sync'][:8], reference['sync'][:8])
    assert actual['audio'] == reference['audio'], 'Audio'
    print('PASS synthetic', len(packets), 'rows', {k:actual[k] for k in ('stack','read_gap','write_gap')}, flush=True)
    bindings = {}
    def bind(path):
        raw = path.read_bytes()
        bindings[str(path.resolve())] = hashlib.sha256(raw).hexdigest()
        return raw
    for path in (Path(__file__), ROOT / 'src/native_packet_raster.inc',
                 ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/avr_tools.py',
                 ROOT / 'kernel/uzeboxVideoEngineCore.s', ROOT / 'kernel/uzeboxSoundEngineCore.s',
                 NATIVE / 'Playable.elf', NATIVE / '2a03_inline.s',
                 NATIVE / 'PlayableMode/videoMode.s', NATIVE / 'PlayableMode/packed_pixels.inc',
                 NATIVE / 'PlayableMode/mac_rows.inc'):
        bind(path)
    for variant in ('packet', 'reference'):
        for name in ('raster.S', 'raster.elf', 'raster.bin'):
            bind(a.output / variant / name)
    cases = []
    reference_cache = {len(packets):reference}
    if a.source and not a.smoke:
        source = json.loads(bind(a.source / 'validation.json'))
        assert source['passed'] and source['all_input_rows_roundtripped']
        for path, digest in source['source_bindings'].items():
            assert hashlib.sha256(bind(Path(path))).hexdigest() == digest, path
        for case in source['cases']:
            match = case['match']
            raw = bind(a.source / f'rows-{match:02}.bin')
            semantic = json.loads(bind(a.source / f'palette-{match:02}.json'))
            colors_pair = [tuple(color) for color in semantic['colors']]
            paired_paths = [Path(path) for path in source['source_bindings']
                            if Path(path).name == f'paired-rows-{match:02}.bin']
            assert len(paired_paths) == 1
            body = bind(paired_paths[0])
            rows = [body[i:i+448] for i in range(0, len(body), 448)]
            assert len(rows) == case['rows']
            # Eight guard pixels on each side always use semantic ring blue.
            blue_pair = tuple(semantic['fixed_triplets'][0][0])
            blue_id = colors_pair.index(blue_pair)
            blank_key = sum(blue_id << (4*k) for k in range(3))
            fixed = []
            at = 0
            for _ in rows:
                header = raw[at]
                count, phase = header >> 2, header & 3
                assert count <= 2 and phase < 3
                key_bytes = raw[at+1:at+1+count*2]
                codes = raw[at+1+count*2:at+81+count*2]
                assert len(codes) == 80
                assert all(c < len(semantic['fixed_triplets']) or 240 <= c < 240+count for c in codes)
                fixed.append(bytes((header,)) + key_bytes + blank_key.to_bytes(2, 'little')*(2-count) + codes)
                at += 81 + count*2
            assert at == len(raw)
            local = bytes(c[0] for c in colors_pair).ljust(16, bytes((blue_pair[0],)))
            local += bytes(c[1] for c in colors_pair).ljust(16, bytes((blue_pair[1],)))
            for mode in a.modes:
                palette = bytearray((blue_pair[mode],)) * 768
                for code, triple in enumerate(semantic['fixed_triplets']):
                    for k in range(3):
                        palette[k*256 + code] = triple[k][mode]
                fields = 0
                for start in range(0, len(rows), 192):
                    block = fixed[start:start+192]
                    count = len(block)
                    if count not in reference_cache:
                        reference_cache[count] = execute(a.output/'reference', block, palette, local, mode,
                                                         blue_pair[mode], state, 0, True)
                    result = execute(a.output/'packet', block, palette, local, mode, blue_pair[mode],
                                     state, (0, 0xff00, 0x1c000)[fields % 3])
                    oracle = reference_cache[count]
                    assert [clock for clock, _ in result['video']] == [clock for clock, _ in oracle['video']]
                    assert result['sync'] == oracle['sync'] and result['audio'] == oracle['audio']
                    expected = []
                    for row in rows[start:start+192]:
                        expected.extend(bytes((blue_pair[mode],))*8 + row[mode*224:(mode+1)*224] + bytes((blue_pair[mode],))*8 + bytes((0,)))
                    assert [value for _, value in result['video']] == expected, (match, mode, start, 'Original captured pixels')
                    actual['stack'] = max(actual['stack'], result['stack'])
                    actual['read_gap'] = min(actual['read_gap'], result['read_gap'])
                    actual['write_gap'] = min(actual['write_gap'], result['write_gap'])
                    fields += 1
                item = dict(match=match, tired=bool(mode), rows=len(rows), raster_calls=fields,
                            captured_pixels_exact=True, pixel_sync_audio_timing_exact=True)
                cases.append(item)
                print('PASS corpus', item, flush=True)
    _, symbols = linked(a.output/'packet')
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
                  timed_SPI=True, pixel_sync_audio_timing_exact=True, synthetic_rows=len(packets),
                  physical_AVR_stack=True, maximum_stack_bytes=actual['stack'],
                  minimum_SPI_read_gap=actual['read_gap'], minimum_SPI_write_gap=actual['write_gap'],
                  renderer_text_bytes=symbols['po_packet_raster_end']-symbols['po_packet_raster'],
                  complete_framebuffer_allocation_verified=False, whole_bout_pacing_verified=False,
                  full_native_foreground_verified=False, corpus_cases=cases,
                  captured_rows=sum(c['rows'] for c in cases), source_bindings=bindings)
    (a.output / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
