"""Replay the original $C4E7 scheduler, retaining geometry, CHR and OAM state.

This explores a neutral combat baseline, not all gameplay branches. Audit rows
distinguish completed cycles, invalid pointers, execution errors and step limits.
"""
from extract_live_fight_graphics_states import (
    make_memory, call_dispatch_routine, Binding, le16, resolve_pose,
)


def animation_states(prg, header, audit):
    seed = make_memory(prg, header)
    seed[0xa0] = 0x80
    seed[0xa1] = 0
    call_dispatch_routine(seed, 0xc890)
    primary = le16(seed, 0x8002 + header.matchup)
    secondary = le16(seed, 0x8004 + header.matchup)
    assert primary < secondary and (secondary-primary) % 2 == 0
    # The primary table ends at the secondary table. The two common secondary
    # entries are the documented $40/$41 commands; do not scan into stream data.
    bindings = [Binding(header.opponent, code, le16(seed, address), 'ROM table')
                for code, address in
                ([(i, primary+i*2) for i in range((secondary-primary)//2)] +
                 [(0x40+i, secondary+i*2) for i in range(2)])]
    for binding in bindings:
        if not 0x8000 <= binding.stream_ptr < 0xa000:
            continue
        memory = bytearray(seed)
        # Enter through the scheduler: it handles delays, repeated commands,
        # and transitions back to idle. Calling $C550 alone misses those resets.
        memory[0x90] = binding.frame_code | 0x80
        seen = set()
        for step in range(4096):
            cursor = (le16(memory, 0x94), memory[0x93],
                      bytes(memory[0x80:0xc0]), bytes(memory[0x400:0x600]))
            if cursor in seen:
                audit.append({'frame_code': binding.frame_code, 'status': 'cycle', 'dispatches': step})
                break
            seen.add(cursor)
            try:
                before = (bytes(memory[0x200:0x300]), memory[0x80], memory[0xa9])
                call_dispatch_routine(memory, 0xc4e7)
                a0, selector = memory[0xa0:0xa2]
                family, _, _, pointer = resolve_pose(memory, header, a0, selector)
                if a0 and not 0x8000 <= pointer < 0xa000:
                    audit.append({'frame_code': binding.frame_code, 'status': 'invalid_pose_pointer', 'pointer': pointer})
                    break
                if a0:
                    call_dispatch_routine(memory, 0xc890)
                if before == (bytes(memory[0x200:0x300]), memory[0x80], memory[0xa9]):
                    continue
                family = 'family0_full' if selector < 0x80 else ('family1_relative' if selector < 0xc0 else 'family2_relative')
            except RuntimeError as exc:
                audit.append({'frame_code': binding.frame_code, 'status': 'state_dependent_stop', 'reason': str(exc)})
                break
            yield bytearray(memory), {
                'selector': selector, 'family': family,
                'frame_code': binding.frame_code, 'stream': binding.stream_ptr,
                'dispatch': step, 'sprite_height': memory[0x80],
                'tile_step': memory[0x81], 'chr_bank': memory[0xa9],
            }
        else:
            audit.append({'frame_code': binding.frame_code, 'status': 'dispatch_limit'})
