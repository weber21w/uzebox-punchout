#!/usr/bin/env python3
"""Build upgraded 60FPS-era scene flow assets cleanly into build/flow-assets-60fps/.

Does NOT touch any frozen directory or dist/128k/PUNCHOUT.UZE. Reads the
canonical NES ROM (assets/punchout.nes) and the preserved Dec 9 base cartridge
(or current dist/128k/PUNCHOUT.UZE) to generate:

1. Training scenes 22 (Minor, daytime) & 23 (Major, nighttime):
   - 15 Hz cadence (4 VSyncs/job), 1:1 with capture_training_layers (zero dropped poses)
   - Exact NES parallax speeds: 7.5 px/s skyline, 90 px/s foreground (12:1 ratio),
     13-row progressive water ramp (7.5 -> 60 px/s)
   - 384 jobs (1,536 frames = 25.6 s, exact NES 192-px skyline travel), then clean halt
     + authentic NES black sky box with "PUSH START." text (rendered via NES CHR font)
   - Compact SPR_S=110..SPR_E=156 (46 actor rows) and 13-byte water shift table
     for TrainingRow60.s

2. Between-round corner screen stage-1 prefixes for Round 2 (53..66) & Round 3 (67..80):
   - Authentic NES "PUSH START" ($BFF2) rendered on both Round 2 and Round 3
   - Distinct authentic NES Doc Louis tip & opponent taunt on Round 3 vs Round 2 (14/14)
   - Keeps every stage-2 TMI6 round-return movie 100% untouched (merged at package time)

3. Rainbow palette cycling ($ADDA / LAE08) for Dream Fight (25) & Title Bouts (110..112):
   - Zero flash cost: pure PSC2 palette animation stream
   - Dream Fight loops cleanly (dur=0); Title Bouts play 20 steps (120 frames = dur 2s)
     without rewinding po_age so auto-advance still triggers cleanly.
"""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/flow-assets-60fps'
BASE_UZE = ROOT / 'build/triplet-60fps-baseline/dist-128k-dec09-PUNCHOUT.UZE'
if not BASE_UZE.exists():
    BASE_UZE = ROOT / 'dist/128k/PUNCHOUT.UZE'

# Training geometry matching TrainingRow60.s
TOP = 48
HEIGHT = 160
WATER_TOP = 126
WATER_END = 139
WATER_S = WATER_TOP - TOP   # 78
WATER_E = WATER_END - TOP   # 91
SPR_S = 158 - TOP           # 110 (actor y=158..203)
SPR_E = 204 - TOP           # 156 (46 actor rows)


def _load_extractors():
    """Import ROM/image extractors lazily so finalize_training_v6 stays stdlib-only."""
    global np, Image, capture, perfect_lookup, resource
    global Memory, CPU, render, profile_pixels, NES_RGB, rgb_to_uzebox332
    global append_loop, append_round_card, card_pixels, changes, AudioMem, AudioCPU, encode_audio
    import numpy as np
    from PIL import Image
    from capture_training_layers import capture
    from build_crowd_assets import perfect_lookup
    from probe_128k_round_buffers import resource
    from screen_capture import Memory, CPU, render, profile_pixels, NES_RGB, rgb_to_uzebox332
    from pack_scene_loop import append_loop
    from round_card_assets import append as append_round_card, card_pixels
    from build_bout_intros import changes
    from extract_playable_audio import Memory as AudioMem, encode as encode_audio
    from mini6502 import CPU as AudioCPU

# Exact NES water perspective ramp across y=126..138 (7.5 px/s -> 60 px/s)
WATER_SPEEDS_PXS = (7.5, 7.5, 15.0, 15.0, 22.5, 22.5, 30.0, 30.0, 37.5, 45.0, 45.0, 60.0, 60.0)

# NES $AE08 rainbow palette cycle for Dream Fight & Title Bout ($ADDA)
NES_RAINBOW = (0x38, 0x29, 0x3A, 0x2B, 0x3C, 0x21, 0x32, 0x23, 0x34, 0x25, 0x36, 0x27)


def row_shift_triplets(y_abs: int, job: int) -> int:
    if y_abs < WATER_TOP:
        return (job // 6) % 80          # 3 px / 24 frames = 7.50 px/s (exact NES band 0)
    if y_abs < WATER_END:
        spd = WATER_SPEEDS_PXS[y_abs - WATER_TOP]
        return int(job * spd // 45) % 80  # 3 px per (45/spd) jobs = spd px/s
    return (job * 2) % 80               # 6 px / 4 frames = 90.00 px/s (exact NES band 9)


def render_push_start_box(rom_bytes: bytes) -> np.ndarray:
    """Render an authentic NES black sky box with white 'PUSH START.' using NES CHR tiles."""
    chr_rom = rom_bytes[131088:]
    text = 'PUSH START.'
    # Box: 20 rows tall (y=4..23 in 160-row training frame -> NES y=52..71, pure sky),
    # 120 pixels wide (40 triplets, centered at x=60..179 -> triplets 20..59).
    box_h, box_w = 20, 120
    img = np.zeros((box_h, box_w), dtype=np.uint8)  # 0 = black RGB332
    x = (box_w - len(text) * 8) // 2
    y = 6
    for ch in text:
        if 'A' <= ch <= 'Z':
            tile = ord(ch) - 65 + 11
        elif ch == '.':
            tile = 0x27
        else:
            tile = 255
        if tile != 255:
            for dy in range(8):
                bits = chr_rom[tile * 16 + dy] | chr_rom[tile * 16 + dy + 8]
                for dx in range(8):
                    if bits & (128 >> dx):
                        img[y + dy, x + dx] = 255  # white RGB332
        x += 8
    return img


def build_training_base(base_cart: bytes, rom_bytes: bytes, res_idx: int, match: int):
    """Build unfinalized TRL3 training base (exact NES speeds, 15 Hz, 384 jobs + PUSH START)."""
    old_r = resource(base_cart, res_idx)
    old_audio = struct.unpack_from('<H', old_r, 8)[0]
    audio_bytes = old_r[old_audio:37376]
    assert len(audio_bytes) == 6656

    bg, frames = capture(match)
    poses = list(dict.fromkeys((rgb, mask) for _, rgb, mask in frames))
    timeline = [poses.index((rgb, mask)) for _, rgb, mask in frames]
    # Verify actor bounds strictly within SPR_S..SPR_E
    for _, mask in poses:
        for y in range(TOP, TOP + HEIGHT):
            r = y - TOP
            if r < SPR_S or r >= SPR_E:
                assert not any(mask[y * 240:(y + 1) * 240]), (res_idx, y)

    sprite_colors = {v for rgb, mask in poses for v, m in zip(rgb, mask) if m}
    near_colors = set(bg[(TOP + SPR_S) * 240:(TOP + SPR_E) * 240])
    transparent = next(c for c in sorted(near_colors - sprite_colors))
    colors = [transparent] + sorted((near_colors | sprite_colors) - {transparent})
    assert len(colors) <= 16
    ids = {c: i for i, c in enumerate(colors)}

    background = np.array([ids.get(c, 0) for c in bg], dtype=np.uint16).reshape(224, 240)[TOP:TOP + HEIGHT]
    bg_rgb = np.frombuffer(bg, dtype=np.uint8).reshape(224, 240)[TOP:TOP + HEIGHT]

    # Include triplets needed for the "PUSH START." black/white box in fixed!
    box_img = render_push_start_box(rom_bytes)
    box_triplets = {bytes(box_img[y, x:x + 3]) for y in range(box_img.shape[0]) for x in range(0, box_img.shape[1], 3)}
    fixed = sorted({bytes(bg_rgb[y, x:x + 3]) for y in range(HEIGHT) for x in range(0, 240, 3)} | box_triplets)

    sprites = [
        np.array([ids[c] if m else 0 for c, m in zip(rgb, mask)], dtype=np.uint16).reshape(224, 240)[TOP:TOP + HEIGHT]
        for rgb, mask in poses
    ]

    # Pack profiles ONLY for visited (pose, near_phase) pairs across the 385 jobs,
    # keeping consecutive jobs in the same profile whenever <= 256 triplets fit
    # so profile switches (and palette-copy commands) drop dramatically!
    n_jobs = 385
    visited_order = []
    visited_keys = {}
    max_keys = 0
    for j in range(n_jobs):
        p_i = timeline[j % len(timeline)]
        n_phase = (j * 2) % 80
        pair = (p_i, n_phase)
        visited_order.append(pair)
        if pair not in visited_keys:
            rolled = np.roll(background[SPR_S:SPR_E], n_phase * 3, axis=1)
            image = np.where(sprites[p_i][SPR_S:SPR_E], sprites[p_i][SPR_S:SPR_E], rolled)
            keys = {bytes(colors[int(v)] for v in row) for row in np.unique(image.reshape(-1, 3), axis=0)} | set(fixed)
            max_keys = max(max_keys, len(keys))
            assert len(keys) <= 256, (res_idx, len(keys))
            visited_keys[pair] = keys

    # First-fit-decreasing to minimize number of profiles, then assign each job to the
    # previous job's profile whenever it fits to minimize runtime palette switches!
    groups = []
    for pair, keys in sorted(visited_keys.items(), key=lambda x: (-len(x[1]), sorted(x[1]))):
        fits = [i for i, g in enumerate(groups) if len(g | keys) <= 256]
        g = min(fits, key=lambda i: len(keys - groups[i])) if fits else len(groups)
        if g == len(groups):
            groups.append(set())
        groups[g] |= keys

    job_profiles = []
    cur_g = None
    for pair in visited_order:
        keys = visited_keys[pair]
        if cur_g is not None and keys <= groups[cur_g]:
            job_profiles.append(cur_g)
        else:
            # Pick the group that maximizes how many upcoming consecutive jobs also fit!
            cands = [i for i, g in enumerate(groups) if keys <= g]
            assert cands
            cur_g = cands[0]
            best_run = -1
            pos = len(job_profiles)
            for ci in cands:
                run = 0
                while pos + run < n_jobs and visited_keys[visited_order[pos + run]] <= groups[ci]:
                    run += 1
                if run > best_run:
                    best_run = run
                    cur_g = ci
            job_profiles.append(cur_g)

    packed = lambda a: bytes(((a[:, 0::2] << 4) | a[:, 1::2]).astype(np.uint8).ravel())
    output = bytearray(1360) + packed(background[SPR_S:SPR_E])  # 46 * 120 = 5520 B
    bg_rows = len(output)
    output += bytes(HEIGHT * 2)
    bg_pool_start = len(output)
    bg_ids = np.empty((HEIGHT, 80), dtype=np.uint8)
    for y in range(HEIGHT):
        row = bytes(fixed.index(bytes(bg_rgb[y, x:x + 3])) for x in range(0, 240, 3))
        bg_ids[y] = list(row)
        doubled = row + row[:79]
        at = output.find(doubled, bg_pool_start)
        if at < 0:
            at = len(output)
            output += doubled
        struct.pack_into('<H', output, bg_rows + y * 2, at)
    output += bytes((-len(output)) % 512)

    audio_off = len(output)
    output += audio_bytes
    row_tables = len(output)
    output += bytes(len(poses) * (SPR_E - SPR_S) * 4)
    row_pool = {}
    for p_i, sp in enumerate(sprites):
        for y in range(SPR_S, SPR_E):
            occ = np.flatnonzero(sp[y])
            addr = left = count = 0
            if len(occ):
                left = int(occ[0]) // 3
                count = int(occ[-1]) // 3 + 1 - left
                px = sp[y, left * 3:(left + count) * 3]
                if len(px) & 1:
                    px = np.append(px, 0)
                row = bytes(((px[0::2] << 4) | px[1::2]).astype(np.uint8))
                if row not in row_pool:
                    row_pool[row] = len(output)
                    output += row
                addr = row_pool[row]
            struct.pack_into('<HBB', output, row_tables + (p_i * (SPR_E - SPR_S) + y - SPR_S) * 4, addr, left, count)

    profiles_off = len(output)
    palettes = []
    # Put ALL triplets shared across every profile first so profile switches only
    # patch the small differing tail (<= 128 entries -> 3 commands instead of 6!).
    common_extra = sorted(set.intersection(*groups) - set(fixed)) if len(groups) > 1 else []
    common_order = fixed + common_extra
    for keys in groups:
        order = common_order + sorted(keys - set(common_order))
        assert len(order) <= 256
        codes = {triple: i for i, triple in enumerate(order)}
        entries = {(ids[t[0]] << 8) | (ids[t[1]] << 4) | ids[t[2]]: code for t, code in codes.items() if all(c in ids for c in t)}
        output += perfect_lookup({key: (code - 64) & 255 for key, code in entries.items()})
        palette = bytearray(768)
        for triple, code in codes.items():
            for ch, col in enumerate(triple):
                palette[ch * 256 + code] = col
        output += palette
        palettes.append(palette)

    # Encode PUSH START box rows using fixed indices (identical across ALL profiles!)
    box_codes = []
    for y in range(box_img.shape[0]):
        box_codes.append(bytes(fixed.index(bytes(box_img[y, x:x + 3])) for x in range(0, box_img.shape[1], 3)))

    jobs_base = len(output)
    # Build metadata blob needed by finalize_training_v6() at link time
    meta = dict(
        res_idx=res_idx,
        match=match,
        bg_rows=bg_rows,
        audio_off=audio_off,
        row_tables=row_tables,
        profiles_off=profiles_off,
        jobs_base=jobs_base,
        poses=len(poses),
        profiles=len(groups),
        max_triplets=max_keys,
        colors=len(colors),
        fixed_count=len(common_order),
        timeline=timeline,
        job_profiles=job_profiles,
        box_codes=[list(r) for r in box_codes],
        bg_ids=bg_ids.tolist(),
    )
    output[:4] = b'PSC2'
    struct.pack_into('<I', output, 4, len(output))
    struct.pack_into('<HBB', output, 8, audio_off, 5, 26)
    struct.pack_into('<2H', output, 272, bg_rows, jobs_base)
    output[284:288] = b'TRL3'
    output[512:1280] = palettes[job_profiles[0]]
    return bytes(output), meta


def finalize_training_v6(base_raw: bytes, meta: dict, symbols: dict) -> bytes:
    """Finalize TRL3 training scene with locked-15Hz 4-buffer sky pre-draw.

    Bank-1 holds four 12,800B framebuffers (0, 12800, 25600, 38400 = 51,200 B).
    While one pair ping-pongs display for 6 jobs (24 frames), the off-screen pair
    receives staggered 34..39-row sky pre-draws for the next far shift (opcode 65530).
    Every job renders at most 39 sky + 78 active rows (~3.45 VBlanks < 4 VSyncs).

    TrainingRow60.s state layout (at core.ram + 512):
      Y+6..7:   bgrows  (loaded once into 0x0400 at row 0)
      Y+8..9:   sprite
      Y+10..11: lookup
      Y+12:     far (0..79)
      Y+13:     near (0..79)
      Y+14..15: near_bg (auto-init 1360 at row 110)
      Y+16..17: back (buf*12800 + row*80)
      Y+18:     row
      Y+19:     end
      core+512+53..65: water_shifts[0..12] (13 B)
    """
    bg_rows = meta['bg_rows']
    row_tables = meta['row_tables']
    profiles_off = meta['profiles_off']
    jobs_base = meta['jobs_base']
    timeline = meta['timeline']
    job_profiles = meta['job_profiles']
    box_codes = [bytes(r) for r in meta['box_codes']]

    output = bytearray(base_raw[:jobs_base])
    locations = {}

    def data(value: bytes) -> int:
        value = bytes(value)
        if value not in locations:
            locations[value] = len(output)
            output.extend(value)
        return locations[value]

    palette_addr = symbols['po_palette'] & 65535
    core_addr = symbols['core'] & 65535
    bgrows_dst = 0x8000 + (core_addr + 512 + 6 - palette_addr)    # Y+6..7 (2 B)
    spr_lkp_dst = 0x8000 + (core_addr + 512 + 8 - palette_addr)   # Y+8..11 (4 B)
    act_dst = 0x8000 + (core_addr + 512 + 12 - palette_addr)      # Y+12..16 (5 B: near,back,row,end)
    span_dst = 0x8000 + (core_addr + 512 + 13 - palette_addr)     # Y+13..16 (4 B: back,row,end) or +17 (+far)
    water_dst = 0x8000 + (core_addr + 512 + 53 - palette_addr)    # Y+53..65 (13 B)

    def ram(name: str) -> int:
        return 0x8000 + ((symbols[name] & 65535) - palette_addr)

    def cmd_w(dst: int, payload: bytes) -> bytes:
        return struct.pack('<HBH', dst, len(payload), data(payload))

    def cmd_span(buf: int, r0: int, r1: int, opcode: int, far_val=None) -> bytes:
        back_addr = buf * HEIGHT * 80 + r0 * 80
        if far_val is None:
            payload = struct.pack('<HBB', back_addr, r0, r1)
        else:
            payload = struct.pack('<HBBB', back_addr, r0, r1, far_val)
        return cmd_w(span_dst, payload) + struct.pack('<H', opcode)

    # Generate 385 jobs: tick 0, 4, 8, ..., 1536 (25.6 s, exact NES 192-px skyline stop!)
    n_jobs = len(job_profiles)
    prev_water = None
    prev_lookup = None
    prev_far = None
    events = []
    final_back = 0

    for j in range(n_jobs):
        tick = j * 4
        cyc = j // 6
        phase = j % 6
        active_pair = (0, 1) if (cyc & 1) == 0 else (2, 3)
        off_pair = (2, 3) if (cyc & 1) == 0 else (0, 1)
        buf = active_pair[j & 1]
        back = buf * HEIGHT * 80
        final_back = back
        near_step = row_shift_triplets(TOP + SPR_S, j)
        near = (-near_step) % 80
        water = bytes((-row_shift_triplets(TOP + r, j)) % 80 for r in range(WATER_S, WATER_E))
        pose = timeline[j % len(timeline)]
        sprite = row_tables + pose * (SPR_E - SPR_S) * 4
        prof = job_profiles[j]
        lookup = profiles_off + prof * 1088

        cmds = []
        if j == 0:
            far0 = (-row_shift_triplets(TOP, 0)) % 80
            cmds.append(cmd_w(bgrows_dst, struct.pack('<H', bg_rows)))
            cmds.append(cmd_span(0, 0, WATER_S, 65530, far_val=far0))
            prev_far = far0
            cmds.append(cmd_span(1, 0, WATER_S, 65530))
            cmds.append(cmd_span(2, 0, 5, 65530))
            cmds.append(cmd_span(3, 0, 5, 65530))
            for b in range(4):
                cmds.append(cmd_w(act_dst, struct.pack('<BHBB', near, b * HEIGHT * 80 + SPR_E * 80, SPR_E, HEIGHT)) + struct.pack('<H', 65530))

        # Staggered off-screen sky pre-draw for next 6-job cycle (phases 0..3):
        if phase < 4 and (cyc + 1) * 6 < n_jobs:
            next_far = (-row_shift_triplets(TOP, (cyc + 1) * 6)) % 80
            pre_buf = off_pair[phase >> 1]
            r0, r1 = (5, 39) if (phase & 1) == 0 else (39, WATER_S)
            if prev_far != next_far:
                cmds.append(cmd_span(pre_buf, r0, r1, 65530, far_val=next_far))
                prev_far = next_far
            else:
                cmds.append(cmd_span(pre_buf, r0, r1, 65530))

        # Active buffer update: rows 78..155 (78 rows = water + near + actors)
        cmds.append(cmd_w(spr_lkp_dst, struct.pack('<HH', sprite, lookup)))
        if prev_water != water:
            cmds.append(cmd_w(water_dst, water))
            prev_water = water
        cmds.append(cmd_w(act_dst, struct.pack('<BHBB', near, back + WATER_S * 80, WATER_S, SPR_E)) + struct.pack('<H', 65531))

        if prev_lookup != lookup:
            fc = meta.get('fixed_count', 0) if j > 0 else 0
            tail = 256 - fc
            for ch in range(3):
                base_ch = ch * 256 + fc
                rem = tail
                pos = 0
                while rem > 0:
                    chunk = min(128, rem)
                    cmds.append(struct.pack('<HBH', 0x8000 + base_ch + pos, chunk, lookup + 320 + base_ch + pos))
                    pos += chunk
                    rem -= chunk
            prev_lookup = lookup

        cmds.append(cmd_w(ram('po_scene_offset'), struct.pack('<H', back)))
        if j == 0:
            assert (symbols['render_lines_count'] & 65535) == (symbols['first_render_line'] & 65535) + 1
            cmds.append(cmd_w(ram('po_scene_bank'), b'\x01'))
            cmds.append(cmd_w(ram('first_render_line'), bytes(((264 - HEIGHT) // 2, HEIGHT))))

        events.append((tick, cmds))

    # At tick 1560 (+24 frames after halting at 1536), draw authentic NES black box + "PUSH START."
    # directly into the displayed bank-1 front buffer (y=4..23, triplet columns 20..59)!
    box_cmds = []
    for by, brow in enumerate(box_codes):
        dst_spi = final_back + (4 + by) * 80 + 20
        box_cmds.append(struct.pack('<HBH', dst_spi, len(brow), data(brow)))
    events.append((1560, box_cmds))

    stream_off = len(output)
    assert stream_off < 65536, f'Training data pool overflow: {stream_off}'
    for idx_e, (tick, cmds) in enumerate(events):
        output += struct.pack('<H', tick) + b''.join(cmds)
        output += struct.pack('<H', 65532 if idx_e == len(events) - 1 else 65535)
    output += bytes(256)
    output += bytes((-len(output)) % 512)
    assert len(output) <= 65536, f'Training resource overflow: {len(output)} > 65536'
    struct.pack_into('<I', output, 4, len(output))
    struct.pack_into('<H', output, 256, stream_off)
    output[260:264] = b'RAW1'
    output[284:288] = b'TRL3'
    return bytes(output)


def corner_pixels(m) -> bytes:
    """Inset corner text like profile_pixels() without the cramped PUSH START prompt."""
    pixels = bytearray(render(m, crop=False))
    bg = pixels[0]
    # Shift margins (stopping left-bottom shift at x=104 so it doesn't cross center)
    for x0, x1, y0, y1, shift in ((0, 120, 0, 120, 9), (0, 104, 192, 240, 9),
                                  (152, 256, 0, 40, -9), (152, 256, 128, 240, -9)):
        for y in range(y0, y1):
            at = y * 256
            row = bytes(pixels[at + x0:at + x1])
            pixels[at + x0:at + x1] = bytes([bg]) * (x1 - x0)
            pixels[at + x0 + shift:at + x1 + shift] = row
    return bytes(pixels[y * 256 + x] for y in range(8, 232) for x in range(8, 248))


def build_corner_stage1(match: int, rn: int, rng_seed: int, card_px: bytes | None = None) -> bytes:
    """Build authentic NES between-round corner screen (stage 1) with live Doc & Opponent typing + 2A03 SFX."""
    m = Memory()
    m[0x10] = 16
    m[1] = match
    c = CPU(m)
    c.call(0xaae5)
    c.call(0xab4e)
    m[6] = rn
    m[0x3d3] = 0
    m[0] = 0xfe
    m[0x18] = rng_seed
    c.call(0xbae3, maxsteps=500000)
    c.call(0xbbc3)
    # Omit "PUSH START" ($BFF2) on Doc corner screens to keep layout uncluttered at 240px.
    m[0x10] |= 4
    c.call(0xc24a)

    am = AudioMem()
    ac = AudioCPU(am)

    def snap():
        return bytes(rgb_to_uzebox332(NES_RGB[v]) for v in corner_pixels(m))

    first = snap()
    # Prepend 1 silent audio field to match scene_wait(1) before po_age starts ticking.
    audio_states = [bytes(14)]
    typing_frames = []
    state = {'tick': 0, 'last': first}
    cache = {}

    def step_one(run_text: bool):
        state['tick'] += 1
        tick = state['tick']
        m[0x1e] = tick & 255
        m[0xF0] = 0
        ppu_dirty = False
        if run_text:
            c.call(0xbe09)
            if m[0x410] & 128:
                ppu_dirty = True
                mode = m[0x10]
                m[0x10] |= 4
                c.call(0xc24a)
                m[0x10] = mode
        c.call(0xbe1a)
        if m[0xF0]:
            am[0xF0] = m[0xF0]
        ac.pc = 0x8000
        ac.depth = 0
        for _ in range(10000):
            if not ac.step():
                break
        st = am.apu.state()
        am.apu.finish_field()
        if st[2] == 0 and st[6] == 0 and st[10] == 0 and st[13] == 0:
            st = bytes(14)
        audio_states.append(st)
        if ppu_dirty or (tick - 1) % 4 == 0 or (run_text and not m[0x4b0]):
            fr = snap()
            if fr != state['last']:
                typing_frames.append((tick, fr))
                state['last'] = fr

    # Exact NES $A88A..$A8A5 sequence: Doc ($04BE) -> 32-frame pause -> Opponent ($04BF)
    m[0x4b0] = m[0x4be]
    for _ in range(4000):
        step_one(True)
        if not m[0x4b0]:
            break
    else:
        raise AssertionError(('unfinished doc quote', match, rn))
    for _ in range(32):
        step_one(False)
    m[0x4b0] = m[0x4bf]
    for _ in range(4000):
        step_one(True)
        if not m[0x4b0]:
            break
    else:
        raise AssertionError(('unfinished opp quote', match, rn))
    for _ in range(8):
        step_one(False)

    while audio_states and audio_states[-1] == bytes(14):
        audio_states.pop()
    audio_states.append(bytes(14))
    audio_blob = struct.pack('<5H', 10, 0, 0, 0, 0) + encode_audio(audio_states, None) + bytes(17)

    # Record 480-field steady-state OAM portrait animation loop after both quotes finish
    loop_start_fr = state['last']
    loop_frames = []
    l_last = loop_start_fr
    for lt in range(1, 481):
        m[0x1e] = (state['tick'] + lt) & 255
        c.call(0xbe1a)
        if lt % 4 == 0:
            key = (bytes(m[0x480:0x4a0]) + bytes(m.banks) + bytes([m[0xa9]])
                   + b''.join(bytes(m[a:a + 4]) for a in range(0x200, 0x300, 4) if m[a] < 232))
            if key not in cache:
                cache[key] = snap()
            frame = cache[key]
            if frame != l_last:
                loop_frames.append((lt, frame))
                l_last = frame
    loop_frames.append((484, loop_start_fr))

    # Pack unified PSC2 + RND2 stage-1 (empty boxes -> typing + 2A03 SFX -> 65529 loop -> ROUND 2/3 card)
    rom = (ROOT / 'assets/punchout.nes').read_bytes()
    chr_rom = rom[131088:]

    def draw_label(buf, text, y, x):
        bg_c = buf[0]
        for ch in text:
            tile = ord(ch) - 65 + 11 if 'A' <= ch <= 'Z' else int(ch) + 1 if ch.isdigit() else 255
            for dy in range(8):
                bits = (126 if dy == 3 else 0) if ch == '-' else (chr_rom[tile * 16 + dy] | chr_rom[tile * 16 + dy + 8]) if tile != 255 else 0
                for dx in range(9):
                    buf[(y + dy) * 240 + x + dx] = 255 if dx < 8 and (bits & (128 >> dx)) else bg_c
            x += 9

    b = bytearray(first)
    stat_y, stat_x = 104, 9
    for y in range(stat_y, stat_y + 8):
        b[y * 240:y * 240 + 108] = bytes([b[0]]) * 108
    draw_label(b, '00-00 00KO', stat_y, stat_x)
    glyphs = bytearray()
    for digit in range(10):
        row = bytearray([b[0]]) * (240 * 8)
        draw_label(row, str(digit), 0, 0)
        for y in range(8):
            glyphs += row[y * 240:y * 240 + 9]
    b += bytes(240 * 8)

    def norm_fr(fr):
        out = bytearray(fr) + bytes(240 * 8)
        for y in range(stat_y, stat_y + 8):
            out[y * 240:y * 240 + 108] = b[y * 240:y * 240 + 108]
        return bytes(out)

    norm_typing = [(t, norm_fr(fr)) for t, fr in typing_frames]
    norm_loop = [(t, norm_fr(fr)) for t, fr in loop_frames]
    if card_px is None:
        card_px = card_pixels(rn)
    card_strip = card_px[8 * 240:] + bytes(8 * 240)

    triples = []
    ids = {}

    def enc_triplets(raw_bytes: bytes) -> bytes:
        res = bytearray()
        for at in range(0, len(raw_bytes), 3):
            t = raw_bytes[at:at + 3]
            tid = ids.get(t)
            if tid is None:
                tid = len(triples)
                ids[t] = tid
                triples.append(t)
            res.append(tid)
        assert len(triples) <= 256, (match, rn, len(triples))
        return bytes(res)

    init_ids = enc_triplets(bytes(b))
    glyph_ids = enc_triplets(bytes(glyphs))
    card_ids = enc_triplets(card_strip)
    assert len(init_ids) == 18560 and len(card_ids) == 17920 and len(glyph_ids) == 240

    typing_ids = [(t, enc_triplets(fr)) for t, fr in norm_typing]
    loop_ids = [(t, enc_triplets(fr)) for t, fr in norm_loop]
    assert len(triples) <= 256, (match, rn, len(triples))

    palette = bytearray(768)
    for j, t in enumerate(triples):
        for ch in range(3):
            palette[ch * 256 + j] = t[ch]

    # Layout: 512B header + 768B palette + 18560B init fb + 17920B ROUND 2/3 card = 37760B
    raw = bytearray(512) + palette + init_ids + card_ids
    assert len(raw) == 37760
    raw += bytes((-len(raw)) % 512)
    audio_off = len(raw)
    raw += audio_blob
    raw += bytes((-len(raw)) % 512)

    # Collect all change patches & build deduplicated payload pool
    typing_chs = []
    old = init_ids
    for t, now in typing_ids:
        chs = [(1280 + a, bytes(p)) for a, p in changes(old, now)]
        typing_chs.append((t, chs, now))
        old = now
    loop_chs = []
    for t, now in loop_ids:
        chs = [(1280 + a, bytes(p)) for a, p in changes(old, now)]
        loop_chs.append((t, chs, now))
        old = now

    pool = bytearray()
    offsets = {}
    all_payloads = sorted(
        {p for _, chs, _ in typing_chs + loop_chs for _, p in chs},
        key=lambda p: (-len(p), p),
    )
    for p in all_payloads:
        at = pool.find(p)
        if at < 0:
            at = len(pool)
            pool += p
        offsets[p] = at
    pool_base = len(raw)
    raw += pool
    stream_start = len(raw)
    assert stream_start < 65536, (match, rn, stream_start)

    # Build command stream:
    #   [typing events] -> 65529 <loop_start_off> 65535 -> <loop_start_off>: [loop events] -> 484 65533
    cmds = bytearray()
    for idx_e, (t, chs, _) in enumerate(typing_chs):
        cmds += struct.pack('<H', t)
        for dst, p in chs:
            cmds += struct.pack('<HBH', dst, len(p), pool_base + offsets[p])
        if idx_e == len(typing_chs) - 1:
            # 65529 (2B) + loop_off (2B) + 65535 (2B) => loop_off = stream_start + len(cmds) + 6
            loop_off = stream_start + len(cmds) + 6
            assert loop_off < 65536, (match, rn, loop_off)
            cmds += struct.pack('<HHH', 65529, loop_off, 65535)
        else:
            cmds += struct.pack('<H', 65535)
    assert stream_start + len(cmds) == loop_off
    for t, chs, _ in loop_chs:
        cmds += struct.pack('<H', t)
        for dst, p in chs:
            cmds += struct.pack('<HBH', dst, len(p), pool_base + offsets[p])
        cmds += struct.pack('<H', 65535)
    cmds += struct.pack('<HH', loop_chs[-1][0], 65533)

    raw += cmds + bytes(256)
    raw += bytes((-len(raw)) % 512)
    assert len(raw) <= 65536, (match, rn, len(raw))

    raw[:4] = b'PSC2'
    struct.pack_into('<I', raw, 4, len(raw))
    struct.pack_into('<HBB', raw, 8, audio_off, 8, 0)
    raw[13] = stat_y
    raw[14] = stat_x // 3
    raw[16:256] = glyph_ids
    struct.pack_into('<H', raw, 256, stream_start)
    raw[260:264] = b'RAW1'
    raw[284:288] = b'RND2'
    struct.pack_into('<H', raw, 288, len(raw) // 512)

    # Lossless verification of scroll card + entire typing & loop stream replay!
    assert bytes(raw[512 + v + ch * 256] for v in raw[19200:37760] for ch in range(3)) == card_px + bytes(8 * 240)
    fb = bytearray(raw[1280:19840])
    at = stream_start
    anim_start_cur = stream_start
    due = struct.unpack_from('<H', raw, at)[0]; at += 2
    for t, _, expected_ids in typing_chs:
        assert due == t
        while True:
            op = struct.unpack_from('<H', raw, at)[0]; at += 2
            if op == 65529:
                anim_start_cur = struct.unpack_from('<H', raw, at)[0]; at += 2
                continue
            if op == 65535:
                due = struct.unpack_from('<H', raw, at)[0]; at += 2
                break
            n, src = struct.unpack_from('<BH', raw, at); at += 3
            fb[op - 1280:op - 1280 + n] = raw[src:src + n]
        assert bytes(fb) == expected_ids
    assert anim_start_cur == loop_off
    for _pass in range(2):
        for t, _, expected_ids in loop_chs:
            assert due == t
            while True:
                op = struct.unpack_from('<H', raw, at)[0]; at += 2
                if op == 65535:
                    due = struct.unpack_from('<H', raw, at)[0]; at += 2
                    break
                n, src = struct.unpack_from('<BH', raw, at); at += 3
                fb[op - 1280:op - 1280 + n] = raw[src:src + n]
            assert bytes(fb) == expected_ids
        assert due == loop_chs[-1][0]
        assert struct.unpack_from('<H', raw, at)[0] == 65533
        at = anim_start_cur
        due = struct.unpack_from('<H', raw, at)[0]; at += 2

    return bytes(raw)


def build_rainbow_scene(base_cart: bytes, res_idx: int, nes_setup, loop: bool, steps: int, duration: int | None = None) -> bytes:
    """Add authentic NES $ADDA 12-color rainbow cycling (6-frame cadence) to a PSC2 scene."""
    raw = bytearray(resource(base_cart, res_idx))
    assert raw[:4] == b'PSC2' and struct.unpack_from('<H', raw, 256)[0] == 0

    # Render base & one altered frame in NES CPU to identify exact pixels owned by $048A
    m = nes_setup()
    orig_nes_color = m[0x48a]
    orig_rgb332 = rgb_to_uzebox332(NES_RGB[orig_nes_color])
    base_nes = render(m)
    m[0x48a] = 0x38 if orig_nes_color != 0x38 else 0x29
    alt_nes = render(m)
    m[0x48a] = orig_nes_color
    affected = [a != b for a, b in zip(base_nes, alt_nes)]
    assert sum(affected) > 1000, (res_idx, sum(affected))

    # Re-encode screen triplets cleanly so affected vs unaffected triplets never alias!
    # (If a triplet contains both affected and non-affected pixels, split its slots cleanly.)
    # Actually: in the existing PSC2, check which triplet IDs appear on affected pixels vs non-affected!
    base_rgb = bytes(rgb_to_uzebox332(NES_RGB[v]) for v in base_nes) + bytes(240 * 8)
    affected += [False] * (240 * 8)
    # Build triplet IDs with (rgb_tuple, affected_mask) key so cycling never touches unaffected pixels!
    triples = []
    ids = {}
    fb = bytearray()
    for at in range(0, len(base_rgb), 3):
        key = (base_rgb[at:at + 3], affected[at], affected[at + 1], affected[at + 2])
        if key not in ids:
            ids[key] = len(triples)
            triples.append(key)
        fb.append(ids[key])
    assert len(triples) <= 256, (res_idx, len(triples))

    # Keep header & audio from original resource, rebuild palette (512..1280) & fb (1280..19840)
    audio_off = struct.unpack_from('<H', raw, 8)[0]
    audio_tail = bytes(raw[audio_off:]) if audio_off else b''
    # Wait: trim trailing zero padding from audio_tail? Keep exact original length up to next 512
    out = bytearray(raw[:512])
    pal = bytearray(768)
    for i, (rgb, _, _, _) in enumerate(triples):
        for ch in range(3):
            pal[ch * 256 + i] = rgb[ch]
    out += pal + fb
    out += bytes((-len(out)) % 512)
    new_audio_off = len(out) if audio_off else 0
    out += audio_tail
    out += bytes((-len(out)) % 512)

    # Build palette-only PSC2 animation stream (12-color rainbow cycling every 6 frames!)
    rainbow_rgb = [rgb_to_uzebox332(NES_RGB[c]) for c in NES_RAINBOW]
    # Find which (ch, i) entries in the 768-byte palette vary
    pool = bytearray()
    locs = {}

    def data(val: bytes) -> int:
        val = bytes(val)
        if val not in locs:
            locs[val] = len(pool)
            pool.extend(val)
        return locs[val]

    def pal_for_color(c332: int) -> bytes:
        p = bytearray(pal)
        for i, (_, m0, m1, m2) in enumerate(triples):
            if m0:
                p[i] = c332
            if m1:
                p[256 + i] = c332
            if m2:
                p[512 + i] = c332
        return bytes(p)

    # Coalesce changed palette bytes into short spans
    def pal_spans(p_old: bytes, p_new: bytes):
        spans = []
        i = 0
        while i < 768:
            if p_old[i] == p_new[i]:
                i += 1
                continue
            j = i + 1
            while j < 768 and j - i < 120:
                # Merge gaps <= 4 bytes
                if p_old[j] != p_new[j]:
                    j += 1
                else:
                    k = j
                    while k < 768 and p_old[k] == p_new[k] and k - j < 4:
                        k += 1
                    if k < 768 and p_old[k] != p_new[k] and k - i < 120:
                        j = k + 1
                    else:
                        break
            spans.append((i, p_new[i:j]))
            i = j
        return spans

    events = []
    cur = bytes(pal)
    for s in range(steps):
        tick = (s + 1) * 6
        nxt = pal_for_color(rainbow_rgb[s % len(rainbow_rgb)])
        spans = pal_spans(cur, nxt)
        events.append((tick, [(0x8000 + off, payload) for off, payload in spans]))
        cur = nxt
    if loop:
        # Return to initial palette at loop seam
        spans = pal_spans(cur, bytes(pal))
        events.append(((steps + 1) * 6, [(0x8000 + off, payload) for off, payload in spans]))

    pool_base = len(out)
    # Populate pool
    encoded_events = []
    for tick, ops in events:
        e = bytearray(struct.pack('<H', tick))
        for dst, payload in ops:
            off = data(payload)
            e += struct.pack('<HBH', dst, len(payload), pool_base + off)
        encoded_events.append(bytes(e))

    out += pool
    stream_off = len(out)
    assert stream_off < 65536
    for idx_e, e in enumerate(encoded_events):
        out += e
        if idx_e == len(encoded_events) - 1:
            out += struct.pack('<H', 65533 if loop else 65532)
        else:
            out += struct.pack('<H', 65535)
    out += bytes(256)
    out += bytes((-len(out)) % 512)
    assert len(out) < 65536
    struct.pack_into('<I', out, 4, len(out))
    struct.pack_into('<H', out, 8, new_audio_off)
    if duration is not None:
        out[12] = duration
    struct.pack_into('<H', out, 256, stream_off)
    return bytes(out)


def _build_corner_worker(arg):
    m_i, rn_i, sd_i, cp = arg
    _load_extractors()
    return m_i, rn_i, sd_i, build_corner_stage1(m_i, rn_i, sd_i, card_px=cp)


def main():
    _load_extractors()
    OUT.mkdir(parents=True, exist_ok=True)
    base_cart = BASE_UZE.read_bytes()
    rom_bytes = (ROOT / 'assets/punchout.nes').read_bytes()

    report = dict(training=[], corners=[], rainbow=[])

    # 1. Training scenes 22 & 23
    for res_idx, match in ((22, 2), (23, 6)):
        base_raw, meta = build_training_base(base_cart, rom_bytes, res_idx, match)
        (OUT / f'training-{res_idx}.base.bin').write_bytes(base_raw)
        (OUT / f'training-{res_idx}.meta.json').write_text(json.dumps(meta) + '\n')
        summary = {k: v for k, v in meta.items() if k not in ('bg_ids', 'box_codes', 'job_map', 'timeline')}
        report['training'].append(summary)
        print('TRAINING BASE:', summary, flush=True)

    # 2. Between-round corner stage-1 prefixes (Round 2: 53..66, Round 3: 67..80)
    r3_seeds = [9, 9, 9, 9, 11, 9, 9, 9, 9, 9, 9, 9, 9, 9]
    cards_cache = {2: card_pixels(2), 3: card_pixels(3)}
    import concurrent.futures
    tasks = [
        (match, rn, seed, cards_cache[rn])
        for match in range(14)
        for rn, seed in ((2, 0), (3, r3_seeds[match]))
    ]
    # Note: multiprocessing forks on Linux cleanly; run with 6 workers for ~5x speedup.
    with concurrent.futures.ProcessPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(_build_corner_worker, tasks))
    for match, rn, seed, stage1 in results:
        res_idx = (53 if rn == 2 else 67) + match
        (OUT / f'corner-{res_idx}.stage1.bin').write_bytes(stage1)
        report['corners'].append(dict(res=res_idx, match=match, round=rn, seed=seed, bytes=len(stage1)))
        if match == 0:
            pal = stage1[512:1280]
            rgb = bytes(pal[c * 256 + v] for v in stage1[1280:19840] for c in range(3))
            im = Image.new('RGB', (240, 232))
            im.putdata([((v & 7) * 255 // 7, ((v >> 3) & 7) * 255 // 7, (v >> 6) * 85) for v in rgb])
            im.save(OUT / f'preview-m00-r{rn}.png')
    for match in range(14):
        r2b = next(r['bytes'] for r in report['corners'] if r['match'] == match and r['round'] == 2)
        r3b = next(r['bytes'] for r in report['corners'] if r['match'] == match and r['round'] == 3)
        print(f'CORNERS M{match:02d}: R2={r2b}B R3={r3b}B', flush=True)

    # 3. Rainbow cycling scenes: Dream Fight (25) & Title Bouts (110, 111, 112)
    def setup_dream():
        m = Memory(); m[0x10] = 16; m[1] = 13; c = CPU(m)
        c.call(0xaae5); c.call(0xab4e); m[6] = 1; m[0x3d3] = 0; m[0] = 0xfe
        c.call(0xb88a, maxsteps=500000)
        return m

    dream = build_rainbow_scene(base_cart, 25, setup_dream, loop=True, steps=12)
    (OUT / 'scene-25.bin').write_bytes(dream)
    report['rainbow'].append(dict(res=25, name='dream', bytes=len(dream), loop=True))
    print('RAINBOW 25 (dream):', len(dream), 'B', flush=True)

    for idx_tb, match in ((110, 2), (111, 6), (112, 12)):
        def make_tb(m_i=match):
            m = Memory(); m[0x10] = 16; m[1] = m_i; c = CPU(m)
            c.call(0xaae5); c.call(0xab4e); m[6] = 1; m[0x3d3] = 1; m[0] = 0xfe
            c.call(0xb957, maxsteps=500000)
            for y in range(1, 4):
                m[0x6bf + y] = m[0xa1ba + y]
            for _ in range(500):
                c.call(0xbdb1)
                if m[0x15]:
                    break
            for at in range(0x200, 0x300, 4):
                m[at] = 248
            return m
        # Title Bout fanfare is 313 frames (5.22s): hold 6s (360f, 60 rainbow steps) so music completes.
        tb = build_rainbow_scene(base_cart, idx_tb, make_tb, loop=False, steps=60, duration=6)
        (OUT / f'scene-{idx_tb}.bin').write_bytes(tb)
        report['rainbow'].append(dict(res=idx_tb, name=f'title-bout-{match}', bytes=len(tb), loop=False))
        print(f'RAINBOW {idx_tb} (title-bout-{match}):', len(tb), 'B', flush=True)

    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('DONE build_flow_assets_60fps.py', flush=True)


if __name__ == '__main__':
    main()
