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
from probe_128k_round_buffers import DIRECTORY, resource
from build_flow_assets_60fps import finalize_training_v6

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
    compile_s(ROOT / 'kernel/uzeboxVideoEngineCore.s')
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
                    'PunchOutRoundFlow.c': ROOT / 'src/PunchOutRoundFlow60.c',
                    'PunchOutRefereeVM.c': ROOT / 'src/PunchOutRefereeVM60.c',
                    'PunchOutMacActionVM.c': ROOT / 'src/PunchOutMacActionVM60.c'} if flow_v6 else {}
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

    result_tracks = build_result_tracks() if flow_v6 else None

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
        (stage / 'gameinfo.properties').write_text(
            'name=PunchOut 128K 60FPS\nyear=2026\nspiram=2\ndependency=assets.dat\n'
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
