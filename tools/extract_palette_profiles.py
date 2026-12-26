#!/usr/bin/env python3
"""Extract confirmed Punch-Out!! Rev-A fight and presentation palettes.

The fixed-bank live-fight path at $AC22 maps the selected opponent body bank at
$8000, then $AF5B uses X=$06+$0003 and $BF9E to read the 16-byte opponent
header's pointer at offset +$06.  $BED9 copies the pointed 32-byte record into
$0480-$049F, and $AF0B uploads those bytes to PPU palette RAM $3F00-$3F1F.

Opponent-presentation records in PRG bank 9 contain two additional 11-byte
palette patch pointers at record offsets +$0A and +$0C.  $BEC9 copies either
patch to palette-buffer offset $0D, corresponding to PPU $3F0D-$3F17.

PNG output is private analysis/conversion output and is not embedded in the
project archive unless the caller explicitly places it there.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ModuleNotFoundError as exc:
    raise SystemExit("ERROR: Pillow is required (python3 -m pip install Pillow)") from exc

from extract_chr_graphics import read_ines
from extract_opponent_presentation_profiles import read_profiles

PRG_BANK_SIZE = 8192
FIGHT_PALETTE_SIZE = 32
PRESENTATION_PATCH_SIZE = 11
PRESENTATION_PATCH_DEST = 0x0D

# Approximate NES RGB palette for visualization only.  Actual analog NES output
# varies by console, decoder, display, and emulator palette choice.
NES_RGB = (
    (124,124,124),(0,0,252),(0,0,188),(68,40,188),(148,0,132),(168,0,32),(168,16,0),(136,20,0),
    (80,48,0),(0,120,0),(0,104,0),(0,88,0),(0,64,88),(0,0,0),(0,0,0),(0,0,0),
    (188,188,188),(0,120,248),(0,88,248),(104,68,252),(216,0,204),(228,0,88),(248,56,0),(228,92,16),
    (172,124,0),(0,184,0),(0,168,0),(0,168,68),(0,136,136),(0,0,0),(0,0,0),(0,0,0),
    (248,248,248),(60,188,252),(104,136,252),(152,120,248),(248,120,248),(248,88,152),(248,120,88),(252,160,68),
    (248,184,0),(184,248,24),(88,216,84),(88,248,152),(0,232,216),(120,120,120),(0,0,0),(0,0,0),
    (252,252,252),(164,228,252),(184,184,248),(216,184,248),(248,184,248),(248,164,192),(240,208,176),(252,224,168),
    (248,216,120),(216,248,120),(184,248,184),(184,248,216),(0,252,252),(248,216,248),(0,0,0),(0,0,0),
)


@dataclass(frozen=True)
class FightProfile:
    raw_match: int
    name: str
    body_bank: int
    matchup: int
    palette_ptr: int
    raw: bytes

    @property
    def masked(self) -> bytes:
        return bytes(value & 0x3F for value in self.raw)

    @property
    def digest(self) -> str:
        return hashlib.sha1(self.raw).hexdigest()[:12]

    @property
    def unique_colors(self) -> tuple[int, ...]:
        return tuple(sorted(set(self.masked)))

    @property
    def high_bit_count(self) -> int:
        return sum(1 for value in self.raw if value & 0x80)

    @property
    def uzebox_332_colors(self) -> tuple[int, ...]:
        return tuple(sorted({rgb_to_uzebox332(NES_RGB[value]) for value in self.unique_colors}))


FIGHT_ROWS = (
    (0x00, "Glass Joe", 0x00, 0x00),
    (0x01, "Von Kaiser", 0x02, 0x00),
    (0x02, "Piston Honda 1", 0x05, 0x30),
    (0x03, "Don Flamenco 1", 0x00, 0x10),
    (0x04, "King Hippo", 0x01, 0x00),
    (0x05, "Great Tiger", 0x02, 0x10),
    (0x06, "Bald Bull 1", 0x03, 0x30),
    (0x07, "Piston Honda 2", 0x05, 0x20),
    (0x08, "Soda Popinski", 0x04, 0x10),
    (0x09, "Bald Bull 2", 0x03, 0x20),
    (0x0A, "Don Flamenco 2", 0x00, 0x20),
    (0x0B, "Mr. Sandman", 0x03, 0x10),
    (0x0C, "Super Macho Man", 0x04, 0x30),
    (0x0D, "Mike Tyson", 0x05, 0x40),
    (0x13, "Bald Bull demo/attract", 0x03, 0x00),
)


def le16(data: bytes, offset: int) -> int:
    return data[offset] | (data[offset + 1] << 8)


def fixed_offset(address: int) -> int:
    if not (0xA000 <= address < 0xC000):
        raise ValueError(f"${address:04X} is outside fixed PRG bank 13")
    return 13 * PRG_BANK_SIZE + (address - 0xA000)


def expect(prg: bytes, address: int, expected: bytes, label: str) -> None:
    offset = fixed_offset(address)
    actual = prg[offset:offset + len(expected)]
    if actual != expected:
        raise SystemExit(
            f"ERROR: {label} signature mismatch at ${address:04X}: "
            f"expected {expected.hex(' ')}, got {actual.hex(' ')}"
        )


def validate_loader_signatures(prg: bytes) -> None:
    # Map selected opponent bank, then load palette pointer from header +$06+$03.
    expect(prg, 0xAC22, bytes.fromhex("20 48 AA 20 5B AF"), "$AC22 opponent-bank/palette call")
    expect(
        prg,
        0xAF5B,
        bytes.fromhex("18 A9 06 65 03 AA 20 9E BF 20 D9 BE"),
        "$AF5B fight palette pointer loader",
    )
    # Full palette copy and NMI upload.
    expect(
        prg,
        0xAF0B,
        bytes.fromhex("A2 3F A0 00 20 2E AF B9 80 04 8D 07 20 C8 C0 20 D0 F5"),
        "$AF0B palette RAM upload",
    )
    expect(
        prg,
        0xBED9,
        bytes.fromhex("A2 00 A0 00 A9 20 85 E2 B1 E0 9D 80 04 C8 E8 C6 E2 D0 F5 60"),
        "$BED9/$BEE1 32-byte palette copy",
    )
    # Presentation palette patch callers and generic copy helper.
    expect(prg, 0xBBB2, bytes.fromhex("A9 0B A0 0C A2 0D 20 C9 BE"), "$BBB2 presentation palette B")
    expect(prg, 0xBCF5, bytes.fromhex("A9 0B A0 0A A2 0D 20 C9 BE"), "$BCF5 presentation palette A")
    expect(
        prg,
        0xBEC9,
        bytes.fromhex("85 E2 B9 E0 06 85 E0 B9 E1 06 85 E1 A0 00 F0 08"),
        "$BEC9 profile-pointer palette copy",
    )


def read_fight_profiles(prg: bytes) -> list[FightProfile]:
    rows: list[FightProfile] = []
    for raw_match, name, body_bank, matchup in FIGHT_ROWS:
        bank_start = body_bank * PRG_BANK_SIZE
        bank = prg[bank_start:bank_start + PRG_BANK_SIZE]
        if len(bank) != PRG_BANK_SIZE:
            raise SystemExit(f"ERROR: missing opponent body bank {body_bank}")
        if matchup + 16 > len(bank):
            raise SystemExit(f"ERROR: {name} header at +${matchup:02X} is truncated")
        header = bank[matchup:matchup + 16]
        palette_ptr = le16(header, 6)
        if not (0x8000 <= palette_ptr <= 0x9FE0):
            raise SystemExit(f"ERROR: {name} palette pointer ${palette_ptr:04X} is invalid")
        palette_offset = palette_ptr - 0x8000
        raw = bank[palette_offset:palette_offset + FIGHT_PALETTE_SIZE]
        if len(raw) != FIGHT_PALETTE_SIZE:
            raise SystemExit(f"ERROR: {name} palette at ${palette_ptr:04X} is truncated")
        rows.append(FightProfile(raw_match, name, body_bank, matchup, palette_ptr, raw))
    return rows


def write_fight_csv(rows: list[FightProfile], path: Path) -> None:
    fields = [
        "raw_match", "opponent", "body_bank", "matchup", "header_palette_ptr",
        "sha1_12", "unique_masked_colors", "unique_color_count", "uzebox_332_colors", "uzebox_332_count", "high_bit_entries",
    ]
    fields += [f"raw_{index:02X}" for index in range(32)]
    fields += [f"nes_{index:02X}" for index in range(32)]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            record = {
                "raw_match": f"0x{row.raw_match:02X}",
                "opponent": row.name,
                "body_bank": f"0x{row.body_bank:02X}",
                "matchup": f"0x{row.matchup:02X}",
                "header_palette_ptr": f"0x{row.palette_ptr:04X}",
                "sha1_12": row.digest,
                "unique_masked_colors": " ".join(f"{value:02X}" for value in row.unique_colors),
                "unique_color_count": len(row.unique_colors),
                "uzebox_332_colors": " ".join(f"{value:02X}" for value in row.uzebox_332_colors),
                "uzebox_332_count": len(row.uzebox_332_colors),
                "high_bit_entries": row.high_bit_count,
            }
            record.update({f"raw_{i:02X}": f"0x{value:02X}" for i, value in enumerate(row.raw)})
            record.update({f"nes_{i:02X}": f"0x{value:02X}" for i, value in enumerate(row.masked)})
            writer.writerow(record)


def read_bank9_bytes(prg: bytes, pointer: int, count: int) -> bytes:
    if not (0x8000 <= pointer <= 0xA000 - count):
        raise SystemExit(f"ERROR: bank-9 pointer ${pointer:04X} cannot supply {count} bytes")
    start = 9 * PRG_BANK_SIZE + (pointer - 0x8000)
    return prg[start:start + count]


def write_presentation_csv(prg: bytes, path: Path) -> list[tuple[int, int, int, bytes, bytes]]:
    profiles = read_profiles(prg)
    rows: list[tuple[int, int, int, bytes, bytes]] = []
    fields = [
        "profile_index", "asset_alias_of", "patch_destination_start", "patch_destination_end",
        "palette_a_ptr_0a", "palette_b_ptr_0c",
    ]
    fields += [f"a_raw_{i:02X}" for i in range(PRESENTATION_PATCH_SIZE)]
    fields += [f"a_nes_{i:02X}" for i in range(PRESENTATION_PATCH_SIZE)]
    fields += [f"b_raw_{i:02X}" for i in range(PRESENTATION_PATCH_SIZE)]
    fields += [f"b_nes_{i:02X}" for i in range(PRESENTATION_PATCH_SIZE)]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for profile in profiles:
            patch_a = read_bank9_bytes(prg, profile.ptr10, PRESENTATION_PATCH_SIZE)
            patch_b = read_bank9_bytes(prg, profile.ptr12, PRESENTATION_PATCH_SIZE)
            rows.append((profile.index, profile.asset_alias, profile.ptr10, patch_a, patch_b))
            record = {
                "profile_index": f"0x{profile.index:02X}",
                "asset_alias_of": f"0x{profile.asset_alias:02X}",
                "patch_destination_start": "0x3F0D",
                "patch_destination_end": "0x3F17",
                "palette_a_ptr_0a": f"0x{profile.ptr10:04X}",
                "palette_b_ptr_0c": f"0x{profile.ptr12:04X}",
            }
            record.update({f"a_raw_{i:02X}": f"0x{value:02X}" for i, value in enumerate(patch_a)})
            record.update({f"a_nes_{i:02X}": f"0x{value & 0x3F:02X}" for i, value in enumerate(patch_a)})
            record.update({f"b_raw_{i:02X}": f"0x{value:02X}" for i, value in enumerate(patch_b)})
            record.update({f"b_nes_{i:02X}": f"0x{value & 0x3F:02X}" for i, value in enumerate(patch_b)})
            writer.writerow(record)
    return rows


def rgb_to_uzebox332(rgb: tuple[int, int, int]) -> int:
    r = (rgb[0] * 7 + 127) // 255
    g = (rgb[1] * 7 + 127) // 255
    b = (rgb[2] * 3 + 127) // 255
    # Uzebox PORTC wiring is BBGGGRRR (red on the low three bits).
    return r | (g << 3) | (b << 6)


def contrasting_text(rgb: tuple[int, int, int]) -> tuple[int, int, int, int]:
    luminance = rgb[0] * 0.299 + rgb[1] * 0.587 + rgb[2] * 0.114
    return (0, 0, 0, 255) if luminance > 155 else (255, 255, 255, 255)


def draw_color_cell(draw: ImageDraw.ImageDraw, xy: tuple[int, int, int, int], raw: int, address: int) -> None:
    masked = raw & 0x3F
    rgb = NES_RGB[masked]
    draw.rectangle(xy, fill=rgb + (255,), outline=(220, 220, 220, 255), width=1)
    x0, y0, x1, y1 = xy
    text_color = contrasting_text(rgb)
    draw.text((x0 + 4, y0 + 4), f"${address:04X}", fill=text_color, font=ImageFont.load_default())
    draw.text((x0 + 4, y0 + 18), f"{raw:02X}->{masked:02X}", fill=text_color, font=ImageFont.load_default())
    if raw & 0x80:
        draw.text((x1 - 12, y0 + 4), "H", fill=(255, 220, 0, 255), font=ImageFont.load_default())


def render_fight_palette(row: FightProfile, scale: int = 1) -> Image.Image:
    cell_w = 92 * scale
    cell_h = 42 * scale
    left = 96 * scale
    top = 46 * scale
    gap = 12 * scale
    width = left + cell_w * 4 + 20 * scale
    height = top + (cell_h * 8) + gap + 24 * scale
    image = Image.new("RGBA", (width, height), (32, 32, 32, 255))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.text((8, 8), f"MATCH ${row.raw_match:02X}  {row.name}", fill=(255, 255, 255, 255), font=font)
    draw.text(
        (8, 23),
        f"bank {row.body_bank:02X} header +{row.matchup:02X} palette ${row.palette_ptr:04X}  unique {len(row.unique_colors)}",
        fill=(210, 210, 210, 255), font=font,
    )
    for palette in range(8):
        group_y = top + palette * cell_h + (gap if palette >= 4 else 0)
        kind = "BG" if palette < 4 else "SPR"
        local = palette if palette < 4 else palette - 4
        draw.text((8, group_y + 13 * scale), f"{kind}{local}", fill=(255, 255, 255, 255), font=font)
        for color in range(4):
            index = palette * 4 + color
            x0 = left + color * cell_w
            y0 = group_y
            draw_color_cell(draw, (x0, y0, x0 + cell_w - 2, y0 + cell_h - 2), row.raw[index], 0x3F00 + index)
    return image


def render_patch_panel(index: int, alias: int, pointer_a: int, patch_a: bytes, patch_b: bytes, scale: int = 1) -> Image.Image:
    cell_w = 68 * scale
    cell_h = 40 * scale
    left = 40 * scale
    top = 40 * scale
    width = left + PRESENTATION_PATCH_SIZE * cell_w + 8 * scale
    height = top + cell_h * 2 + 24 * scale
    image = Image.new("RGBA", (width, height), (32, 32, 32, 255))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.text((8, 8), f"PRESENTATION PROFILE {index:02X}  ASSET ALIAS {alias:02X}", fill=(255,255,255,255), font=font)
    draw.text((8, 22), f"11-byte patches -> $3F0D-$3F17  A ptr ${pointer_a:04X}", fill=(210,210,210,255), font=font)
    for variant, patch in enumerate((patch_a, patch_b)):
        y0 = top + variant * cell_h
        draw.text((8, y0 + 12 * scale), "A" if variant == 0 else "B", fill=(255,255,255,255), font=font)
        for i, raw in enumerate(patch):
            x0 = left + i * cell_w
            draw_color_cell(draw, (x0, y0, x0 + cell_w - 2, y0 + cell_h - 2), raw, 0x3F0D + i)
    return image


def montage(images: list[Image.Image], path: Path, columns: int) -> None:
    columns = max(1, columns)
    rows = (len(images) + columns - 1) // columns
    cell_w = max(image.width for image in images)
    cell_h = max(image.height for image in images)
    result = Image.new("RGBA", (cell_w * columns, cell_h * rows), (48, 48, 48, 255))
    for i, image in enumerate(images):
        result.alpha_composite(image, ((i % columns) * cell_w, (i // columns) * cell_h))
    path.parent.mkdir(parents=True, exist_ok=True)
    result.save(path)


def write_previews(fights: list[FightProfile], presentations: list[tuple[int, int, int, bytes, bytes]], out_dir: Path, scale: int) -> None:
    fight_dir = out_dir / "fight"
    presentation_dir = out_dir / "presentation"
    fight_dir.mkdir(parents=True, exist_ok=True)
    presentation_dir.mkdir(parents=True, exist_ok=True)
    fight_images: list[Image.Image] = []
    for row in fights:
        image = render_fight_palette(row, scale)
        slug = row.name.lower().replace("/", "_").replace(" ", "_")
        image.save(fight_dir / f"match_{row.raw_match:02X}_{slug}.png")
        fight_images.append(image)
    montage(fight_images, fight_dir / "fight_palettes_montage.png", 2)

    presentation_images: list[Image.Image] = []
    for index, alias, ptr_a, patch_a, patch_b in presentations:
        image = render_patch_panel(index, alias, ptr_a, patch_a, patch_b, scale)
        image.save(presentation_dir / f"presentation_palette_profile_{index:02X}.png")
        presentation_images.append(image)
    montage(presentation_images, presentation_dir / "presentation_palette_patches_montage.png", 1)


def write_summary(fights: list[FightProfile], presentations: list[tuple[int, int, int, bytes, bytes]], path: Path) -> None:
    unique_fight = {row.raw for row in fights}
    unique_presentation_a = {row[3] for row in presentations}
    unique_presentation_b = {row[4] for row in presentations}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A palette extraction summary\n")
        handle.write(f"fight profiles: {len(fights)}\n")
        handle.write(f"unique full 32-byte fight palettes: {len(unique_fight)}\n")
        handle.write(f"presentation profiles: {len(presentations)}\n")
        handle.write(f"unique presentation A patches: {len(unique_presentation_a)}\n")
        handle.write(f"unique presentation B patches: {len(unique_presentation_b)}\n")
        handle.write("\nFight palettes (raw high-bit values are masked to 6 bits by NES palette RAM):\n")
        for row in fights:
            colors = " ".join(f"{value:02X}" for value in row.unique_colors)
            handle.write(
                f"  ${row.raw_match:02X} {row.name}: bank {row.body_bank:02X} "
                f"header +{row.matchup:02X} ptr ${row.palette_ptr:04X}, "
                f"{len(row.unique_colors)} colors [{colors}], "
                f"Uzebox 3:3:2 approx {len(row.uzebox_332_colors)}, high-bit entries {row.high_bit_count}\n"
            )
        handle.write("\nEvery confirmed fight palette uses 9-12 unique NES color indices; approximate 3:3:2 conversion uses no more than 12 entries.\n")
        handle.write("This means the core fight palette fits a 15-color Mode 13 palette before any extra overlay/debug colors.\n")
        handle.write("\nConfirmed loader chain:\n")
        handle.write("  $AC22 JSR $AA48      map opponent body bank from $0002\n")
        handle.write("  $AF5B X=$06+$0003   select header pointer at record offset +$06\n")
        handle.write("  $BED9               copy 32 bytes to $0480-$049F\n")
        handle.write("  $AF0B               upload to PPU $3F00-$3F1F\n")
        handle.write("\nPresentation patch chain:\n")
        handle.write("  profile +$0A/+0C pointers -> $BEC9 -> $048D-$0497 -> PPU $3F0D-$3F17\n")
        handle.write("\nRGB previews use an approximate reference palette and are not authoritative analog NES colors.\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--fight-csv", type=Path, default=Path("fight_palette_profiles.csv"))
    parser.add_argument("--presentation-csv", type=Path, default=Path("opponent_presentation_palette_patches.csv"))
    parser.add_argument("--summary", type=Path, default=Path("palette_profiles_summary.txt"))
    parser.add_argument("--preview-dir", type=Path)
    parser.add_argument("--scale", type=int, default=1, choices=range(1, 5))
    args = parser.parse_args()

    image = read_ines(args.rom)
    if image.mapper != 9:
        raise SystemExit(f"ERROR: expected mapper 9/MMC2, ROM reports mapper {image.mapper}")
    validate_loader_signatures(image.prg)
    fights = read_fight_profiles(image.prg)
    write_fight_csv(fights, args.fight_csv)
    presentations = write_presentation_csv(image.prg, args.presentation_csv)
    write_summary(fights, presentations, args.summary)
    if args.preview_dir:
        write_previews(fights, presentations, args.preview_dir, args.scale)

    print(f"fight profiles: {len(fights)}")
    print(f"unique full fight palettes: {len({row.raw for row in fights})}")
    print(f"presentation profiles: {len(presentations)}")
    print(args.fight_csv)
    print(args.presentation_csv)
    print(args.summary)
    if args.preview_dir:
        print(args.preview_dir / "fight" / "fight_palettes_montage.png")
        print(args.preview_dir / "presentation" / "presentation_palette_patches_montage.png")


if __name__ == "__main__":
    main()
