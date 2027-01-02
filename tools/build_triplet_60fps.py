#!/usr/bin/env python3
"""Clean from-source builder & packager for the 128K 240x192 60FPS Triplet build.

Compiles every kernel, core, audio, SD, movie, and Triplet unit directly from
source into a fresh output directory without touching frozen artifacts or
dist/128k/PUNCHOUT.UZE. Re-relocates the embedded 114 resources from
dist/128k/PUNCHOUT.UZE against the newly linked ELF so every entrance, fight,
training scene, result, and ending works as a single padded PUNCHOUT.UZE.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from avr_tools import tool
from freeze_avr_timing import freeze
from pose_avr_test_cpu import load
from build_flow_assets_60fps import finalize_training_v6

SECTOR = 512
DIRECTORY = 121 * SECTOR


def resource(cartridge: bytes, number: int) -> bytes:
    sector, count = struct.unpack_from('<HH', cartridge, DIRECTORY + 8 + number * 4)
    assert sector >= 122 and count
    blob = cartridge[sector * SECTOR:(sector + count) * SECTOR]
    assert len(blob) == count * SECTOR
    return blob

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'default/training-runtime'
REF_BUILD = ROOT / 'build/triplet-campaign-recovery-music-feet'
BOUT_STATIC = ROOT / 'build/triplet-bout-static'
FLOW_ASSETS = ROOT / 'build/flow-assets-60fps'
V8_ASSETS = ROOT / 'build/v8-assets'
BASE_UZE = ROOT / 'build/triplet-60fps-baseline/dist-128k-dec09-PUNCHOUT.UZE'
DIST_UZE = ROOT / 'dist/128k/PUNCHOUT.UZE'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_program(out: Path, fast_60fps: bool, flow_v6: bool, visual_v8: bool, extra_cflags: list[str]):
    out.mkdir(parents=True, exist_ok=True)
    mode = out / 'PlayableMode'
    mode.mkdir(exist_ok=True)

    # Video mode files (240x192, 6 clks/px, exact 1820-clock scanlines)
    for name in ('videoMode.s', 'videoMode.h', 'videoMode.def.h', 'packed_pixels.inc'):
        v6_override = ROOT / 'src/PlayableMode60' / name
        src_path = v6_override if (flow_v6 and v6_override.exists()) else (REF_BUILD / 'PlayableMode' / name)
        shutil.copyfile(src_path, mode / name)
    mac_inc = (V8_ASSETS / 'mac/mac_rows.inc') if visual_v8 else (REF_BUILD / 'PlayableMode/mac_rows.inc')
    shutil.copyfile(mac_inc, mode / 'mac_rows.inc')
    shutil.copyfile((ROOT / 'src/2a03_inline60.s') if flow_v6 else (BOUT_STATIC / '2a03_inline.s'), out / '2a03_inline.s')
    shutil.copyfile(REF_BUILD / 'scratch.ld', out / 'scratch.ld')
    if visual_v8:
        shutil.copyfile(ROOT / 'src/PlayableStorage60.h', out / 'PlayableStorage.h')
        (out / 'PunchOutCore.h').unlink(missing_ok=True)

    # Playable.c & TripletCrowd.inc
    if fast_60fps:
        shutil.copyfile(ROOT / 'src/TripletCrowd60.inc', out / 'TripletCrowd.inc')
        if flow_v6:
            shutil.copyfile(ROOT / 'src/Playable60.c', out / 'Playable.c')
        else:
            playable_c = (REF_BUILD / 'Playable.c').read_text()
            playable_c = playable_c.replace(
                '#include "TripletPrepare.inc"',
                '#include "TripletPrepare60.inc"',
                1,
            )
            (out / 'Playable.c').write_text(playable_c)
    else:
        shutil.copyfile(REF_BUILD / 'Playable.c', out / 'Playable.c')
        crowd_inc = (REF_BUILD / 'TripletCrowd.inc').read_text()
        if 'TripletCrowdCache.h' not in crowd_inc:
            crowd_inc = '#include "TripletCrowdCache.h"\n' + crowd_inc
        (out / 'TripletCrowd.inc').write_text(crowd_inc)

    # Base flags matching the verified 128K Triplet release
    base_flags = [
        '-mmcu=atmega644', '-DF_CPU=28636360UL', '-Os', '-std=gnu99',
        '-fsigned-char', '-ffreestanding', '-fno-inline-small-functions',
        '-fomit-frame-pointer', '-mcall-prologues',
        '-ffunction-sections', '-fdata-sections', '-flto',
        '-fno-tree-switch-conversion',
        '-DPO_SHARED_SCENE_READ=1',
        '-DNO_EEPROM_FORMAT=1', '-DPO_SPI_FIGHT_VM=1', '-DPO_DIAGNOSTICS=0',
        '-DPO_ATLAS_RENDERER=1', '-DPO_COMPLETE_ROSTER=1',
        '-DVIDEO_MODE=0', '-DVIDEO_MODE_PATH=PlayableMode',
        '-DINTRO_LOGO=0', '-DSOUND_MIXER=3',
        '-DCUSTOM_MIXER_FILE="2a03_inline.s"',
        '-DAUDIO_OUT_HSYNC_CYCLES=175', '-DAUDIO_OUT_VSYNC_CYCLES=66',
        '-DUART=0',
        *(('-DCONTROLLERS_VSYNC_READ=0',) if flow_v6 else ()),
        '-I' + str(out), '-I' + str(SOURCE), '-I' + str(ROOT / 'src'), '-I' + str(ROOT / 'kernel'),
    ]
    c_inc = ['-include', str((out / 'PlayableStorage.h') if visual_v8 else (SOURCE / 'PlayableStorage.h'))]
    ui_extra = [
        '-fno-tree-loop-optimize', '-fno-split-wide-types',
        '-fno-move-loop-invariants', '-fno-tree-dominator-opts',
        *extra_cflags,
    ]
    core_extra = ['-fno-split-wide-types', '-fno-move-loop-invariants', *extra_cflags]

    gcc = tool('avr-gcc')
    objects = []

    def compile_c(src: Path, flags_extra=()):
        obj = out / (src.stem + '.o')
        actual_src = src
        if visual_v8 and src.parent == SOURCE:
            staged_src = out / ('staged_' + src.name)
            txt = src.read_text()
            if src.name.startswith('PunchOut'):
                txt = txt.replace('static u8 ReadRam(', 'static inline __attribute__((always_inline)) u8 ReadRam(')
                txt = txt.replace('static void WriteRam(', 'static inline __attribute__((always_inline)) void WriteRam(')
                txt = txt.replace('static u8 RamRead8(', 'static inline __attribute__((always_inline)) u8 RamRead8(')
                txt = txt.replace('static void RamWrite8(', 'static inline __attribute__((always_inline)) void RamWrite8(')
                txt = txt.replace(
                    '#include "PunchOutCore.h"',
                    '#include "PunchOutCore.h"\n'
                    '#define PO_RamRead8(po,a) PO_PackedRead((po)->ram,(a))\n'
                    '#define PO_RamWrite8(po,a,v) PO_PackedWrite((po)->ram,(a),(v))',
                )
            staged_src.write_text(txt)
            actual_src = staged_src
        cmd = [gcc, *base_flags, *flags_extra, *c_inc, '-c', str(actual_src), '-o', str(obj)]
        subprocess.run(cmd, check=True)
        objects.append(obj)

    def compile_s(src: Path, flags_extra=()):
        obj = out / (src.stem + '.o')
        cmd = [gcc, *base_flags, *flags_extra, '-x', 'assembler-with-cpp', '-c', str(src), '-o', str(obj)]
        subprocess.run(cmd, check=True)
        objects.append(obj)

    # 1. Kernel C & ASM
    compile_s(ROOT / 'kernel/uzeboxVideoEngineCore.s', ['-DPO_SNES_12BIT=1'])
    compile_c(ROOT / 'kernel/uzeboxCore.c')
    compile_s(ROOT / 'kernel/uzeboxSoundEngineCore.s')
    compile_c(ROOT / 'kernel/uzeboxVideoEngine.c')
    compile_s(ROOT / 'kernel/spiram.s')

    # 2. Low-level runtime ASM
    compile_s(ROOT / 'src/PlayableBootlib.s')
    compile_s(ROOT / 'src/PlayableHud.s', ['-DPO_RING_CODE_OFFSET=64'])
    compile_s(ROOT / 'src/CrowdBlend.s')
    compile_s(SOURCE / 'PlayableAnim.s')
    compile_s(ROOT / 'src/PlayableAudioControls.s')
    compile_s(ROOT / ('src/TrainingRow60.s' if flow_v6 else 'src/TrainingRow.s'))
    compile_s(ROOT / 'src/TripletMovieSdCalls.s')
    compile_s(ROOT / 'src/TripletMovieTransfers.s')

    # 3. Triplet pose/publish/crowd units
    if fast_60fps:
        compile_s(ROOT / 'src/TripletFast60.s')
    else:
        compile_s(ROOT / 'src/TripletCrowdRow.s')
        compile_s(ROOT / 'src/TripletCrowdEncode.s')
        compile_s(ROOT / 'src/CompactCrowdBlend.s')
        compile_c(ROOT / 'src/TripletPose.c')
        compile_c(ROOT / 'src/TripletPublish.c')

    # 4. Runtime C units
    compile_c(out / 'Playable.c', ui_extra)
    compile_c((ROOT / 'src/PlayableStorage60.c') if visual_v8 else (SOURCE / 'PlayableStorage.c'))
    compile_c((ROOT / 'src/PlayableAudio60.c') if flow_v6 else (SOURCE / 'PlayableAudio.c'), [*ui_extra, '-DPO_AUDIO_DIAGNOSTICS=0'])
    compile_c(ROOT / 'src/TripletMovieSd.c', ui_extra)

    # 5. Gameplay core C units (from default/training-runtime, with v6/v7/v8 overrides staged in out/)
    v6_overrides = {'PunchOutCore.c': ROOT / 'src/PunchOutCore60.c',
                    'PunchOutGameplayRam.c': ROOT / 'src/PunchOutGameplayRam60.c',
                    'PunchOutRoundFlow.c': ROOT / 'src/PunchOutRoundFlow60.c',
                    'PunchOutRefereeVM.c': ROOT / 'src/PunchOutRefereeVM60.c',
                    'PunchOutMacActionVM.c': ROOT / 'src/PunchOutMacActionVM60.c',
                    'PunchOutPatternVM.c': ROOT / 'src/PunchOutPatternVM60.c',
                    'PunchOutActionSetVM.c': ROOT / 'src/PunchOutActionSetVM60.c',
                    'PunchOutFightContactVM.c': ROOT / 'src/PunchOutFightContactVM60.c',
                    'PunchOutFramePathVM.c': ROOT / 'src/PunchOutFramePathVM60.c',
                    'PunchOutFrameCommandVM.c': ROOT / 'src/PunchOutFrameCommandVM60.c',
                    'PunchOutOpponents.c': ROOT / 'src/PunchOutOpponents60.c'} if flow_v6 else {}
    for src in sorted(SOURCE.glob('PunchOut*.c')):
        if src.name in v6_overrides:
            staged = out / src.name
            shutil.copyfile(v6_overrides[src.name], staged)
            compile_c(staged, core_extra)
        else:
            compile_c(src, core_extra)

    # Protect cycle-counted assembly before linker relaxation
    locked = out / 'timed'
    locked.mkdir(exist_ok=True)
    frozen = {}
    linked_objs = []
    for i, obj in enumerate(objects):
        if obj.name in ('TrainingRow.o', 'TrainingRow60.o'):
            linked_objs.append(obj)
            continue
        target = locked / f'{i}-{obj.name}'
        frozen[obj.name] = freeze(obj, target)
        linked_objs.append(target)

    # Link with --relax and exact Triplet SRAM layout
    subprocess.run([
        gcc, *base_flags, *ui_extra,
        '-Wl,--relax',
        '-Wl,-T,' + str(ROOT / 'src/triplet_layout.ld'),
        '-Wl,-T,' + str(out / 'scratch.ld'),
        '-Wl,-Tdata=0x800590,--gc-sections,-Map=' + str(out / 'Playable.map'),
        *map(str, linked_objs),
        '-o', str(out / 'Playable.elf'),
    ], check=True)

    subprocess.run([tool('avr-objcopy'), '-O', 'binary', '-R', '.eeprom',
                    str(out / 'Playable.elf'), str(out / 'Playable.bin')], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'ihex', '-R', '.eeprom',
                    str(out / 'Playable.elf'), str(out / 'Playable.hex')], check=True)

    nm_out = subprocess.check_output([tool('avr-nm'), '-n', '-S', str(out / 'Playable.elf')], text=True)
    (out / 'symbols.txt').write_text(nm_out)
    assert not re.search(r'\b(?:(?:Read|Write|Format|Init)Eeprom\w*|eeprom_\w+)$', nm_out, re.M), 'EEPROM linked!'

    _, symbols = load(out / 'Playable.elf')
    flash = (out / 'Playable.bin').stat().st_size
    budget = dict(
        linked=True,
        fast_60fps=fast_60fps,
        flash=flash,
        flash_budget=61440,
        flash_free=61440 - flash,
        flash_fits=flash <= 61440,
        ui_bytes=symbols['__triplet_ui_end'] - symbols['__triplet_ui_start'],
        heap_start=symbols['__heap_start'] & 65535,
        ram_before_stack=4096 - ((symbols['__heap_start'] & 65535) - 256),
        elf_sha256=sha((out / 'Playable.elf').read_bytes()),
        program_sha256=sha((out / 'Playable.bin').read_bytes()),
    )
    (out / 'budget.json').write_text(json.dumps(budget, indent=2) + '\n')
    print('LINKED:', json.dumps(budget, indent=2), flush=True)
    assert budget['flash_fits'], f'Flash overflow: {flash} > 61440'
    return symbols, budget


def package_cartridge(out: Path, symbols: dict, flow_v6: bool = False, visual_v8: bool = False):
    dist_bytes = (BASE_UZE if BASE_UZE.exists() else DIST_UZE).read_bytes()
    orig_dir = dist_bytes[DIRECTORY:DIRECTORY + 512]
    assert orig_dir[:4] == b'PFB1'
    payload = bytearray(orig_dir)

    if visual_v8:
        rows = json.loads((V8_ASSETS / 'mac/mac-descriptors.json').read_text())
        poses = json.loads((V8_ASSETS / 'mac/mac-animation.json').read_text())['poses']
    else:
        from repair_campaign_assets import victory_descriptors
        rows = json.loads((SOURCE / 'mac-descriptors.json').read_text())
        poses = json.loads((SOURCE / 'mac-animation.json').read_text())['poses']
        rows = victory_descriptors(rows, poses)
    assert len(poses) == 137 and len(rows) == 3738

    def build_result_tracks() -> tuple[bytes, int, int]:
        """Extend resident fight Track 3 (Victory) and Track 4 (Loss) inside Bank-0
        common[24576+6119..31232] (537 B, 100% live and never reclaimed by movies!)
        from 0.90s/0.80s to ~1.45s/~1.40s so PO_AudioBuffer() streams result music
        with zero stall across fade_out + SLOW-SD show_scene(15..18)."""
        def prefix(scene_idx: int, min_frames: int) -> bytes:
            sc = resource(dist_bytes, scene_idx)
            sa = struct.unpack_from('<H', sc, 8)[0]
            p0 = struct.unpack_from('<H', sc, sa)[0]
            body = sc[sa + p0:]
            cur = fr = 0
            while fr < min_frames and body[cur]:
                dur, mask = struct.unpack_from('<BH', body, cur)
                fr += dur
                cur += 3 + mask.bit_count()
            return body[:cur] + bytes(3)
        vic = prefix(15, 85)
        loss = prefix(18, 82)
        blob = vic + loss
        assert len(blob) <= 537, f'Result tracks overflow 537 B: {len(vic)}+{len(loss)}={len(blob)}'
        return blob + bytes(537 - len(blob)), 6119, 6119 + len(vic)

    def build_dmc_samples() -> list[tuple[int, bytes]]:
        """Decode NES DMC $F3=2..7 from assets/punchout.nes PRG ($EC00..$F3B0) to
        4-bit packed PCM at 1/6 HSYNC (2622.38 Hz, capturing 94%-99% of spectral
        energy) and place them inside the 3 unused 250B Mac descriptor plane tails
        (Bank 0 4036..4285, 7774..8023, 11512..11761), preserved by all 42 movies.
        Uses prebuilt build/v8-assets/audio/dmc-chunks.json when punchout.nes is absent."""
        nes_path = ROOT / 'assets/punchout.nes'
        cache_path = V8_ASSETS / 'audio/dmc-chunks.json'
        if not nes_path.exists():
            assert cache_path.exists(), f'Missing {nes_path} and prebuilt {cache_path}'
            return [(int(dst), bytes.fromhex(hx)) for dst, hx in json.loads(cache_path.read_text())]
        prg = nes_path.read_bytes()[16:16 + 131072]
        # (nes_addr, rom_bytes, out_samples, bank0_addr)
        # Samples 2/3/5 are capped at 220 samples (83.9 ms = NES Bank-8 5-frame $4015=15 gate).
        specs = [
            (0xECC0, 449, 220, 4036),   # $F3=2 laugh syllable 1 (110 B: 4036..4145)
            (0xEE80, 385, 220, 7774),   # $F3=3 laugh syllable 2 (110 B: 7774..7883)
            (0xF000, 321, 204, 7896),   # $F3=4 laugh syllable 3 (102 B: 7896..7997)
            (0xF140, 385, 220, 11512),  # $F3=5 laugh syllable 4 (110 B: 11512..11621)
            (0xF2C0, 241, 152, 4146),   # $F3=6 laugh syllable 5 ( 76 B: 4146..4221)
            (0xEC00, 193, 122, 11634),  # $F3=7 short DMC        ( 61 B: 11634..11694)
        ]
        # Verify active Mac poses stop at or before row 3488 (all 3 tails >= 3488 are free)
        used_mac_rows = max(p['start'] + p['height'] for p in poses)
        assert used_mac_rows <= 3488, f'Mac rows overlap DMC tails: {used_mac_rows} > 3488'
        out_chunks = []
        for nes_addr, rom_len, n_samples, dst in specs:
            off = 0x1C000 + (nes_addr - 0xC000)
            lvl = 64
            raw_s = []
            for b in prg[off:off + rom_len]:
                for bit in range(8):
                    if (b >> bit) & 1:
                        if lvl <= 125:
                            lvl += 2
                    elif lvl >= 2:
                        lvl -= 2
                    raw_s.append(lvl)
            # Match NES 5-frame gate (83.9 ms = 2781 raw DMC samples at 33144 Hz) when capped
            nat_samples = int(round((len(raw_s) / (1789773.0 / 54.0)) * (28636360.0 / 1820.0 / 6.0)))
            use_raw = raw_s[:int(round(len(raw_s) * n_samples / nat_samples))] if n_samples < nat_samples else raw_s
            dec = []
            for i in range(n_samples):
                a = i * len(use_raw) // n_samples
                b = max(a + 1, (i + 1) * len(use_raw) // n_samples)
                dec.append(sum(use_raw[a:b]) / (b - a))
            mean = sum(dec) / len(dec)
            peak = max(1.0, max(abs(v - mean) for v in dec))
            scale = min(1.0, 26.0 / peak)
            pcm = [max(-32, min(28, round((v - mean) * scale))) for v in dec]
            packed = bytes(
                (min(15, max(0, round((pcm[i] / 4.0) + 8))) << 4)
                | min(15, max(0, round((pcm[i + 1] / 4.0) + 8)))
                for i in range(0, n_samples, 2)
            )
            assert len(packed) == n_samples // 2
            out_chunks.append((dst, packed))
        # Place 15 B of 0x88 (zero silence) at 4222..4236 and 6x4B directory at 4240..4263
        # inside Plane 0 tail (4036..4285), saving flash PROGMEM table & silence loop.
        out_chunks.append((4222, bytes([0x88] * 15)))
        dmc_dir = bytearray()
        for _, _, n_samples, dst in specs:
            dmc_dir += struct.pack('<HBB', dst, n_samples // 2, 0)
        out_chunks.append((4240, bytes(dmc_dir)))
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_json = json.dumps([[dst, chunk.hex()] for dst, chunk in out_chunks], indent=2) + '\n'
        if not cache_path.exists() or cache_path.read_text() != cache_json:
            cache_path.write_text(cache_json)
        return out_chunks

    def build_v8_sfx() -> bytes:
        """Build NES Bank-8 SFX table (Bank 0 12288..18471, <= 6,184 B so all 42
        TMI6 movies' >= 18472 payload stays 100% untouched) with:
        - Authentic NES nonlinear mixer Noise scale (volume*2 = 0..30 matching Pulse,
          fixing -7.2 dB weak Block/Whoosh/Dodge noise crunch),
        - Authentic f00 hardware-envelope attack (env=15 on start, fixing muted f00 on
          11 SFX including F0=8 Mac hit and F1=6/11/12/19/21 opponent attacks/taunts),
        - Authentic with-music sweep_div=7 phase on combat SFX (F0=3/4/8/19, F1=7),
        - Nyquist anti-aliasing (step>=32768 muted on F0=3/19, F1=7).
        Uses prebuilt build/v8-assets/audio/v8-sfx.bin when punchout.nes is absent."""
        nes_path = ROOT / 'assets/punchout.nes'
        cache_path = V8_ASSETS / 'audio/v8-sfx.bin'
        if not nes_path.exists():
            assert cache_path.exists(), f'Missing {nes_path} and prebuilt {cache_path}'
            cached = cache_path.read_bytes()
            assert len(cached) == 6184, f'Unexpected V8 SFX blob size: {len(cached)}'
            return cached
        from extract_playable_audio import Memory as AudioMem
        from mini6502 import CPU as AudioCPU
        from punchout_apu import Apu, NOISE_RELOAD

        class V8Apu(Apu):
            def __init__(self, music_sweep=False):
                super().__init__()
                if music_sweep:
                    self.sweep_div = [7, 7]

            def state(self):
                result = []
                for ch, off in ((0, 0), (1, 4)):
                    timer = self.reg[off + 2] | ((self.reg[off + 3] & 7) << 8)
                    step = min(65535, round(465928 / (timer + 1))) if timer >= 8 else 0
                    if step >= 32768:
                        step = 0
                    env_v = 15 if self.start[ch] else self.env[ch]
                    volume = (self.reg[off] & 15) if (self.reg[off] & 16) else env_v
                    result += [step & 255, step >> 8, volume * 2 if self.length[ch] and step else 0,
                               (32, 64, 128, 192)[self.reg[off] >> 6]]
                timer = self.reg[10] | ((self.reg[11] & 7) << 8)
                step = min(65535, round(232964 / (timer + 1))) if timer >= 2 else 0
                result += [step & 255, step >> 8, int(bool(self.length[2] and self.linear and step))]
                env_n = 15 if self.start[3] else self.env[3]
                volume = (self.reg[12] & 15) if (self.reg[12] & 16) else env_n
                result += [NOISE_RELOAD[self.reg[14] & 15], self.reg[14] >> 7,
                           volume * 2 if self.length[3] else 0]
                return bytes(result)

        entries = []
        for channel, limit in ((0, 24), (1, 21)):
            for effect in range(1, limit + 1):
                m = AudioMem()
                m.apu = V8Apu(music_sweep=(channel == 0 and effect in (3, 4, 8, 19)) or (channel == 1 and effect == 7))
                cpu = AudioCPU(m)
                m[0xf0 + channel] = effect
                states = []
                for _ in range(255):
                    cpu.pc = 0x8000
                    cpu.depth = 0
                    for _ in range(10000):
                        if not cpu.step():
                            break
                    else:
                        raise ValueError('SFX driver timeout')
                    states.append(m.apu.state())
                    m.apu.finish_field()
                    if not m[0xf4 + channel]:
                        break
                else:
                    raise ValueError(('SFX did not finish', channel, effect))
                while len(states) > 1 and not any(states[-1][a] for a in (2, 6, 10, 13)) and not any(states[-2][a] for a in (2, 6, 10, 13)):
                    states.pop()
                slot = effect + channel * 24
                mask = (1 << channel) | sum(1 << ch for ch, amp in enumerate((2, 6, 10, 13)) if ch != channel and any(s[amp] for s in states))
                assert channel == 0 or not (mask & ~6)
                stream = bytearray()
                previous = bytes(14)
                for st in states:
                    for ch, (a, b) in enumerate(((0, 4), (4, 8), (8, 11), (11, 14))):
                        if (mask >> ch) & 1:
                            stream += bytes((st[j] - previous[j]) & 255 for j in range(a, b))
                    previous = st
                entries.append((slot, len(states), mask, bytes(stream)))
        blob = bytearray(46 * 4)
        for slot, n_f, mask, st in sorted(entries, key=lambda x: (-len(x[3]), x[0])):
            at = blob.find(st, 46 * 4)
            if at < 0:
                at = len(blob)
                blob += st
            struct.pack_into('<HBB', blob, slot * 4, at, n_f, mask)
        assert len(blob) <= 6184, f'V8 SFX blob overflow: {len(blob)} > 6184'
        out_sfx = bytes(blob) + bytes(6184 - len(blob))
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        if not cache_path.exists() or cache_path.read_bytes() != out_sfx:
            cache_path.write_bytes(out_sfx)
        return out_sfx

    result_tracks = build_result_tracks() if flow_v6 else None
    dmc_chunks = build_dmc_samples() if (flow_v6 and visual_v8) else None
    v8_sfx = build_v8_sfx() if (flow_v6 and visual_v8) else None

    def relocate_mac(raw: bytes, offset: int = 0) -> bytes:
        buf = bytearray(raw)
        first = offset + len(poses) * 4
        if visual_v8:
            for idx, p in enumerate(poses):
                struct.pack_into('<HBB', buf, offset + idx * 4, len(poses) * 4 + p['start'], p['origin'], p['height'])
        for i, (row, xval) in enumerate(rows):
            ptr = symbols['po_mac_row_' + str(row)] // 2
            buf[first + i] = ptr & 255
            buf[first + len(rows) + i] = ptr >> 8
            buf[first + 2 * len(rows) + i] = xval
        if dmc_chunks is not None:
            for dst, chunk in dmc_chunks:
                buf[offset + dst:offset + dst + len(chunk)] = chunk
        if v8_sfx is not None:
            buf[offset + 12288:offset + 12288 + len(v8_sfx)] = v8_sfx
        if result_tracks is not None:
            blob, t3_off, t4_off = result_tracks
            abase = offset + 24576
            assert struct.unpack_from('<H', buf, abase + 6)[0] == 6119
            struct.pack_into('<HH', buf, abase + 6, t3_off, t4_off)
            buf[abase + 6119:abase + 6656] = blob
        return bytes(buf)

    if not flow_v6:
        # Verify SRAM symbols referenced by pre-finalized training resources 22 & 23
        ref_syms = {}
        for line in (REF_BUILD / 'symbols.txt').read_text().splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] != 'U':
                try:
                    ref_syms[parts[2]] = int(parts[0], 16)
                except ValueError:
                    pass
            elif len(parts) == 4:
                try:
                    ref_syms[parts[3]] = int(parts[0], 16)
                except ValueError:
                    pass
        for sym_name in ('po_palette', 'core', 'po_scene_offset', 'po_scene_bank', 'first_render_line', 'render_lines_count'):
            assert symbols[sym_name] == ref_syms[sym_name], (
                f'Training SRAM symbol moved: {sym_name} {symbols[sym_name]:#x} != {ref_syms[sym_name]:#x}'
            )

    # Pack result screens 15..18 first (sectors 122..290) when flow_v6 is enabled so
    # Victory/Loss SD seeks drop from ~3,700 sectors to <130 sectors (seamless buffered music!).
    pack_order = ([15, 16, 17, 18] + [i for i in range(114) if i not in (15, 16, 17, 18)]) if flow_v6 else list(range(114))
    for index in pack_order:
        raw = resource(dist_bytes, index)
        movie_offset = None
        if index < 14:
            if visual_v8 and (V8_ASSETS / f'fights/fight-{index:02}.bin').exists():
                raw = (V8_ASSETS / f'fights/fight-{index:02}.bin').read_bytes()
            raw = relocate_mac(raw, 0)
            assert len(raw) == 131072
        elif index in (22, 23):
            if flow_v6:
                base_raw = (FLOW_ASSETS / f'training-{index}.base.bin').read_bytes()
                meta = json.loads((FLOW_ASSETS / f'training-{index}.meta.json').read_text())
                raw = finalize_training_v6(base_raw, meta, symbols)
                print(f'FINALIZED TRAINING {index}: {len(raw)} B', flush=True)
        elif flow_v6 and index in (25, 110, 111, 112):
            raw = (FLOW_ASSETS / f'scene-{index}.bin').read_bytes()
        elif visual_v8 and (V8_ASSETS / f'scenes/scene-{index}.bin').exists():
            raw = (V8_ASSETS / f'scenes/scene-{index}.bin').read_bytes()
        elif flow_v6 and 39 <= index < 53:
            # Erase cramped "PUSH\nSTRT" text (x=104..134, y=169..191, orange color 103) on Doc pre-fight profiles.
            buf = bytearray(raw)
            pal = buf[512:1280]
            assert pal[0] == 0 and pal[256] == 0 and pal[512] == 0
            for y in range(168, 193):
                for tx in range(34, 46):
                    v = buf[1280 + y * 80 + tx]
                    assert all(pal[c * 256 + v] in (0, 103) for c in range(3)), (index, y, tx)
                    buf[1280 + y * 80 + tx] = 0
            raw = bytes(buf)
        elif 53 <= index < 81 or 82 <= index < 96:
            if index >= 82:
                match = index - 82
                round_no = 1
                prefix = b''
                movie = raw
            else:
                match = (index - 53) % 14
                round_no = 2 + (index >= 67)
                stage = struct.unpack_from('<H', raw, 288)[0]
                assert stage and stage * 512 < len(raw)
                prefix = (FLOW_ASSETS / f'corner-{index}.stage1.bin').read_bytes() if flow_v6 else raw[:stage * 512]
                movie = raw[stage * 512:]
            if visual_v8 and (V8_ASSETS / f'movies/m{match:02}-r{round_no}.bin').exists():
                movie = (V8_ASSETS / f'movies/m{match:02}-r{round_no}.bin').read_bytes()
            movie_offset = len(prefix)
            raw = prefix + relocate_mac(movie, 1024)
            sector = (DIRECTORY + len(payload)) // 512
            padding = (121 - sector - movie_offset // 512) % 128
            payload += bytes(padding * 512)

        assert len(raw) % 512 == 0
        sector = (DIRECTORY + len(payload)) // 512
        count = len(raw) // 512
        assert sector >= 122 and sector + count <= 65535
        struct.pack_into('<HH', payload, 8 + index * 4, sector, count)
        payload += raw
        if movie_offset is not None:
            assert (sector + movie_offset // 512) % 128 == 121

    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        (stage / 'assets.dat').write_bytes(payload)
        icon_src = ROOT / 'assets/icon.raw'
        icon_line = ''
        if icon_src.exists():
            shutil.copyfile(icon_src, stage / 'icon.raw')
            icon_line = 'icon=icon.raw\n'
        (stage / 'gameinfo.properties').write_text(
            'name=PunchOut 128K 60FPS\nyear=2026\nspiram=2\n'
            f'{icon_line}dependency=assets.dat\n'
        )
        packrom = os.environ.get('PACKROM') or (
            str(ROOT.parents[1] / 'bin/packrom')
            if (ROOT.parents[1] / 'bin/packrom').exists()
            else shutil.which('packrom')
        )
        assert packrom, 'packrom not found; set PACKROM=/path/to/packrom or add packrom to PATH'
        subprocess.run(
            [packrom, str(out / 'Playable.hex'), 'PUNCHOUT.UZE', 'gameinfo.properties'],
            cwd=stage, check=True,
        )
        (stage / 'PUNCHOUT.UZE').replace(out / 'PUNCHOUT.UZE')

    cart = (out / 'PUNCHOUT.UZE').read_bytes()
    assert cart[:6] == b'UZEBOX' and cart[0x199] == 2 and len(cart) % 512 == 0
    assert cart[DIRECTORY:] == payload
    info = dict(
        packaged=True,
        cartridge_bytes=len(cart),
        cartridge_sha256=sha(cart),
        elf_sha256=sha((out / 'Playable.elf').read_bytes()),
        single_padded_uze=True,
        packrom_dependency=True,
        spiram_banks=cart[0x199],
    )
    (out / 'package.json').write_text(json.dumps(info, indent=2) + '\n')
    print('PACKAGED:', json.dumps(info, indent=2), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--baseline', action='store_true', help='Build unchanged baseline from sources')
    p.add_argument('--v5', action='store_true', help='Build v5 (60FPS only, without v6 flow/training upgrades)')
    p.add_argument('--no-v8', action='store_true', help='Disable v8 Mac dodge and opponent visual assets')
    p.add_argument('--program-only', action='store_true', help='Compile and link ELF/budget without packaging')
    p.add_argument('--cflag', action='append', default=[])
    args = p.parse_args()
    out = args.out.resolve()
    flow_v6 = (not args.baseline) and (not args.v5)
    visual_v8 = flow_v6 and (not args.no_v8)
    symbols, _ = build_program(out, fast_60fps=not args.baseline, flow_v6=flow_v6, visual_v8=visual_v8, extra_cflags=args.cflag)
    if not args.program_only:
        package_cartridge(out, symbols, flow_v6=flow_v6, visual_v8=visual_v8)


if __name__ == '__main__':
    main()
