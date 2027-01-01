#!/usr/bin/env python3
"""Generate continuous-head 16-row HUD overlays for all 42 entrance movies (M00..M13 x R1..R3).

Root cause fixed:
  In native 240x232 NES Punch-Out!! captures, the HUD spans rows 20..43, a 4-row black gap
  spans 44..47, the crowd spans 48..79, and the ring spans 80..223. Uzebox 192-line mode maps
  the compact HUD to y_uze=0..15 and y_nes=48..223 to y_uze=16..191 (y_uze = y_nes - 32).
  Previously:
    - Round 1 (compact_hud.crop_rgb on combined BG+OAM) kept y_nes=20..35 in y_uze=0..15,
      deleted rows 36..47 (12 full rows!) right through every opponent's face/neck, and
      painted the compact HUD bottom border across rows 12..15.
    - Rounds 2 & 3 (build_round_return_assets.py) overwrote y_uze=0..15 with the static HUD
      template, decapitating every opponent while walking out above the crowd.

Fix:
  Separate NES BG and OAM layers during exact NMI script replay:
    - Round 1: build the 16-row HUD from pure BG (exact native fades & live timer, zero ghost
      sprite pixels from y_nes=20..35), then composite OAM sprite pixels from y_nes=32..47
      directly onto y_uze=0..15 (exact continuous y_uze = y_nes - 32 alignment with y_uze=16).
    - Rounds 2 & 3: start from the existing clean static HUD + live timer in y_uze=0..15 and
      composite OAM sprite pixels from y_nes=32..47 directly onto y_uze=0..15.

Outputs compact zlib-compressed 16-row RGB332 HUD strips to build/v8-assets/entrances/
(only y_uze=0..15; rows 16..191 are verified bit-for-bit identical to default/PUNCHOUT.UZE).
"""
import argparse
import hashlib
import json
import multiprocessing as mp
import pickle
import struct
import time
import zlib
from pathlib import Path

import numpy as np

from probe_128k_round_buffers import ROOT

OUT = ROOT / 'build/v8-assets/entrances'
_PAT = None
_NES_LUT = None


def _init_chr_tables():
    global _PAT, _NES_LUT
    if _PAT is not None:
        return
    from capture_bout_intros import NES_RGB, chr_rom, rgb_to_uzebox332
    nbanks = len(chr_rom) // 4096
    chr_arr = np.frombuffer(chr_rom, dtype=np.uint8).reshape(nbanks, 256, 2, 8)
    bits = np.arange(7, -1, -1, dtype=np.uint8)
    _PAT = (((chr_arr[:, :, 0, :, None] >> bits) & 1) | (((chr_arr[:, :, 1, :, None] >> bits) & 1) << 1)).astype(np.uint8)
    _NES_LUT = np.array([rgb_to_uzebox332(NES_RGB[v & 63]) for v in range(64)], dtype=np.uint8)


# Eight arenas have sc_top=431 in NES entrances vs sc_bot=432 in live fights;
# normalizing sc_top=432 for y_nes<80 keeps HUD, crowd, and ring posts 100%
# aligned at the fight handoff while preserving exact unshifted OAM fighter heads.
SHIFTED_TOP_MATCHES = {2, 6, 7, 8, 9, 11, 12, 13}


def render_layers_fast(m, fix_sc_top: bool = False):
    """Exact numpy equivalent of capture_bout_intros.render(m), returning (bg, oam, vis, comb)."""
    _init_chr_tables()
    bg_idx = np.zeros((232, 256), dtype=np.uint8)
    bg_mask = np.zeros((232, 256), dtype=np.uint8)
    ppu = np.frombuffer(m.ppu, dtype=np.uint8)
    bank_hi = m[0x69] & 31
    wy0 = m[0x20]
    sc_top = m[0x13] + 256 * m[0x14]
    sc_bot = m[0x15] + 256 * m[0x16]
    s0y = m[0x200]
    no_split = bool(m[0x22])
    high = 0
    for y in range(232):
        scroll = sc_bot if (y > s0y and not no_split) else sc_top
        if fix_sc_top and y < 80 and scroll == 431:
            scroll = 432
        wy = y + wy0
        ty = wy >> 3
        ry = wy & 7
        s_tile = scroll >> 3
        s_fine = scroll & 7
        cols = s_tile + np.arange(33)
        nts = (cols >> 5) & 1
        txs = cols & 31
        bases = 0x2000 + (nts << 10)
        tiles = ppu[bases + ty * 32 + txs]
        attrs = ppu[bases + 960 + (ty >> 2) * 8 + (txs >> 2)]
        pals = (attrs >> (((ty & 2) << 1) | (txs & 2))) & 3
        if np.any((tiles == 253) | (tiles == 254)):
            for c_i in range(33):
                t = int(tiles[c_i])
                p = int(pals[c_i])
                row = _PAT[bank_hi if high else 0, t, ry]
                x0 = c_i * 8 - s_fine
                for dx in range(8):
                    x = x0 + dx
                    if 0 <= x < 256:
                        v = row[dx]
                        bg_idx[y, x] = (p << 2) | v if v else 0
                        bg_mask[y, x] = v
                if t in (253, 254):
                    high = t - 253
        else:
            b = bank_hi if high else 0
            rows = _PAT[b, tiles, ry]
            p_exp = pals[:, None] << 2
            px_line = np.where(rows, p_exp | rows, 0).reshape(-1)
            mk_line = rows.reshape(-1)
            bg_idx[y, :] = px_line[s_fine:s_fine + 256]
            bg_mask[y, :] = mk_line[s_fine:s_fine + 256]

    oam_idx = np.zeros((232, 256), dtype=np.uint8)
    oam_vis = np.zeros((232, 256), dtype=np.uint8)
    comb_idx = bg_idx.copy()
    height = m[0x80]
    b_a9 = m[0xa9] & 31
    for off in range(0x2fc, 0x20b, -4):
        sy, tile, attr, sx = m[off:off + 4]
        sy += 1
        if sy >= 232:
            continue
        bank = bank_hi if (height == 16 and (tile & 1)) else b_a9
        first = (tile & 254) if height == 16 else tile
        if height == 16:
            spr = np.vstack((_PAT[bank, first], _PAT[bank, first + 1]))
        else:
            spr = _PAT[bank, first]
        if attr & 128:
            spr = spr[::-1, :]
        if attr & 64:
            spr = spr[:, ::-1]
        dy_end = min(height, 232 - sy)
        dx_end = min(8, 256 - sx)
        if dx_end <= 0 or dy_end <= 0:
            continue
        sub = spr[:dy_end, :dx_end]
        vis = sub != 0
        if attr & 32:
            vis = vis & (bg_mask[sy:sy + dy_end, sx:sx + dx_end] == 0)
        if np.any(vis):
            col = (16 + ((attr & 3) << 2) + sub).astype(np.uint8)
            oam_idx[sy:sy + dy_end, sx:sx + dx_end][vis] = col[vis]
            oam_vis[sy:sy + dy_end, sx:sx + dx_end][vis] = 1
            comb_idx[sy:sy + dy_end, sx:sx + dx_end][vis] = col[vis]

    pal = _NES_LUT[np.frombuffer(bytes(m[0x480:0x4a0]), dtype=np.uint8) & 63].copy()
    pal[0:16:4] = pal[16:32:4]
    bg = pal[bg_idx[:, 8:248]].tobytes()
    oam = pal[oam_idx[:, 8:248]].tobytes()
    vis = oam_vis[:, 8:248].tobytes()
    comb = pal[comb_idx[:, 8:248]].tobytes()
    return bg, oam, vis, comb


def decode_frame_rgb(pixels: bytes, palette: bytes) -> bytes:
    pal = np.frombuffer(palette, dtype=np.uint8).reshape(3, 256)
    pix = np.frombuffer(pixels, dtype=np.uint8)
    return pal[:, pix].T.reshape(-1).tobytes()


def encode_rgb_frames(rgb_frames):
    """Encode [(due, rgb_46080), ...] into [(due, codes_15360, palette_768), ...]."""
    encoded = []
    prev_set = set()
    peak_pair = 0
    for due, rgb in rgb_frames:
        arr = np.frombuffer(rgb, dtype=np.uint8).reshape(15360, 3)
        packed = (arr[:, 0].astype(np.uint32) << 16) | (arr[:, 1].astype(np.uint32) << 8) | arr[:, 2]
        uniq, inv = np.unique(packed, return_inverse=True)
        assert len(uniq) <= 256, (due, len(uniq))
        cur_set = set(uniq.tolist())
        peak_pair = max(peak_pair, len(cur_set | prev_set))
        assert peak_pair <= 256, (due, peak_pair)
        prev_set = cur_set
        pal = np.zeros((3, 256), dtype=np.uint8)
        pal[0, :len(uniq)] = (uniq >> 16) & 255
        pal[1, :len(uniq)] = (uniq >> 8) & 255
        pal[2, :len(uniq)] = uniq & 255
        encoded.append((due, inv.astype(np.uint8).tobytes(), pal.tobytes()))
    return encoded, peak_pair


def build_one(task):
    from capture_bout_intros import CPU, IntroMemory, capture_native
    import compact_hud
    from probe_128k_round_buffers import original_frames as return_original_frames, resource
    from triplet_first_movie import original_frames as first_original_frames
    match, round_no, out_dir = task
    out_dir = Path(out_dir)
    orig_cart = (ROOT / 'default/PUNCHOUT.UZE').read_bytes()
    if round_no == 1:
        orig_frames, handoff = first_original_frames(resource(orig_cart, 82 + match))
    else:
        bundle = resource(orig_cart, (53 if round_no == 2 else 67) + match)
        movie = bundle[struct.unpack_from('<H', bundle, 288)[0] * 512:]
        orig_frames, handoff = return_original_frames(movie)

    first_tick = 4
    wanted_dues = {due for due, _, _ in orig_frames if due < handoff}

    m = IntroMemory()
    m[0x10] = 16
    m[1] = match
    c = CPU(m)
    c.call(0xaae5)
    if round_no > 1:
        if match == 0:
            snap = (ROOT / f'build/round-return-prototype/r{round_no}-before-setup.ram').read_bytes()
        else:
            snap = capture_native(match)['handoff_ram']
        m[:2048] = snap
        m[1] = match
    m[6] = round_no
    c.call(0xab58, maxsteps=500000)
    m[0xa09a:0xa09b] = b'\x60'
    m[4] = 255
    m[0x1c] = 0
    m[0x1d] = 0
    m[0x11] = 30

    rendered = {}
    extra_frames = []
    prev_a1 = None
    shift_top = match in SHIFTED_TOP_MATCHES
    max_tick = first_tick + max(wanted_dues)
    for tick in range(max_tick + 1):
        m.frame = tick
        if tick == 3:
            m[0x22] = 1
            m[0x1b] = 129
        c.push(0x7f)
        c.push(0)
        c.push(c.p)
        c.pc = 0xa008
        c.depth = 0
        for _ in range(100000):
            c.step()
            if c.pc == 0x7f00:
                break
        else:
            raise RuntimeError((match, round_no, tick, hex(c.pc)))
        due = tick - first_tick
        cur_a1 = m[0xa1]
        # M12 Super Macho Man R1 entrance: capture exact 60 FPS rapid pec-vibration
        # toggles (58 <-> 204, ~92 B/flip) at end of Ride of the Valkyries (t=214..302,
        # dt=2..3) and fanfare finale (t=670..758, dt=5) so 15 Hz sampling does not
        # alias 12 Hz -> 3 Hz!
        m12_flex = (
            match == 12 and round_no == 1 and due > 0 and due < handoff
            and ((214 <= tick <= 302) or (670 <= tick <= 758))
            and cur_a1 in (58, 204) and prev_a1 in (58, 204)
            and cur_a1 != prev_a1 and due not in wanted_dues
        )
        prev_a1 = cur_a1
        if due in wanted_dues:
            rendered[due] = render_layers_fast(m, fix_sc_top=shift_top)
        elif m12_flex:
            bg, oam, vis, comb = render_layers_fast(m, fix_sc_top=shift_top)
            base_hud = np.frombuffer(compact_hud.crop_rgb(bg)[:16 * 240], dtype=np.uint8).copy()
            o_slice = np.frombuffer(oam, dtype=np.uint8)[32 * 240:48 * 240]
            v_slice = np.frombuffer(vis, dtype=np.uint8)[32 * 240:48 * 240]
            if np.any(v_slice):
                base_hud[v_slice != 0] = o_slice[v_slice != 0]
            extra_frames.append((due, base_hud.tobytes() + comb[48 * 240:224 * 240]))

    hud_strips = []
    rgb_frames = []
    frames_with_oam_in_hud = 0
    for idx, (due, pix, pal) in enumerate(orig_frames):
        orig_rgb = decode_frame_rgb(pix, pal)
        if due == handoff:
            # Round 2/3 buffer-flip terminator duplicates the preceding frame identically.
            assert round_no > 1 and idx > 0
            prev_orig = decode_frame_rgb(orig_frames[idx - 1][1], orig_frames[idx - 1][2])
            assert orig_rgb == prev_orig, (match, round_no, due, 'non-duplicate handoff frame')
            hud_bytes = hud_strips[-1][1]
            hud_strips.append((due, hud_bytes))
            rgb_frames.append((due, hud_bytes + orig_rgb[len(hud_bytes):]))
            continue

        bg, oam, vis, comb = rendered[due]
        # Verify 100% exact pixel identity on unmodified rows!
        if shift_top:
            assert comb[80 * 240:224 * 240] == orig_rgb[48 * 240:], (
                f'Body mismatch below crowd on M{match:02} R{round_no} due={due}'
            )
        else:
            assert comb[48 * 240:224 * 240] == orig_rgb[16 * 240:], (
                f'Body mismatch below HUD on M{match:02} R{round_no} due={due}'
            )
        # Build 16-row HUD from pure NES BG for all rounds (R1, R2, R3) so R2/R3 entrance
        # movies show filled white bars and real hearts instead of the empty 256K overlay bars.
        base_hud = np.frombuffer(compact_hud.crop_rgb(bg)[:16 * 240], dtype=np.uint8).copy()

        o_slice = np.frombuffer(oam, dtype=np.uint8)[32 * 240:48 * 240]
        v_slice = np.frombuffer(vis, dtype=np.uint8)[32 * 240:48 * 240]
        if np.any(v_slice):
            frames_with_oam_in_hud += 1
            base_hud[v_slice != 0] = o_slice[v_slice != 0]
        hud_bytes = base_hud.tobytes() + (comb[48 * 240:80 * 240] if shift_top else b'')
        hud_strips.append((due, hud_bytes))
        rgb_frames.append((due, hud_bytes + orig_rgb[len(hud_bytes):]))

    if extra_frames:
        rgb_frames = sorted(rgb_frames + extra_frames, key=lambda x: x[0])
    _, peak_pair = encode_rgb_frames(rgb_frames)
    payload = dict(
        match=match,
        round=round_no,
        handoff=handoff,
        frames=hud_strips,
        extra_frames=extra_frames,
        frames_with_oam_in_hud=frames_with_oam_in_hud,
        peak_pair_triplets=peak_pair,
    )
    raw = zlib.compress(pickle.dumps(payload, protocol=4), 9)
    out_path = out_dir / f'm{match:02}-r{round_no}.hud.bin'
    out_path.write_bytes(raw)
    return dict(
        match=match,
        round=round_no,
        frames=len(hud_strips),
        handoff=handoff,
        oam_hud_frames=frames_with_oam_in_hud,
        peak_pair_triplets=peak_pair,
        bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def _clean_entrance_frame(raw_rgb: bytes) -> bytes:
    frame = bytearray(raw_rgb)
    # Strip bottom 5 rows of turnbuckle posts (y_uze=48..52, x=0..7 & 232..239)
    # using the frame's live ring-floor shade (y_uze=53, x=4) so fades stay exact
    # and nothing disappears at the entrance-to-fight handoff.
    floor_shade = frame[53 * 240 + 4]
    for y in range(48, 53):
        row_off = y * 240
        frame[row_off:row_off + 8] = bytes([floor_shade]) * 8
        frame[row_off + 232:row_off + 240] = bytes([floor_shade]) * 8
    # Match hud()'s 7px health-bar height (row 4 black border) without touching OAM heads.
    bar_col = frame[5 * 240 + 82]
    if bar_col:
        for x0, x1 in ((80, 128), (136, 184)):
            for x in range(x0, x1):
                if frame[4 * 240 + x] == bar_col and frame[3 * 240 + x] == 0:
                    frame[4 * 240 + x] = 0
    # Extend the left stamina-panel vertical black border (x=72) through rows 12, 13, 15
    # to mirror the right vertical border (x=192) without touching OAM heads.
    panel_col = frame[12 * 240 + 73]
    if panel_col and frame[10 * 240 + 72] == 0:
        for y in (12, 13, 15):
            if frame[y * 240 + 72] == panel_col:
                frame[y * 240 + 72] = 0
    return bytes(frame)


def apply_hud_fix(orig_decoded, hud_path: Path):
    """Apply cached 16-row continuous-head HUD strips and align entrance visuals to live fight."""
    orig_frames, handoff = orig_decoded
    data = pickle.loads(zlib.decompress(hud_path.read_bytes()))
    assert data['handoff'] == handoff and len(data['frames']) == len(orig_frames)
    rgb_frames = []
    for (due, pix, pal), (hdue, hud_bytes) in zip(orig_frames, data['frames']):
        assert due == hdue and len(hud_bytes) in (16 * 240, 48 * 240)
        orig_rgb = decode_frame_rgb(pix, pal)
        rgb_frames.append((due, _clean_entrance_frame(hud_bytes + orig_rgb[len(hud_bytes):])))
    for edue, eraw in data.get('extra_frames', []):
        rgb_frames.append((edue, _clean_entrance_frame(eraw)))
    rgb_frames.sort(key=lambda x: x[0])
    encoded, _ = encode_rgb_frames(rgb_frames)
    return encoded, handoff


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--matches', type=int, nargs='+', default=list(range(14)))
    p.add_argument('--rounds', type=int, nargs='+', default=[1, 2, 3])
    p.add_argument('--out', type=Path, default=OUT)
    p.add_argument('--jobs', type=int, default=min(6, mp.cpu_count() or 1))
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    tasks = [(m, rn, str(out)) for m in args.matches for rn in args.rounds]
    t0 = time.monotonic()
    if args.jobs > 1 and len(tasks) > 1:
        with mp.Pool(args.jobs) as pool:
            reports = list(pool.imap_unordered(build_one, tasks))
    else:
        reports = [build_one(t) for t in tasks]
    reports.sort(key=lambda r: (r['match'], r['round']))
    for r in reports:
        print(
            f"M{r['match']:02} R{r['round']}: frames={r['frames']:3d} handoff={r['handoff']:3d} "
            f"oam_hud={r['oam_hud_frames']:3d} peak_pair={r['peak_pair_triplets']:3d}/256 "
            f"size={r['bytes']:6d}B",
            flush=True,
        )
    summary = dict(
        passed=True,
        count=len(reports),
        max_peak_pair_triplets=max(r['peak_pair_triplets'] for r in reports),
        total_bytes=sum(r['bytes'] for r in reports),
        elapsed_s=round(time.monotonic() - t0, 2),
        reports=reports,
    )
    (out / 'manifest.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(
        f"DONE {len(reports)} movies in {summary['elapsed_s']}s: "
        f"max_peak_pair={summary['max_peak_pair_triplets']}/256, total={summary['total_bytes']} B",
        flush=True,
    )


if __name__ == '__main__':
    main()
