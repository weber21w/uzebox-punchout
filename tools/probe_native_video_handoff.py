#!/usr/bin/env python3
"""Audit original NMI display ownership without changing ROM gameplay.

The original CPU executes every stage. A full entrance supplies persistent
PPU/visible OAM. This probes whether the first C890 call is a safe zero-copy
presentation point, and compares hardware CHR/PPUCTRL with RAM shadows.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from capture_native_mac_contexts import TrackedMemory, live_entry
import capture_native_mac_contexts as contexts
from fuzz_fight_states import inputs
from nes_fight_reference import NesFight

ROOT = Path(__file__).resolve().parents[1]


class AuditMemory(TrackedMemory):
    def __init__(self):
        self.armed = False
        self.audit_events = []
        self.pc = 0
        super().__init__()

    def __setitem__(self, key, value):
        if self.armed and isinstance(key, int):
            if key in (0x4014, 0xc000, 0xe000, 0x2000, 0x2007):
                self.audit_events.append((self.pc, key, value))
        super().__setitem__(key, value)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--matches', nargs='+', type=int, default=list(range(14)))
    p.add_argument('--frames', type=int, default=512)
    p.add_argument('--profiles', nargs='+', default=['defense', 'pressure'])
    p.add_argument('--seed', type=lambda v: int(v, 0), default=0x4695000)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path):
        raw = path.read_bytes()
        bindings[str(path.resolve())] = hashlib.sha256(raw).hexdigest()
        return raw

    for path in (Path(__file__), ROOT/'tools/capture_native_mac_contexts.py',
                 ROOT/'tools/nes_fight_reference.py', ROOT/'tools/mini6502.py',
                 ROOT/'tools/capture_bout_intros.py', ROOT/'tools/screen_capture.py',
                 ROOT/'tools/extract_presentation_backgrounds.py',
                 ROOT/'tools/fuzz_fight_states.py', ROOT/'assets/punchout.nes'):
        bind(path)
    contexts.TrackedMemory = AuditMemory
    cases = []
    fields = []
    for match in a.matches:
        for profile_index, profile in enumerate(a.profiles):
            memory, cpu = live_entry(match)
            n = NesFight(match)
            n.m, n.cpu = memory, cpu
            memory.cpu = cpu
            buttons = inputs(profile, a.seed+match*32+profile_index, a.frames)
            original_step = cpu.step
            begin = None
            first = None
            c890_calls = 0
            counters = Counter()

            def snapshot():
                return dict(working=bytes(memory[0x200:0x300]),
                    visible=bytes(memory.visible_oam),
                    ppu=bytes(memory.ppu[0x2000:0x2800]),
                    palette=bytes(memory.ppu[0x3f00:0x3f20]),
                    banks=tuple(memory.banks), control=memory[0x2000],
                    scroll=memory[0x15], low_shadow=memory[0xa9]&31,
                    high_shadow=memory[0x69]&31, height_shadow=memory[0x80])

            def step():
                nonlocal begin, first, c890_calls
                memory.pc = cpu.pc
                if cpu.pc == 0xa644:
                    assert begin is None
                    begin = snapshot()
                if cpu.pc == 0xc890:
                    c890_calls += 1
                    if first is None:
                        first = snapshot()
                return original_step()

            cpu.step = step
            for update, button in enumerate(buttons):
                begin = first = None
                c890_calls = 0
                memory.audit_events = []
                prior = bytes(memory[:2048])
                memory.armed = True
                try:
                    state = n.frame(button)
                except RuntimeError as error:
                    if 'No completed fight update' not in str(error):
                        raise
                    break
                assert begin is not None and first is not None
                end = snapshot()
                # This is an audit: differences falsify candidate ownership,
                # not a license to replace the ROM's visible state.
                item = dict(match=match, profile=profile, update=update,
                    field=memory.frame, prior_commit=prior[0x17],
                    c890_calls=c890_calls,
                    early_working_equals_visible=begin['working']==begin['visible'],
                    first_C890_working_equals_visible=first['working']==begin['visible'],
                    visible_unchanged_after_early=begin['visible']==end['visible'],
                    PPU_unchanged_after_early=begin['ppu']==end['ppu'],
                    palette_unchanged_after_early=begin['palette']==end['palette'],
                    hardware_banks_unchanged_after_early=begin['banks']==end['banks'],
                    hardware_control_unchanged_after_early=begin['control']==end['control'],
                    first_C890_low_shadow_matches_display=first['low_shadow']==begin['banks'][1],
                    prior_low_shadow_matches_display=(prior[0xa9]&31)==begin['banks'][1],
                    final_high_shadow_matches_display=end['high_shadow']==begin['banks'][3],
                    first_C890_height_shadow_matches_display=first['height_shadow']==(16 if begin['control']&32 else 8),
                    final_height_shadow_matches_display=end['height_shadow']==(16 if begin['control']&32 else 8),
                    prior_scroll_matches_early=prior[0x15]==begin['scroll'],
                    first_C890_scroll_matches_display=first['scroll']==begin['scroll'])
                for key, value in item.items():
                    if isinstance(value, bool):
                        counters[key+('_true' if value else '_false')] += 1
                counters['C890_calls'] += c890_calls
                fields.append(item)
                if state[0] in (0x40, 0xfd, 0xfe):
                    break
            assert fields and counters['C890_calls']
            case = dict(match=match, profile=profile,
                counters=dict(counters), completed_fight_updates=sum(
                    1 for item in fields if item['match']==match and item['profile']==profile))
            cases.append(case)
            print('AUDIT', case, flush=True)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, audit_only=True, native_runtime_integrated=False,
        ship_eligible=False, original_ROM_executed=True,
        full_entrance_PPU_and_visible_OAM=True, invincible=False,
        seed=a.seed, early_point=0xa644, cases=cases, fields=fields,
        source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
