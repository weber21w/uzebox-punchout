#!/usr/bin/env python3
"""Build lockstep 60 FPS Scene 113 (Title START shimmer + glove punch + Keep It Clean).

Fixes two bugs in the original default/playable/SC99.DAT (build_opening_scene.py):
  1. RGB-keyed triplet palette churn: the original builder reassigned triplet
     palette indices from rendered RGB on every frame, causing pure NES palette
     shimmer frames (t=6..76) to rewrite 3,286..3,381 pixel bytes in SPI RAM
     (stalling 5 VSyncs each) and the t=78 black->cyan flash to rewrite 17,712
     pixel bytes (stalling 18 VSyncs = 300ms and crushing all 4 glove punch
     frames into a stuttered 1/0/1/1-frame mess).
     Indexing triplets by their 5-bit NES PPU palette slot triple (s0, s1, s2)
     uses only 183 / 256 slots across the ENTIRE sequence: all 15 shimmer
     frames write 0 pixel bytes in SPI RAM (pure SRAM po_palette memcpy, 0 stalls)
     and the cyan flash + glove punch frames run at exact NES 2-frame cadence!
  2. Exact NES $A48B..$A4B5 VBlank order: on the NES, WaitVBlank(1) precedes
     JSR $BC1F, so when $BC1F finishes ($04B0 -> 0), the NES immediately runs
     JSR $AF3A (palette $A0) + JSR $C850 (pose 12) before the next VBlank,
     eliminating the bogus 1-frame cyan-background-with-menu-gloves glitch.

Outputs build/v8-assets/scenes/scene-113.bin without touching frozen default/.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from build_bout_intros import changes
from capture_bout_intros import IntroMemory
from extract_playable_audio import encode
from screen_capture import CPU, NES_RGB, chr_rom, rgb_to_uzebox332

OUT_DIR = ROOT / 'build/v8-assets/scenes'


def render_slots(m: IntroMemory, initial_high: int = 0) -> tuple[bytes, bytes]:
    """Render cropped 240x232 PPU palette-slot indices (0..31) + 32-byte Uzebox332 palette."""
    palette = bytearray(m[0x480:0x4A0])
    # $AF0B uploads all 32 bytes. NES $3F10/$14/$18/$1C mirror BG entries.
    for i in range(0, 16, 4):
        palette[i] = palette[i + 16]
    banks = m.banks.copy()
    banks[1] = m[0xA9] & 31
    assert m[0x10] & 0x38 == 0x10, 'expected 8x8 sprites, high BG table'

    slots = bytearray(256 * 240)
    high = initial_high
    low = 1
    for y in range(240):
        bg = bytearray(256)
        sx_scroll = m[0x13] + 256 * m[0x14]
        sy_scroll = m[0x20] + 240 * m[0x21]
        wy = (y + sy_scroll) % 480
        for column in range(34):
            wx = ((sx_scroll // 8) + column) * 8 % 512
            logical = (wy // 240) * 2 + wx // 256
            physical = logical // 2 if m[0x12] & 1 else logical % 2
            base = 0x2000 + physical * 1024
            tx = (wx % 256) // 8
            ty = (wy % 240) // 8
            tile = m.ppu[base + ty * 32 + tx]
            attr = m.ppu[base + 960 + (ty // 4) * 8 + tx // 4]
            pal = (attr >> (((ty & 2) << 1) | (tx & 2))) & 3
            off = banks[2 + high] * 4096 + tile * 16 + wy % 8
            for dx in range(8):
                x = column * 8 + dx - (sx_scroll & 7)
                if not 0 <= x < 256:
                    continue
                bit = 7 - dx
                value = ((chr_rom[off] >> bit) & 1) | (((chr_rom[off + 8] >> bit) & 1) << 1)
                bg[x] = pal * 4 + value if value else 0
            if tile in (0xFD, 0xFE):
                high = tile - 0xFD
        row = bytearray(bg)
        owned = bytearray(256)
        selected = [i for i in range(64) if 0 <= y - (m[0x200 + i * 4] + 1) < 8][:8]
        for i in selected:
            sy, tile, attr, sx = m[0x200 + i * 4:0x204 + i * 4]
            dy = y - sy - 1
            if attr & 0x80:
                dy = 7 - dy
            off = banks[low] * 4096 + tile * 16 + dy
            if dy == 0 and tile in (0xFD, 0xFE):
                low = tile - 0xFD
            for dx in range(8):
                x = sx + dx
                if x >= 256:
                    break
                bit = dx if attr & 0x40 else 7 - dx
                value = ((chr_rom[off] >> bit) & 1) | (((chr_rom[off + 8] >> bit) & 1) << 1)
                if not value or owned[x]:
                    continue
                owned[x] = 1
                if not (attr & 0x20 and bg[x] & 3):
                    row[x] = 16 + (attr & 3) * 4 + value
        slots[y * 256:(y + 1) * 256] = row

    cropped = bytes(slots[y * 256 + x] for y in range(8, 232) for x in range(8, 248)) + bytes(240 * 8)
    pal332 = bytes(rgb_to_uzebox332(NES_RGB[v & 63]) for v in palette)
    return cropped, pal332


def capture_exact_nes():
    """Capture Scene 113 following the exact NES $A47E..$A4B5 VBlank order."""
    m = IntroMemory()
    m[0x10] = 16
    c = CPU(m)
    c.call(0xAAE5)
    c.call(0xAB4E)
    c.call(0xB6CB)
    c.a = 5
    c.call(0xBC5F)
    m[0xF2] = 128
    m[0x4B0] = 129

    frames = []
    audio = []
    cache = {}
    last_rgb = None

    def vblank():
        nonlocal last_rgb
        key = bytes(m[0x480:0x4A0]) + bytes(m.banks) + bytes(m[0x200:0x300]) + bytes(m[0x10:0x15]) + bytes([m[0xA9]])
        if key not in cache:
            sl, pal332 = render_slots(m)
            rgb = bytes(pal332[v] for v in sl)
            cache[key] = (sl, pal332, rgb)
        sl, pal332, rgb = cache[key]
        if rgb != last_rgb:
            frames.append((len(audio), sl, pal332, rgb))
            last_rgb = rgb
        m[0xA000] = 8
        c.call(0x8000)
        audio.append(m.apu.state())
        m.apu.finish_field()
        m[0xA000] = 12

    # Exact NES $A48B..$A496: WaitVBlank(1), then JSR $BC1F until $04B0 == 0
    for _ in range(256):
        vblank()
        c.call(0xBC1F)
        if not m[0x4B0]:
            break
    else:
        raise AssertionError('opening palette script did not finish')

    # Exact NES $A498..$A4AF: load cyan palette $A0 + expand glove poses 12,14,16,18 (2 fields each)
    c.x = 160
    c.call(0xAF3A)
    for pose in (12, 14, 16, 18):
        m[0xA1] = pose
        c.call(0xC850)
        vblank()
        vblank()

    # Exact NES $A4B1..$A4B5: flip nametable ("LET'S KEEP IT CLEAN!") and hold 96 fields
    m[0x14] += 1
    for _ in range(96):
        vblank()

    return frames, audio


def build():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_frames, audio = capture_exact_nes()

    # Virtualize the two menu cursor gloves (y >= 128, sprite slots >= 16) into
    # dedicated PPU palette slots 32..37 so they vanish cleanly at t=79 via
    # po_palette (0 SPI RAM pixel writes instead of 340 bytes / 65 spans!).
    sl0 = raw_frames[0][1]
    cursor_slots = sorted({
        sl0[y * 240 + x]
        for y in range(128, 232)
        for x in range(240)
        if sl0[y * 240 + x] >= 16
    })
    vmap = {s: 32 + i for i, s in enumerate(cursor_slots)}
    cursor_mask = [y >= 128 and sl0[y * 240 + x] in vmap for y in range(232) for x in range(240)]

    frames = []
    for frame_time, sl, pal332, expected_rgb in raw_frames:
        nsl = bytearray(sl)
        npal = bytearray(pal332) + bytes(len(vmap))
        if frame_time < 79:
            for orig_s, vs in vmap.items():
                npal[vs] = pal332[orig_s]
            for i, is_c in enumerate(cursor_mask):
                if is_c:
                    nsl[i] = vmap[sl[i]]
        else:
            for orig_s, vs in vmap.items():
                npal[vs] = pal332[0]  # cyan background -> instant zero-byte vanish
            for i, is_c in enumerate(cursor_mask):
                if is_c and sl[i] == 0:
                    nsl[i] = vmap[sl0[i]]
        assert bytes(npal[v] for v in nsl) == expected_rgb, f'Virtual-slot mismatch at t={frame_time}'
        frames.append((frame_time, bytes(nsl), bytes(npal), expected_rgb))

    # Collect all unique 3-pixel PPU palette-slot triples across the entire scene.
    # Sort so shimmer-changing triples are grouped tightly for compact SRAM palette memcpy spans.
    shimmer_pals = [pal for t, _, pal, _ in frames if t < 78]
    changing_slots = {
        s for s in range(len(frames[0][2]))
        if len({pal[s] for pal in shimmer_pals}) > 1
    }
    all_slot_triples = sorted(
        {sl[a:a + 3] for _, sl, _, _ in frames for a in range(0, len(sl), 3)},
        key=lambda t3: (
            0 if any(s in changing_slots for s in t3) else 1,
            t3,
        ),
    )
    assert len(all_slot_triples) <= 256, f'Too many slot triples: {len(all_slot_triples)}'
    slot_to_idx = {t3: i for i, t3 in enumerate(all_slot_triples)}

    def build_pal_table(pal332: bytes) -> bytes:
        table = bytearray(768)
        for idx, t3 in enumerate(all_slot_triples):
            table[idx] = pal332[t3[0]]
            table[256 + idx] = pal332[t3[1]]
            table[512 + idx] = pal332[t3[2]]
        return bytes(table)

    base = None
    old_pal = bytes(768)
    old_pix = None
    events = []
    frame_stats = []

    for frame_time, sl, pal332, expected_rgb in frames:
        pal_tbl = build_pal_table(pal332)
        pix = bytes(slot_to_idx[sl[a:a + 3]] for a in range(0, len(sl), 3))
        # Exact pixel-for-pixel round-trip verification against NES render
        recon = bytes(pal_tbl[c * 256 + v] for v in pix for c in range(3))
        assert recon == expected_rgb, f'Palette-slot reconstruction mismatch at t={frame_time}'

        if base is None:
            base = bytearray(512) + pal_tbl + pix
            frame_stats.append({'t': frame_time, 'pal_bytes': 768, 'pix_bytes': len(pix), 'spans': 0})
        else:
            pal_chgs = list(changes(old_pal, pal_tbl, gap=24))
            pix_chgs = list(changes(old_pix, pix, gap=6))
            events.append(frame_time)
            # Emit pixel changes before palette flip on simultaneous OAM+palette frame (t=79)
            # so old menu cursor gloves are erased before switching to the cyan background.
            for a, p in pix_chgs:
                events.append((1280 + a, bytes(p)))
            for a, p in pal_chgs:
                events.append((32768 + a, bytes(p)))
            events.append((65535, None))
            frame_stats.append({
                't': frame_time,
                'pal_bytes': sum(len(p) for _, p in pal_chgs),
                'pix_bytes': sum(len(p) for _, p in pix_chgs),
                'spans': len(pal_chgs) + len(pix_chgs),
            })
        old_pal, old_pix = pal_tbl, pix

    events.extend((len(audio), (65534, None)))

    base += bytes((-len(base)) % 512)
    audio_at = len(base)
    base += struct.pack('<5H', 10, 0, 0, 0, 0) + encode(audio, None) + bytes(17)

    pool = bytearray()
    offsets = {}
    unique_payloads = sorted(
        {e[1] for e in events if isinstance(e, tuple) and e[1] is not None},
        key=lambda p: (-len(p), p),
    )
    for p in unique_payloads:
        at = pool.find(p)
        if at < 0:
            at = len(pool)
            pool += p
        offsets[p] = at

    pool_at = len(base)
    base += pool
    stream = len(base)
    assert stream < 65536, f'anim stream offset overflow: {stream}'
    for e in events:
        if isinstance(e, int):
            base += struct.pack('<H', e)
        else:
            dst, p = e
            base += struct.pack('<H', dst)
            if p is not None:
                base += struct.pack('<BH', len(p), pool_at + offsets[p])

    base += bytes(256)
    base += bytes((-len(base)) % 512)
    base[:4] = b'PSC2'
    struct.pack_into('<I', base, 4, len(base))
    struct.pack_into('<HBB', base, 8, audio_at, 4, 0)
    struct.pack_into('<H', base, 256, stream)
    base[260:264] = b'RAW1'
    assert len(base) <= 131072, f'Scene 113 too large: {len(base)}'

    out_bin = OUT_DIR / 'scene-113.bin'
    out_bin.write_bytes(base)

    report = {
        'resource': 113,
        'bytes': len(base),
        'sha256': hashlib.sha256(base).hexdigest(),
        'duration_fields': len(audio),
        'animation_frames': len(frames),
        'unique_slot_triples': len(all_slot_triples),
        'audio_at': audio_at,
        'stream_at': stream,
        'frame_stats': frame_stats,
    }
    (OUT_DIR / 'scene-113.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"BUILT {out_bin}: {len(base)} B, {len(frames)} frames, {len(all_slot_triples)}/256 slot triples")
    for st in frame_stats[1:]:
        print(f"  t={st['t']:3d}: spans={st['spans']:3d} pal_bytes={st['pal_bytes']:4d} pix_bytes={st['pix_bytes']:4d}")


if __name__ == '__main__':
    build()
