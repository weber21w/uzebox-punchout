#!/usr/bin/env python3
"""Build merged v8 Title + instant Opening Glove Punch scene (Scene 14).

Combines the clean Title screen (opponent + lag comp 0..4 menu, no helper text),
both audio tracks (Track 0 = Title BGM, Track 1 = Shimmer + Glove Punch SFX),
and the full lockstep 60 FPS shimmer + 4-frame glove punch + "LET'S KEEP IT CLEAN!"
animation inside a single Bank-0 PSC2 resource (<= 64 KiB, <= 256 triplet slots).

Pressing START on Title triggers the shimmer + glove punch on the very next frame
with 0 ms SD load stall, and frees resource slot 113 for the Attract/TAS tape.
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
from build_v8_opening_scene import capture_exact_nes
from extract_playable_audio import encode, extract

OUT_DIR = ROOT / 'build/v8-assets/scenes'
ROM = (ROOT / 'assets/punchout.nes').read_bytes()
CHR = ROM[131088:]

NAMES = (
    'GLASS JOE', 'VON KAISER', 'PISTON HONDA 1', 'DON FLAMENCO 1',
    'KING HIPPO', 'GREAT TIGER', 'BALD BULL 1', 'PISTON HONDA 2',
    'SODA POPINSKI', 'BALD BULL 2', 'DON FLAMENCO 2', 'MR SANDMAN',
    'SUPER MACHO MAN', 'MIKE TYSON',
)

SLOT_MENU_WHITE = 32  # Virtual PPU palette slot: white (255) on Title/shimmer, cyan (pal[0]) at t>=79


def draw_label_slots(buf: bytearray, text: str, y: int, fg_slot: int = SLOT_MENU_WHITE, bg_slot: int = 0, x=None):
    if x is None:
        x = (240 - len(text) * 9) // 2
    for ch in text:
        tile = ord(ch) - 65 + 11 if 'A' <= ch <= 'Z' else int(ch) + 1 if ch.isdigit() else 255
        for dy in range(8):
            if ch == '-':
                bits = 126 if dy == 3 else 0
            elif ch == ':':
                bits = 24 if dy in (2, 5) else 0
            elif tile == 255:
                bits = 0
            else:
                bits = CHR[tile * 16 + dy] | CHR[tile * 16 + dy + 8]
            for dx in range(9):
                buf[(y + dy) * 240 + x + dx] = fg_slot if (dx < 8 and (bits & (128 >> dx))) else bg_slot
        x += 9


def build():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_frames, punch_audio = capture_exact_nes()

    # Build Title bottom menu (y=128..231) in virtual slot space so every
    # white menu pixel uses SLOT_MENU_WHITE (white for t<79, cyan for t>=79).
    menu_rows = bytearray(240 * 232)
    draw_label_slots(menu_rows, 'SELECT FIGHT', 128)
    draw_label_slots(menu_rows, '01 GLASS JOE', 152)
    draw_label_slots(menu_rows, 'LAG COMP: 0', 168)

    # Pre-build the 19 dynamic title_choice strips (14 opponents + 5 lag comp 0..4)
    menu_strips = bytearray()
    for fight, name in enumerate(NAMES):
        row = bytearray(240 * 8)
        draw_label_slots(row, f'{fight + 1:02} {name}', 0)
        menu_strips += row
    for lag in range(5):
        row = bytearray(240 * 8)
        draw_label_slots(row, f'LAG COMP: {lag}', 0)
        menu_strips += row

    frames = []
    for frame_time, sl, pal332, expected_rgb in raw_frames:
        nsl = bytearray(sl)
        npal = bytearray(pal332) + bytes([255 if frame_time < 79 else pal332[0]])
        if frame_time < 79:
            # Replace NES title bottom menu (y=128..231) with clean Uzebox menu
            nsl[128 * 240:232 * 240] = menu_rows[128 * 240:232 * 240]
            exp = bytes(npal[v] for v in nsl)
        else:
            # At t>=79 (cyan flash + 4-frame glove punch + Keep It Clean),
            # preserve menu_rows slots wherever NES pixel is cyan background (0)
            # so menu text vanishes instantaneously via po_palette (0 SPI pixel writes!).
            for i in range(128 * 240, 232 * 240):
                if nsl[i] == 0 and menu_rows[i] == SLOT_MENU_WHITE:
                    nsl[i] = SLOT_MENU_WHITE
            exp = expected_rgb
            assert bytes(npal[v] for v in nsl) == exp, f'Virtual-slot mismatch at t={frame_time}'
        frames.append((frame_time, bytes(nsl), bytes(npal), exp))

    # Collect all unique 3-pixel slot triples across all frames + all 19 menu strips
    shimmer_pals = [pal for t, _, pal, _ in frames if t < 78]
    changing_slots = {
        s for s in range(len(frames[0][2]))
        if len({pal[s] for pal in shimmer_pals}) > 1
    }
    triple_set = {sl[a:a + 3] for _, sl, _, _ in frames for a in range(0, len(sl), 3)}
    triple_set.update(bytes(menu_strips[a:a + 3]) for a in range(0, len(menu_strips), 3))
    all_slot_triples = sorted(
        triple_set,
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

    menu_pix = bytes(slot_to_idx[bytes(menu_strips[a:a + 3])] for a in range(0, len(menu_strips), 3))
    assert len(menu_pix) == 19 * 640

    base = None
    old_pal = bytes(768)
    old_pix = None
    events = []
    frame_stats = []

    for frame_time, sl, pal332, expected_rgb in frames:
        pal_tbl = build_pal_table(pal332)
        pix = bytes(slot_to_idx[sl[a:a + 3]] for a in range(0, len(sl), 3))
        recon = bytes(pal_tbl[c * 256 + v] for v in pix for c in range(3))
        assert recon == expected_rgb, f'Palette-slot reconstruction mismatch at t={frame_time}'

        if base is None:
            base = bytearray(512) + pal_tbl + pix
            frame_stats.append({'t': frame_time, 'pal_bytes': 768, 'pix_bytes': len(pix), 'spans': 0})
        else:
            pal_chgs = list(changes(old_pal, pal_tbl, gap=24))
            pix_chgs = list(changes(old_pix, pix, gap=6))
            events.append(frame_time)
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

    # Verify every dynamic opponent + lag combination renders clean cyan at t=79 and clean text at t=87!
    pal0 = build_pal_table(frames[0][2])
    pal79 = build_pal_table(frames[-2][2])  # glove frame 4 (cyan bg)
    assert all(pal79[c * 256 + v] == frames[-2][2][0] for v in set(menu_pix) for c in range(3)), (
        'Dynamic menu strips must vanish completely into cyan at t>=79!'
    )

    events.extend((len(punch_audio), (65534, None)))

    # Layout:
    #   0..511       : PSC2 header
    #   512..1279    : initial 768-byte palette
    #   1280..19839  : 18560-byte base Title screen
    #   19840..19967 : pad to 512 (19968)
    #   19968..32127 : 19 * 640 = 12160-byte title_choice menu strips (14 opp + 5 lag)
    #   32128..32255 : pad to 512 (32256)
    #   audio_at     : 2-track audio blob (Track 0 = Title BGM song 12, Track 1 = Opening Punch SFX)
    #   pool_at      : animation payload pool
    #   stream_at    : animation event stream
    base += bytes((-len(base)) % 512)
    assert len(base) == 19968
    base += menu_pix
    base += bytes((-len(base)) % 512)

    title_states, title_loop = extract(12)
    track0 = encode(title_states, title_loop)
    track1 = encode(punch_audio, None)
    audio_at = len(base)
    audio_blob = struct.pack('<5H', 10, 10 + len(track0), 0, 0, 0) + track0 + track1 + bytes(17)
    base += audio_blob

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
    assert len(base) <= 65536, f'Merged Scene 14 exceeds Bank 0 (64 KiB): {len(base)}'

    base[:4] = b'PSC2'
    struct.pack_into('<I', base, 4, len(base))
    # next=4 -> Title Bout (110..112) or Profile (39+opp) directly after Keep It Clean!
    struct.pack_into('<HBB', base, 8, audio_at, 4, 12)
    struct.pack_into('<H', base, 256, stream)
    base[260:264] = b'RAW1'

    out_bin = OUT_DIR / 'scene-14.bin'
    out_bin.write_bytes(base)

    # Render preview PNG of initial Title screen
    img = Image.new('RGB', (240, 232))
    out_rgb = []
    for v in base[1280:1280 + 18560]:
        for c in range(3):
            b = pal0[c * 256 + v]
            out_rgb.append(((b & 7) * 255 // 7, ((b >> 3) & 7) * 255 // 7, (b >> 6) * 85))
    img.putdata(out_rgb)
    preview = OUT_DIR / 'scene-14-preview.png'
    img.save(preview)

    report = {
        'resource': 14,
        'bytes': len(base),
        'sha256': hashlib.sha256(base).hexdigest(),
        'unique_slot_triples': len(all_slot_triples),
        'audio_at': audio_at,
        'track0_bytes': len(track0),
        'track1_bytes': len(track1),
        'stream_at': stream,
        'duration_fields': len(punch_audio),
        'animation_frames': len(frames),
        'frame_stats': frame_stats,
        'preview': str(preview.relative_to(ROOT)),
    }
    (OUT_DIR / 'scene-14.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'BUILT {out_bin}: {len(base)} B ({len(base)//512} sectors, {65536-len(base)} B free in Bank 0), '
          f'{len(all_slot_triples)}/256 slot triples, audio@{audio_at} (t0={len(track0)}, t1={len(track1)}), stream@{stream}')
    for st in frame_stats[1:]:
        print(f"  t={st['t']:3d}: spans={st['spans']:3d} pal_bytes={st['pal_bytes']:4d} pix_bytes={st['pix_bytes']:4d}")


if __name__ == '__main__':
    build()
