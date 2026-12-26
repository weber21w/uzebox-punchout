#!/usr/bin/env python3
"""ROM-free compositor regressions, plus optional real-ROM asset validation."""
from pathlib import Path
import argparse
import tempfile

import build_spi_fight_assets as assets
import compile_spi_fight_literal_spans as pols
from compile_spi_fight_scanlines import evaluate_first_eight
from extract_fight_background import FightBackground


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rom", type=Path)
    args = parser.parse_args()

    # Physical PORTC pin groups, independently of the asset round-trip.
    assert assets.rgb_to_uzebox332((255, 0, 0)) == 0x07
    assert assets.rgb_to_uzebox332((0, 255, 0)) == 0x38
    assert assets.rgb_to_uzebox332((0, 0, 255)) == 0xC0
    assert assets.rgb_to_uzebox332((255, 255, 255)) == 0xFF

    # Eight sprites stop covering y=9 in 8x8 mode, making room for entry 8.
    # A blanket 16px evaluation incorrectly drops that entry.
    oam = bytearray([0xF8] * 256)
    for i in range(8):
        oam[i * 4:i * 4 + 4] = bytes((0, i, 0, 8 + i * 8))
    oam[32:36] = bytes((8, 3, 0, 100))
    assert evaluate_first_eight(oam, 9, 8) == (8,)
    assert evaluate_first_eight(oam, 9, 16) == tuple(range(8))
    # Odd tile numbers are NOT a pattern-table selector in 8x8 mode.
    assert assets.sprite_pattern(3, 7, 8) == 0x37
    assert assets.sprite_pattern(3, 7, 8, True) == 0x1037
    assert assets.sprite_pattern(3, 7, 16) == 0x1027
    assert assets.sprite_pattern(3, 8, 16) == 0x1030

    bg = bytes([1] * 240)
    # First opaque sprite is hidden by BG, but still blocks the next sprite.
    behind = (3, 8, 0x20, 0x80, 0)
    front = (4, 8, 1, 0, 0xC0)
    row = assets.compose_line(bg, [behind, front])
    assert row[0] == 1 and row[1] == 22
    assert assets.compose_line(bytes(240), [behind, front])[0] == 17
    # Transparent earlier sprite allows the next; horizontal flip moves bit 7.
    assert assets.compose_line(bg, [(3, 8, 0x40, 0x80, 0)])[7] == 17
    assert assets.compose_line(bg, [(3, 8, 0, 0, 0), front])[0] == 22
    # Crop removes left eight NES pixels without wrapping on either edge.
    assert assets.compose_line(bg, [(3, 7, 0, 0x40, 0)])[0] == 17
    assert assets.compose_line(bg, [(3, 247, 0, 0xFF, 0)])[239] == 17
    assert assets.compose_line(bg, [(3, 248, 0, 0xFF, 0)]) == bg

    # Pattern fetches honor vertical flip and read-before-trigger MMC2 ordering.
    chr_rom = bytearray(32 * 4096)
    chr_rom[5 * 4096 + 4 * 16] = 0x80  # bank 5 row zero: color 1
    chr_rom[5 * 4096 + 4 * 16 + 15] = 0x80  # bank 5 row seven: color 2
    chr_rom[6 * 4096 + 4 * 16 + 8] = 0x80  # bank 6 row zero: color 2
    chr_rom[6 * 4096 + 0xFD * 16 + 8] = 0x80
    flat = FightBackground(bytes(2048), [], 176, 1, 0, 0x10)
    renderer = assets.Renderer(chr_rom, flat)
    sample = bytearray([0xF8] * 256)
    sample[12:16] = bytes((10, 4, 0x80, 16))
    assert renderer.render(sample, 5, 29)[1][11][8] == 18
    sample[0:4] = bytes((10, 0xFE, 0, 0))  # cropped fetch still selects FE
    sample[12:16] = bytes((10, 4, 0, 16))
    assert renderer.render(sample, 6, 29)[1][11][8] == 18
    sample[:12] = bytes([0xF8] * 12)
    sample[12:20] = bytes((10, 0xFD, 0, 8, 10, 4, 0, 16))
    row = renderer.render(sample, 6, 29, initial_low=1)[1][11]
    assert row[0] == 18 and row[8] == 17

    shapes = [()] * 224
    shapes[128] = (pols.Span(0, 8), pols.Span(232, 8))
    frames = [bytes(240) for _ in range(224)]
    frames[128] = bytes(range(240))
    wire = assets.encode_pixels(shapes, frames)
    assert wire[0] == 0xFF  # full 128-line blank run
    restored = assets.reconstruct([bytes(240)] * 224, wire)
    assert restored[128][:8] == frames[128][:8]
    assert restored[128][232:] == frames[128][232:]
    assert restored[128][8:232] == bytes(224)
    trimmed = assets.trim_spans(shapes, [bytes(240)] * 224, restored)
    assert trimmed[128][0] == pols.Span(1, 7)
    assert len(trimmed[128]) == 2
    assert assets.reconstruct([bytes(240)] * 224, assets.encode_pixels(trimmed, restored)) == restored
    # All 30*28 tiles round-trip in viewport order, including their palette map.
    pattern = [bytes((x // 8 + y // 8) & 3 for x in range(240)) for y in range(224)]
    tiles, tile_map = assets.tile_background(pattern, bytes(range(256)))
    for y in range(224):
        recovered = b"".join(tiles[tile_map[(y // 8) * 30 + tx] * 64 + (y % 8) * 8:
                                   tile_map[(y // 8) * 30 + tx] * 64 + (y % 8) * 8 + 8]
                             for tx in range(30))
        assert recovered == pattern[y]
    # Final asset header must not still advertise placeholder pixels.
    with tempfile.TemporaryDirectory(dir=assets.ROOT / "build") as tmp:
        path = Path(tmp) / "final.pols"
        state = pols.SpanState(1, 5, 29, shapes, wire)
        pols.write_binary([state], path, pols.FLAG_LITERAL_DIRECT_DAC)
        fields = pols.HEADER.unpack_from(path.read_bytes())
        assert fields[-1] == pols.FLAG_LITERAL_DIRECT_DAC
    print("PASS: 8x8/8x16 selection and addressing, sprite priority, transparency, flips and cropping")
    print("PASS: real literal serialization, 128-line blank runs, background tile round-trip and asset flags")

    if args.rom:
        rom = assets.read_ines(args.rom)
        background = assets.extract_background(rom.prg)
        renderer = assets.Renderer(rom.chr_rom, background)
        for header in assets.read_headers(rom.prg):
            ram = assets.make_memory(rom.prg, header)
            expected = bytes((16, 2, 0xFE)) if ram[0x05CC] else bytes((8, 1, 0xFF))
            assert ram[0x80:0x83] == expected, header.opponent
        assert renderer.prime_high_latch(0) == renderer.prime_high_latch(1) == 0
        assert len(background.writes) == 2048
        assert background.scroll_x == 176 and background.nametable == 1
        # Only the offscreen fetches provide this row-zero FD trigger.
        assert all(background.fetch(0, i)[0] == 0x98 for i in range(32))
        assert [background.fetch(0, i)[0] for i in (32, 33)] == [0xFD, 0xFD]
        out = assets.ROOT / "build/fight-assets/king-hippo"
        report = assets.build(args.rom, "King Hippo", out)
        assert report["state_count"] > 1 and report["max_literal_pixels"] <= 64
        assert report["geometry_80_82"] == [8, 1, 255]
        assert report["preview_foreground_pixels"] >= 1200, "collapsed/incomplete boxer"
        # Unsupported profiles fail before emitting an incorrectly scrolled asset.
        try:
            assets.build(args.rom, "Mike Tyson", assets.ROOT / "build/fight-assets/unsupported-test")
        except ValueError as exc:
            assert "8x16" in str(exc)
        else:
            raise AssertionError("8x16 profile accepted without split-scroll support")
        print("PASS: ROM background extraction, pre-render latch priming and all King Hippo state round-trips")


if __name__ == "__main__":
    main()
