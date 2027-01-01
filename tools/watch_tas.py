#!/usr/bin/env python3
"""Watch live 60 FPS Punch-Out!! TAS playback in windowed cuzebox-ex.

Can be launched from any working directory with no environment variables:
    /home/datastream/dev/uzebox-master/demos/PunchOut/tools/watch_tas.py
    /home/datastream/dev/uzebox-master/demos/PunchOut/tools/watch_tas.py --bout joe
    /home/datastream/dev/uzebox-master/demos/PunchOut/tools/watch_tas.py --bout kaiser

Runs the promoted dist/128k/PUNCHOUT.UZE cartridge in cuzebox-ex with full
windowed video and audio, seeds only the one-time fight-entry RNG/clock
snapshot from the BizHawk NesHawk reference capture, and feeds the real
mchazardv2-miketysonspunchout.bk2 controller inputs per logical update via
cuzebox-ex's TCP API (zero mid-fight RAM injection).
"""
import argparse
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from avr_tools import tool
from pose_avr_test_cpu import load
from tas_movie import read_movie
from test_triplet_hardware import Client

CUZEBOX = Path('/home/datastream/dev/cuzebox-ex/cuzebox')
USER_CFG = Path('/home/datastream/dev/cuzebox-ex/config.cfg')
DEFAULT_ROM = ROOT / 'dist/128k/PUNCHOUT.UZE'
DEFAULT_ELF = ROOT / 'build/triplet-60fps-v8/Playable.elf'
DEFAULT_BK2 = ROOT / 'assets/mchazardv2-miketysonspunchout.bk2'

BOUTS = {
    'joe': {
        'match': 0,
        'name': 'Glass Joe (M00)',
        'ref_dir': ROOT / 'build/fidelity-reference/tas-bk2',
        'tail_end_fid': 4050,
    },
    'kaiser': {
        'match': 1,
        'name': 'Von Kaiser (M01)',
        'ref_dir': ROOT / 'build/fidelity-reference/tas-next-bout',
        'tail_end_fid': 7600,
    },
}


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def nes_to_snes(nes_mask: int) -> int:
    out = 0
    if nes_mask & 0x80:
        out |= 1     # A (Right punch) -> SNES B
    if nes_mask & 0x40:
        out |= 2     # B (Left punch) -> SNES Y
    if nes_mask & 0x20:
        out |= 4     # SELECT
    if nes_mask & 0x10:
        out |= 8     # START
    if nes_mask & 0x08:
        out |= 16    # UP
    if nes_mask & 0x04:
        out |= 32    # DOWN
    if nes_mask & 0x02:
        out |= 64    # LEFT
    if nes_mask & 0x01:
        out |= 128   # RIGHT
    return out


def rle_inputs(masks: list[int]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for m in masks:
        if out and out[-1][0] == m:
            out[-1] = (m, out[-1][1] + 1)
        else:
            out.append((m, 1))
    return out


def load_core_offsets(elf_dir: Path, tmp_dir: Path) -> dict[str, int]:
    cached = elf_dir / 'tas-v7-cartridge/v7-core-layout.s'
    if cached.exists():
        offs = {k: int(v) for k, v in re.findall(r'\.set (\w+),(\d+)', cached.read_text())}
        if {'ram', 'fight_frame', 'input_now', 'rf'} <= set(offs):
            return offs
    src = (
        '#include <stddef.h>\n#include "PunchOutCore.h"\n'
        'void layout(void){\n'
        '__asm__(\n'
        '".set ram,%c0\\n.set fight_frame,%c1\\n.set input_now,%c2\\n.set rf,%c3"\n'
        '::"n"(offsetof(PunchOutCore,ram)),"n"(offsetof(PunchOutCore,fight_frame)),'
        '"n"(offsetof(PunchOutCore,input_now)),"n"(offsetof(PunchOutCore,round_flow)));\n'
        '}\n'
    )
    layout = tmp_dir / 'core-layout.s'
    subprocess.run([
        tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-DPO_DIAGNOSTICS=0', '-DPO_SPI_FIGHT_VM=1',
        '-DPO_PACKED_BYTES=816', '-I' + str(ROOT / 'default/training-runtime'),
        '-I' + str(ROOT / 'kernel'), '-I' + str(elf_dir), '-DVIDEO_MODE=0',
        '-DVIDEO_MODE_PATH=PlayableMode', '-DF_CPU=28636360UL', '-S', '-x', 'c', '-o', str(layout), '-',
    ], input=src, text=True, check=True)
    return {k: int(v) for k, v in re.findall(r'\.set (\w+),(\d+)', layout.read_text())}


def load_tas_bout(match: int, ref_dir: Path, tail_end_fid: int, movie_inputs):
    raw = (ref_dir / 'ram.bin').read_bytes()
    rows = [raw[i:i + 2048] for i in range(0, len(raw), 2048)]
    fids = [int(x) for x in (ref_dir / 'frames.txt').read_text().splitlines()]
    clock_start = next(
        i for i, r in enumerate(rows)
        if (r[1] == match if match else True) and r[0x300] == 1
    )
    start = next(
        i for i in range(clock_start, len(rows))
        if rows[i][0x50] == 0x81 and rows[i][0x90] == 0x81
        and rows[i][0x51] == 0x80 and rows[i][0x91] == 0
    )
    offsets = {
        off: sum(
            rows[i][0xD0] == movie_inputs[fids[i] + off][1]
            for i in range(start + 1, min(start + 1000, len(rows)))
        )
        for off in range(-3, 4)
    }
    off = max(offsets, key=offsets.get)
    seg = [movie_inputs[fids[i] + off][1] for i in range(start + 1, len(rows))]
    # Append remaining .bk2 frames past the BizHawk capture cutoff so bouts like
    # Von Kaiser play all the way through KD #3 TKO and the victory screen.
    tail_start = fids[-1] + off + 1
    tail_stop = min(len(movie_inputs), tail_end_fid + off + 1)
    if tail_stop > tail_start:
        seg.extend(movie_inputs[f][1] for f in range(tail_start, tail_stop))
    return rows[start], seg


def build_config(dst: Path, headless: bool, slow: bool) -> None:
    overrides = {
        'Version': '1',
        'FrameRateLimiter': '0' if headless else '1',
        'EmulationSpeed': '100',
        'RenderPath': '3',
        'FrameMerge': '1',
        'SpiRamPagesMode': '3',
        'ResidentBootloader': '1',
        'SdAllowNewFiles': '0',
        'SdSubfolders': '0',
        'SdTimingPreset': '1' if slow else '2',
        'SystemMessages': '0',
    }
    if headless:
        overrides['DisplayGameOnly'] = '1'
    if USER_CFG.exists():
        lines = USER_CFG.read_text().splitlines()
        seen = set()
        out = []
        for line in lines:
            m = re.match(r'^\s*([A-Za-z0-9_]+)\s*=', line)
            if m and m.group(1) in overrides:
                k = m.group(1)
                out.append(f'{k}={overrides[k]}')
                seen.add(k)
            else:
                out.append(line)
        for k, v in overrides.items():
            if k not in seen:
                out.append(f'{k}={v}')
        dst.write_text('\n'.join(out) + '\n')
    else:
        overrides.setdefault('DisplayGameOnly', '1')
        dst.write_text('\n'.join(f'{k}={v}' for k, v in overrides.items()) + '\n')


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--bout', choices=['all', 'joe', 'kaiser'], default='all',
                   help='Which TAS bout to watch (default: all = Glass Joe then Von Kaiser)')
    p.add_argument('--rom', type=Path, default=DEFAULT_ROM,
                   help=f'Path to PUNCHOUT.UZE (default: {DEFAULT_ROM})')
    p.add_argument('--elf', type=Path, default=DEFAULT_ELF,
                   help=f'Matching Playable.elf for symbols (default: {DEFAULT_ELF})')
    p.add_argument('--slow', action='store_true', help='Use SLOW SD timing preset')
    p.add_argument('--port', type=int, default=0, help='TCP API port (default: auto)')
    p.add_argument('--pause-after', type=float, default=5.0,
                   help='Seconds to linger on the victory screen between bouts (default: 5.0)')
    p.add_argument('--headless', action='store_true',
                   help='Run headless/unthrottled (for non-interactive CLI verification)')
    args = p.parse_args()

    rom = args.rom.resolve()
    elf = args.elf.resolve()
    if not rom.exists():
        print(f'ERROR: ROM not found: {rom}', file=sys.stderr)
        return 1
    if not elf.exists():
        print(f'ERROR: ELF not found: {elf}', file=sys.stderr)
        return 1
    if not CUZEBOX.exists():
        print(f'ERROR: cuzebox-ex not found: {CUZEBOX}', file=sys.stderr)
        return 1

    bout_keys = ['joe', 'kaiser'] if args.bout == 'all' else [args.bout]
    _, movie_inputs = read_movie(DEFAULT_BK2)
    _, syms = load(elf)
    port = args.port or pick_free_port()

    with tempfile.TemporaryDirectory(prefix='punchout-tas-') as td:
        tmp = Path(td)
        if rom.name.upper() == 'PUNCHOUT.UZE':
            rom_path = rom
        else:
            sd = tmp / 'sd'
            sd.mkdir()
            rom_path = sd / 'PUNCHOUT.UZE'
            shutil.copyfile(rom, rom_path)

        cfg = tmp / 'watch_tas.cfg'
        build_config(cfg, headless=args.headless, slow=args.slow)
        offs = load_core_offsets(elf.parent, tmp)
        core_addr = syms['core']
        ram_addr = core_addr + offs['ram']
        page_addr = ram_addr + 0x100
        po_frame_sym = next(k for k in syms if k == 'PO_Frame' or k.startswith('PO_Frame.'))

        cmd = [str(CUZEBOX), '--paused', '--no-update-check',
               '--api-port', str(port), '--config', str(cfg)]
        if args.headless:
            cmd.extend(['--headless', '--unthrottled'])
        cmd.append(str(rom_path))

        print(f'Launching cuzebox-ex on {rom} (port {port})...', flush=True)
        proc = subprocess.Popen(cmd, cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            c = Client(port, proc)

            def alive() -> bool:
                return proc.poll() is None

            def get(name: str, n: int = 1) -> int:
                return int.from_bytes(c.read(syms[name], n), 'little')

            def get_at(addr: int, n: int = 1) -> int:
                return int.from_bytes(c.read(addr, n), 'little')

            def put_at(addr: int, data: bytes) -> None:
                c.write('SRAM', addr & 4095, data)

            def until(name: str, check: bool = True, timeout: float = 90.0) -> bool:
                at = syms[name] // 2
                if c.cmd('READ_REGS')['pc'] & 32767 == at:
                    c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {at}')
                dl = time.monotonic() + timeout
                while time.monotonic() < dl:
                    if not alive():
                        return False
                    if c.cmd('GET_STATE')['paused']:
                        pc = c.cmd('READ_REGS')['pc'] & 32767
                        if pc == at:
                            return True
                        c.cmd(f'RUN_TO {at}')
                    if check and get('po_error'):
                        raise RuntimeError(f"po_error={get('po_error')} at {name}")
                    time.sleep(0.02)
                raise TimeoutError(f'Timed out waiting for {name}')

            def press(mask: int, hold: int = 6, gap: int = 4) -> None:
                c.cmd(f'SET_INPUT 0 {mask} {hold}')
                c.run(hold)
                c.cmd('CLEAR_INPUT 0')
                c.run(gap)

            def goto_title() -> bool:
                if not alive():
                    return False
                if get('po_scene') == 14:
                    return True
                if get('po_scene') == 0:
                    if get_at(core_addr + offs['rf']) >= 4:
                        if not until('po_ui_scene_loaded'):
                            return False
                        c.run(4)
                    else:
                        if get('po_ticks', 2) == 0:
                            c.run(2)
                        press(4, hold=6, gap=4)
                        press(128, hold=6, gap=4)
                        c.cmd('SET_INPUT 0 8 8')
                        if not until('po_ui_scene_loaded'):
                            return False
                        c.cmd('CLEAR_INPUT 0')
                        c.run(4)
                        return True
                if get('po_loading'):
                    if not until('po_ui_scene_loaded'):
                        return False
                c.run(4)
                c.cmd('SET_INPUT 0 4 8')
                if not until('po_ui_scene_loaded'):
                    return False
                c.cmd('CLEAR_INPUT 0')
                c.run(4)
                return get('po_scene') == 14

            def enter_fight(match: int) -> bool:
                if not goto_title():
                    return False
                steps = (match - get('po_opponent')) % 14
                for _ in range(steps):
                    press(128, hold=4, gap=3)
                c.cmd('SET_INPUT 0 4 8')
                if not until('po_ui_fight_loaded'):
                    return False
                c.cmd('CLEAR_INPUT 0')
                return True

            # Boot to Title screen
            if not until('po_ui_started', check=False):
                return 0
            if not until('po_ui_scene_loaded'):
                return 0
            c.cmd('SET_INPUT 0 8 8')
            if not until('po_ui_scene_loaded'):
                return 0
            c.cmd('CLEAR_INPUT 0')
            c.run(4)

            for idx, key in enumerate(bout_keys):
                info = BOUTS[key]
                match = info['match']
                entry, seg = load_tas_bout(match, info['ref_dir'], info['tail_end_fid'], movie_inputs)
                print(f"Loading {info['name']} ({len(seg)} TAS ticks)...", flush=True)
                if not enter_fight(match):
                    return 0

                # One-time fight-entry RNG / clock / crowd / prev-input snapshot
                sec_elapsed = entry[0x302] * 60 + entry[0x304] * 10 + entry[0x305]
                rem = 180 - sec_elapsed
                put_at(core_addr + offs['fight_frame'], entry[0x1E].to_bytes(2, 'little'))
                put_at(ram_addr + 0x19, bytes([entry[0x19]]))
                put_at(core_addr + offs['input_now'], bytes([entry[0xD0]]))
                put_at(ram_addr + 0x42, bytes([entry[0x42], entry[0x43]]))
                put_at(page_addr + 0x02, bytes([rem // 60]))
                put_at(page_addr + 0x04, bytes([(rem % 60) // 10, rem % 10, entry[0x306], entry[0x307]]))

                in_pc = syms['ReadControllers'] // 2
                obs_pc = syms['po_round_update_complete'] // 2
                c.cmd('LOGICAL CLEAR')
                c.cmd(f'LOGICAL CONFIG {in_pc} {obs_pc} 1 40000000 0')
                c.cmd(f"LOGICAL CONDITION SRAM {syms['po_scene'] & 4095} 255 0")
                for mask, dur in rle_inputs([nes_to_snes(x) for x in seg] + [0, 0, 0, 0]):
                    c.cmd(f'LOGICAL INPUT {mask} {dur}')
                c.cmd(f'LOGICAL START {len(seg)}')
                c.cmd('RESUME')
                print(f"Playing {info['name']} TAS live (hands-free)...", flush=True)

                while alive():
                    st = c.cmd('GET_STATE')
                    if st['paused']:
                        break
                    scene = get('po_scene')
                    if scene in (15, 16, 17, 18) and get('po_enabled'):
                        break
                    time.sleep(0.05)

                if not alive():
                    return 0

                scene = get('po_scene')
                opp_hp = get_at(page_addr + 0x98)
                opp_kd = get_at(page_addr + 0xD1)
                rf = get_at(core_addr + offs['rf'])
                c.cmd('LOGICAL STOP')
                c.cmd('CLEAR_INPUT 0')
                print(
                    f"Finished {info['name']}: scene={scene} opp_hp={opp_hp} opp_kd={opp_kd} rf={rf}",
                    flush=True,
                )

                if args.headless:
                    if not c.cmd('GET_STATE')['paused']:
                        c.cmd('PAUSE')
                    continue

                # Resume so the user sees the full victory screen & music.
                if c.cmd('GET_STATE')['paused']:
                    c.cmd('RESUME')
                if idx + 1 < len(bout_keys):
                    # Wait briefly on victory screen, then advance to the next bout.
                    dl = time.monotonic() + args.pause_after
                    while alive() and time.monotonic() < dl:
                        time.sleep(0.1)
                    if not alive():
                        return 0
                    c.cmd('PAUSE')
                else:
                    print('TAS playback complete. Close the cuzebox-ex window (or Ctrl+C) to exit.', flush=True)
                    while alive():
                        time.sleep(0.2)
            return 0
        except KeyboardInterrupt:
            return 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == '__main__':
    raise SystemExit(main())
