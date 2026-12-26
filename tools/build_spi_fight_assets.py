#!/usr/bin/env python3
"""Build real POLS pixels for normal 8x8-sprite fights from a local Rev-A ROM.

These are offline asset/preview outputs, not a running Uzebox video mode.
8x16 profiles are rejected until their different split-scroll timing is traced.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from PIL import Image

import compile_spi_fight_literal_spans as pols
from compile_spi_fight_scanlines import evaluate_first_eight, sprite_top
from compile_spi_fight_latch_candidates import mmc2_trigger_for_address
from extract_chr_graphics import read_ines
from extract_fight_background import extract as extract_background
from extract_live_fight_graphics_states import read_headers, make_memory, validate_rev_a_signatures
from extract_palette_profiles import read_fight_profiles, NES_RGB, rgb_to_uzebox332
import extract_live_fight_stream_oam_sequences as traces

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 240, 224


def pattern_row(chr_rom, bank, tile, row):
    offset = bank * 4096 + tile * 16 + row
    return chr_rom[offset], chr_rom[offset + 8]


def sprite_pattern(tile, row, height, table_high=False):
    """Physical pattern address before mapper bank selection; flips done first."""
    if height == 8:
        if not 0 <= row < 8:
            raise ValueError("invalid 8x8 row")
        return (0x1000 if table_high else 0) + tile * 16 + row
    if height == 16:
        if not 0 <= row < 16:
            raise ValueError("invalid 8x16 row")
        return (tile & 1) * 0x1000 + ((tile & 0xFE) + row // 8) * 16 + row % 8
    raise ValueError("invalid sprite height")


def compose_line(background, records):
    """NES first opaque sprite owns a pixel, even when hidden behind background."""
    output = bytearray(background)
    owned = bytearray(WIDTH)
    for index, x, attr, p0, p1 in records:
        if index < 3:
            continue  # mapper/sprite-zero helpers lie outside the output crop
        for pixel in range(8):
            dx = x + pixel - 8
            bit = pixel if attr & 0x40 else 7 - pixel
            value = ((p0 >> bit) & 1) | (((p1 >> bit) & 1) << 1)
            if not 0 <= dx < WIDTH or value == 0 or owned[dx]:
                continue
            owned[dx] = 1
            if not (attr & 0x20 and background[dx] & 3):
                output[dx] = 16 + (attr & 3) * 4 + value
    return bytes(output)


class Renderer:
    def __init__(self, chr_rom, background):
        self.chr_rom = chr_rom
        self.background = background
        self.bg_cache = {}

    def prime_high_latch(self, high):
        # Normal vertical scroll is zero. After visible line 239 wraps coarse Y,
        # vertical mirroring makes the pre-render line's background fetches read
        # row zero again. Its 32 active fetches are logical columns 2..33 (the
        # first two were prefetched at the end of line 239). The offscreen FD
        # tiles therefore establish high/FD before frame-zero's two prefetches.
        # 8x8 sprite/dummy fetches use the LOW table and cannot change high.
        for i in range(2, 34):
            tile, fine_y, _ = self.background.fetch(0, i)
            trigger = mmc2_trigger_for_address(0x1000 + tile * 16 + fine_y + 8)
            if trigger:
                high = trigger - 1
        return high

    def background_line(self, y, high, high_fe):
        key = y, high, high_fe
        if key in self.bg_cache:
            return self.bg_cache[key]
        pixels = bytearray()
        for i in range(34):
            tile, fine_y, palette = self.background.fetch(y, i)
            bank = high_fe if high else 0
            p0, p1 = pattern_row(self.chr_rom, bank, tile, fine_y)
            for bit in range(7, -1, -1):
                value = ((p0 >> bit) & 1) | (((p1 >> bit) & 1) << 1)
                pixels.append(palette * 4 + value if value else 0)
            trigger = mmc2_trigger_for_address(0x1000 + tile * 16 + fine_y + 8)
            if trigger:
                high = trigger - 1  # FD=1 -> latch 0, FE=2 -> latch 1
        result = bytes(pixels[8:248]), high
        self.bg_cache[key] = result
        return result

    def render(self, oam, low_fe, high_fe, initial_low=0, initial_high=0):
        low, high = initial_low, self.prime_high_latch(initial_high)
        backgrounds, frames, shapes = [], [], []
        for y in range(HEIGHT):
            records, intervals = [], []
            for index in evaluate_first_eight(oam, y, sprite_height=8):
                _, tile, attr, x = oam[index * 4:index * 4 + 4]
                row = y - sprite_top(oam, index)
                if attr & 0x80:
                    row = 7 - row
                address = sprite_pattern(tile, row, 8)
                bank = low_fe if low else 5
                p0, p1 = pattern_row(self.chr_rom, bank, tile, row)
                records.append((index, x, attr, p0, p1))
                # Every selected fetch affects MMC2, including cropped helpers.
                trigger = mmc2_trigger_for_address(address + 8)
                if trigger:
                    low = trigger - 1
                if index >= 3 and x < 248 and x + 8 > 8:
                    intervals.append((max(x, 8) - 8, min(x + 8, 248) - 8))
            bg, high = self.background_line(y, high, high_fe)
            backgrounds.append(bg)
            frames.append(compose_line(bg, records))
            shapes.append(pols.merge_intervals(intervals))
        return backgrounds, frames, shapes


def encode_pixels(shapes, frames, color_map=bytes(range(256))):
    result = bytearray()
    y = 0
    while y < HEIGHT:
        line = shapes[y]
        if not line:
            run = 1
            while y + run < HEIGHT and not shapes[y + run] and run < 128:
                run += 1
            result.append(0x80 | (run - 1))
            y += run
            continue
        result.append(len(line))
        for span in line:
            result.extend((span.x, span.length))
            result.extend(color_map[v] for v in frames[y][span.x:span.end])
        y += 1
    return bytes(result)


def trim_spans(shapes, background, frame):
    """Remove unchanged ends/whole spans without increasing span count.

    Compare palette-slot tokens, not RGB: equal initial colors may diverge
    under a later palette change. Interior holes retain precomposed BG pixels.
    """
    trimmed = []
    for line, bg, pixels in zip(shapes, background, frame):
        result = []
        for span in line:
            changed = [x for x in range(span.x, span.end) if pixels[x] != bg[x]]
            if changed:
                result.append(pols.Span(changed[0], changed[-1] - changed[0] + 1))
        trimmed.append(tuple(result))
    return trimmed


def reconstruct(background, stream):
    decoded = pols.decode_line_stream(stream)
    result = []
    for bg, line in zip(background, decoded):
        row = bytearray(bg)
        for span, payload in line:
            row[span.x:span.end] = payload
        result.append(bytes(row))
    return result


def tile_background(background, color_map):
    unique, ids, tile_map = [], {}, bytearray()
    for ty in range(28):
        for tx in range(30):
            tile = bytes(color_map[v] for row in background[ty * 8:ty * 8 + 8]
                         for v in row[tx * 8:tx * 8 + 8])
            if tile not in ids:
                ids[tile] = len(unique)
                unique.append(tile)
            if ids[tile] > 255:
                raise ValueError("background needs more than 256 tiles")
            tile_map.append(ids[tile])
    return b"".join(unique), bytes(tile_map)


def rgb_image(frame, palette):
    image = Image.new("RGB", (WIDTH, HEIGHT))
    image.putdata([NES_RGB[palette[v]] for row in frame for v in row])
    return image


def build(rom_path, opponent, out):
    rom = read_ines(rom_path)
    if rom.mapper != 9:
        raise ValueError("expected MMC2 mapper 9")
    validate_rev_a_signatures(rom.prg)
    headers = {h.opponent: h for h in read_headers(rom.prg)}
    if opponent not in headers:
        raise ValueError(f"unknown opponent {opponent!r}")
    header = headers[opponent]
    ram = make_memory(rom.prg, header)
    if ram[0x05CC] != 0:
        raise ValueError(f"{opponent} uses 8x16 sprites; its split-scroll timing is not yet supported")
    profile = next(p for p in read_fight_profiles(rom.prg) if p.name == opponent)
    palette = bytes(profile.masked)
    dac = bytes(rgb_to_uzebox332(NES_RGB[c]) for c in palette)
    background = extract_background(rom.prg)
    renderer = Renderer(rom.chr_rom, background)
    # Older committed OAM traces predate geometry initialization. Re-execute
    # the source ROM instead of treating those collapsed traces as assets.
    registry = traces.OamRegistry(bytes(ram[0x200:0x300]), ram[0xA9], ram[0x69])
    metadata = traces.load_selector_metadata(ROOT)
    dispatches = []
    for binding in traces.load_bindings(ROOT):
        if binding.opponent == opponent:
            rows, summary = traces.trace_binding(rom.prg, header, binding, registry, metadata)
            if summary.status != "complete_control_cycle":
                raise ValueError(f"incomplete baseline trace: {summary.error}")
            dispatches.extend(rows)
    wanted = {r.oam_state_id for r in dispatches if r.selector_map_status == "validated"}
    if not wanted:
        raise ValueError("no validated OAM states for opponent")
    tokens, direct, previews = [], [], {}
    common_background = None
    untrimmed_bytes = 0
    max_spans = max_bytes = max_pixels = 0
    for state_id in sorted(wanted):
        oam, low_fe, high_fe = registry.states[state_id]
        low_fe &= 31
        high_fe &= 31
        bg, frame, shapes = renderer.render(oam, low_fe, high_fe)
        # Replay pre-render priming, then prove incoming latches cannot change
        # visible pixels. Without priming high/FE corrupts the first row.
        for low, high in ((0, 1), (1, 0), (1, 1)):
            alternative = renderer.render(oam, low_fe, high_fe, low, high)
            if alternative != (bg, frame, shapes):
                raise ValueError(f"state {state_id} depends on incoming MMC2 latch")
        if common_background is None:
            common_background = bg
        if bg != common_background:
            raise ValueError("background varies by OAM state; cannot use one tile map")
        untrimmed_bytes += len(encode_pixels(shapes, frame))
        shapes = trim_spans(shapes, bg, frame)
        token_stream = encode_pixels(shapes, frame)
        dac_stream = encode_pixels(shapes, frame, dac)
        if reconstruct(bg, token_stream) != frame:
            raise AssertionError("literal stream lost composed pixels")
        dac_bg = [bytes(dac[v] for v in row) for row in bg]
        if reconstruct(dac_bg, dac_stream) != [bytes(dac[v] for v in row) for row in frame]:
            raise AssertionError("DAC stream lost composed pixels")
        tokens.append(pols.SpanState(state_id, low_fe, high_fe, shapes, token_stream))
        direct.append(pols.SpanState(state_id, low_fe, high_fe, shapes, dac_stream))
        previews[state_id] = frame
        max_spans = max(max_spans, max(map(len, shapes)))
        max_bytes = max(max_bytes, max(pols.encoded_line_bytes(line) for line in shapes))
        max_pixels = max(max_pixels, max(sum(s.length for s in line) for line in shapes))
    out.mkdir(parents=True, exist_ok=True)
    common_flags = pols.FLAG_PIXEL_TRIMMED | pols.FLAG_OVERLAPS_MERGED | pols.FLAG_NES_FIRST8_ALREADY_APPLIED
    pols.write_binary(tokens, out / "fight.tokens.pols", common_flags | pols.FLAG_LITERAL_PALETTE_TOKENS)
    pols.write_binary(direct, out / "fight.dac.pols", common_flags | pols.FLAG_LITERAL_DIRECT_DAC)
    tiles, tile_map = tile_background(common_background, dac)
    (out / "background.dac.tiles").write_bytes(tiles)
    (out / "background.map").write_bytes(tile_map)
    (out / "palette.nes.bin").write_bytes(palette)
    (out / "palette.dac.bin").write_bytes(dac)
    (out / "nametables.bin").write_bytes(background.nametables)
    with (out / "background_fetches.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("scanline", "fetch_index", "tile", "fine_y", "pattern_table"))
        for y in range(HEIGHT):
            for i in range(34):
                tile, fine_y, _ = background.fetch(y, i)
                writer.writerow((y, i, tile, fine_y, 1))
    best_id = max(previews, key=lambda sid: sum(a != b for ra, rb in zip(previews[sid], common_background)
                                               for a, b in zip(ra, rb)))
    rgb_image(previews[best_id], palette).resize((720, 672), Image.Resampling.NEAREST).save(out / "preview.png")
    ordered = sorted(previews)
    chosen = list(dict.fromkeys([ordered[0], best_id, ordered[len(ordered) // 2], ordered[-1]]))
    sheet = Image.new("RGB", (WIDTH * len(chosen), HEIGHT))
    for i, sid in enumerate(chosen):
        sheet.paste(rgb_image(previews[sid], palette), (i * WIDTH, 0))
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.Resampling.NEAREST).save(out / "poses.png")
    report = {
        "opponent": opponent, "rom_sha256": hashlib.sha256(rom_path.read_bytes()).hexdigest(),
        "dac_layout": "BBGGGRRR",
        "sprite_height": 8, "state_count": len(tokens), "state_ids": sorted(previews),
        "state_id_scope": "local to this opponent asset; see dispatches.csv",
        "geometry_80_82": list(ram[0x80:0x83]),
        "preview_state": best_id, "pose_sheet_states": chosen,
        "preview_foreground_pixels": sum(a != b for ra, rb in zip(previews[best_id], common_background)
                                         for a, b in zip(ra, rb)),
        "max_spans": max_spans, "max_literal_pixels": max_pixels, "max_scanline_bytes": max_bytes,
        "fits_v108_shape_limits": max_spans <= 3 and max_bytes <= 67 and max_pixels <= 64,
        "token_stream_bytes": sum(len(s.stream) for s in tokens),
        "untrimmed_stream_bytes": untrimmed_bytes,
        "dac_asset_bytes": (out / "fight.dac.pols").stat().st_size,
        "dac_asset_fits_128k": (out / "fight.dac.pols").stat().st_size <= 128 * 1024,
        "background_tiles": len(tiles) // 64, "background_tile_bytes": len(tiles),
        "background_map_bytes": len(tile_map), "ppu_setup_writes": len(background.writes),
        "scroll_x": background.scroll_x, "nametable": background.nametable,
        "all_four_initial_latches_match_after_prerender": True, "pols_reconstruction_matches": True,
        "limits": ["Offline preview and assets; no installed Uzebox renderer",
                   "Normal setup background; dynamic HUD updates omitted",
                   "Recovered opponent OAM corpus; Mac/referee/effects not composed",
                   "Direct DAC assets use the initial palette; dynamic palette effects need handling",
                   "RGB reference and 3:3:2 quantization approximate NES analog colors",
                   "8x16 profiles require separate split-scroll work"],
    }
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    # Keep selection provenance so a later runtime bridge can choose real states.
    traces.write_dispatches(dispatches, out / "dispatches.csv")
    traces.write_states(registry.states, out / "oam_states.csv")
    print(json.dumps({k: report[k] for k in ("opponent", "state_count", "max_spans", "max_literal_pixels", "max_scanline_bytes", "background_tiles", "fits_v108_shape_limits")}))
    print(out / "preview.png")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--opponent", default="King Hippo")
    parser.add_argument("--out", type=Path, default=Path("build/fight-assets/king-hippo"))
    args = parser.parse_args()
    build(args.rom, args.opponent, args.out)
