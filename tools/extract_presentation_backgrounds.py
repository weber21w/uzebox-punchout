#!/usr/bin/env python3
"""Decode Punch-Out!! Rev-A opponent-presentation background command lists.

Each bank-9 presentation profile contains a pointer at +$00.  Setup invokes the
fixed-bank $C105 PPU command interpreter with selectors 1, optionally 2, and 3.
This tool executes that original interpreter with a small 6502 core and a PPU
write sink, exports exact write/tile manifests, and privately renders the decoded
background together with the v95 OAM overlays.

The profile-specific portrait/background tiles are fetched from the initial low
FE MMC2 bank ($C000).  The presentation patch at $3F0D-$3F17 supplies exact BG3
colors and sprite palettes 0/1 used by these records.  Pixel value zero is kept
transparent because the universal backdrop and common frame are loaded by the
larger presentation setup outside the profile +$00 command list.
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

from extract_chr_graphics import CHR_BANK_SIZE, TILE_BYTES, decode_tile, read_ines
from extract_opponent_presentation_profiles import OpponentPresentationProfile, read_profiles
from extract_palette_profiles import NES_RGB, PRESENTATION_PATCH_SIZE, read_bank9_bytes
from extract_presentation_oam_poses import Pose, Sprite, extract_pose, sprite_palette, validate_signatures as validate_oam_signatures
from mini6502 import CPU

PRG_BANK_SIZE = 8192
PPU_COMMAND_ENTRY = 0xC105
SELECTORS = (1, 2, 3)
NAMETABLE_START = 0x2000
NAMETABLE_TILE_END = 0x23C0
VISIBLE_ROWS = 30
VISIBLE_COLUMNS = 32
PORTRAIT_CROP = (144, 24, 248, 136)  # left, top, right-exclusive, bottom-exclusive


@dataclass(frozen=True)
class PpuWrite:
    profile_index: int
    selector: int
    sequence: int
    address: int
    value: int

    @property
    def kind(self) -> str:
        address = self.address & 0x3FFF
        if 0x2000 <= address < 0x23C0:
            return "nametable_tile"
        if 0x23C0 <= address < 0x2400:
            return "attribute"
        if 0x3F00 <= address < 0x4000:
            return "palette"
        return "other"


@dataclass(frozen=True)
class BackgroundProfile:
    profile: OpponentPresentationProfile
    selector_ptrs: tuple[int, int, int]
    selector_steps: tuple[int, int, int]
    writes: tuple[PpuWrite, ...]
    final_tiles: tuple[tuple[int, int], ...]

    @property
    def tile_bbox(self) -> tuple[int, int, int, int] | None:
        coords: list[tuple[int, int]] = []
        for address, _ in self.final_tiles:
            if NAMETABLE_START <= address < NAMETABLE_TILE_END:
                offset = address - NAMETABLE_START
                row, column = divmod(offset, VISIBLE_COLUMNS)
                if row < VISIBLE_ROWS:
                    coords.append((column * 8, row * 8))
        if not coords:
            return None
        return (
            min(x for x, _ in coords),
            min(y for _, y in coords),
            max(x for x, _ in coords) + 7,
            max(y for _, y in coords) + 7,
        )

    @property
    def digest(self) -> str:
        payload = bytearray()
        for address, value in self.final_tiles:
            payload.extend((address & 0xFF, address >> 8, value))
        return hashlib.sha1(payload).hexdigest()[:12]


class PpuMemory(bytearray):
    """64 KiB CPU memory with enough PPU register behavior for $C105."""

    def __init__(self) -> None:
        super().__init__(65536)
        self.ppu = bytearray(0x4000)
        self.ppu_address = 0
        self.ppu_address_high = True
        self.current_selector = 0
        self.writes: list[tuple[int, int, int]] = []

    def __getitem__(self, key):  # type: ignore[override]
        if isinstance(key, slice):
            return super().__getitem__(key)
        address = key & 0xFFFF
        if address == 0x2002:
            self.ppu_address_high = True
        return super().__getitem__(address)

    def __setitem__(self, key, value):  # type: ignore[override]
        if isinstance(key, slice):
            super().__setitem__(key, value)
            return
        address = key & 0xFFFF
        value &= 0xFF
        if address == 0x2006:
            if self.ppu_address_high:
                self.ppu_address = (value & 0x3F) << 8
            else:
                self.ppu_address = (self.ppu_address & 0x3F00) | value
            self.ppu_address_high = not self.ppu_address_high
            super().__setitem__(address, value)
            return
        if address == 0x2007:
            ppu_address = self.ppu_address & 0x3FFF
            self.ppu[ppu_address] = value
            self.writes.append((self.current_selector, ppu_address, value))
            increment = 32 if (super().__getitem__(0x0010) & 0x04) else 1
            self.ppu_address = (self.ppu_address + increment) & 0x3FFF
            super().__setitem__(address, value)
            return
        super().__setitem__(address, value)


def fixed_offset(address: int, bank: int, base: int) -> int:
    return bank * PRG_BANK_SIZE + (address - base)


def expect(prg: bytes, address: int, bank: int, base: int, expected: bytes, label: str) -> None:
    offset = fixed_offset(address, bank, base)
    actual = prg[offset:offset + len(expected)]
    if actual != expected:
        raise SystemExit(
            f"ERROR: {label} signature mismatch at ${address:04X}: "
            f"expected {expected.hex(' ')}, got {actual.hex(' ')}"
        )


def validate_signatures(prg: bytes) -> None:
    validate_oam_signatures(prg)
    expect(prg, 0xBD1B, 13, 0xA000, bytes.fromhex("A9 01 20 05 C1"), "$BD1B selector-1 background call")
    expect(prg, 0xBD20, 13, 0xA000, bytes.fromhex("AE D1 03 E0 02 90 05 A9 02 20 05 C1"), "$BD20 conditional selector-2 call")
    expect(prg, 0xBD2C, 13, 0xA000, bytes.fromhex("A9 03 20 05 C1"), "$BD2C selector-3 background call")
    expect(prg, 0xC105, 14, 0xC000, bytes.fromhex("0A A8 AE E0 06 86 E0 AE E1 06 86 E1"), "$C105 profile command entry")
    expect(prg, 0xC140, 14, 0xC000, bytes.fromhex("A4 E4 B1 E2 F0 D1 C8 B1 E2 C8 85 E5"), "$C140 command-list loop")


def make_memory(prg: bytes) -> PpuMemory:
    if len(prg) < 16 * PRG_BANK_SIZE:
        raise SystemExit("ERROR: expected 16 8-KiB PRG banks")
    memory = PpuMemory()
    memory[0x8000:0xA000] = prg[9 * PRG_BANK_SIZE:10 * PRG_BANK_SIZE]
    memory[0xA000:0xC000] = prg[13 * PRG_BANK_SIZE:14 * PRG_BANK_SIZE]
    memory[0xC000:0xE000] = prg[14 * PRG_BANK_SIZE:15 * PRG_BANK_SIZE]
    memory[0xE000:0x10000] = prg[15 * PRG_BANK_SIZE:16 * PRG_BANK_SIZE]
    return memory


def le16(data: bytes | bytearray, offset: int) -> int:
    return data[offset] | (data[offset + 1] << 8)


def extract_background(prg: bytes, profile: OpponentPresentationProfile) -> BackgroundProfile:
    memory = make_memory(prg)
    memory[0x06E0] = profile.ptr0 & 0xFF
    memory[0x06E1] = profile.ptr0 >> 8
    # Presentation setup uses horizontal PPU increment mode here.
    memory[0x0010] = 0x00
    selector_ptrs = tuple(le16(memory, profile.ptr0 + selector * 2) for selector in SELECTORS)
    cpu = CPU(memory)
    steps: list[int] = []
    for selector in SELECTORS:
        memory.current_selector = selector
        cpu.a = selector
        steps.append(cpu.call(PPU_COMMAND_ENTRY, maxsteps=250000))

    rows = tuple(
        PpuWrite(profile.index, selector, sequence, address, value)
        for sequence, (selector, address, value) in enumerate(memory.writes)
    )
    final: dict[int, int] = {}
    for row in rows:
        final[row.address] = row.value
    return BackgroundProfile(profile, selector_ptrs, tuple(steps), rows, tuple(sorted(final.items())))


def write_profile_csv(rows: list[BackgroundProfile], path: Path) -> None:
    fields = (
        "profile_index", "asset_alias_of", "background_table_ptr", "selector_1_ptr",
        "selector_2_ptr", "selector_3_ptr", "selector_1_writes", "selector_2_writes",
        "selector_3_writes", "total_writes", "unique_final_addresses", "visible_tile_count",
        "bbox_x0", "bbox_y0", "bbox_x1", "bbox_y1", "low_fe_chr_bank", "sha1_12", "notes",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            counts = [sum(1 for item in row.writes if item.selector == selector) for selector in SELECTORS]
            bbox = row.tile_bbox or (None, None, None, None)
            visible = sum(1 for address, _ in row.final_tiles if NAMETABLE_START <= address < NAMETABLE_TILE_END)
            writer.writerow({
                "profile_index": f"0x{row.profile.index:02X}",
                "asset_alias_of": f"0x{row.profile.asset_alias:02X}",
                "background_table_ptr": f"0x{row.profile.ptr0:04X}",
                "selector_1_ptr": f"0x{row.selector_ptrs[0]:04X}",
                "selector_2_ptr": f"0x{row.selector_ptrs[1]:04X}",
                "selector_3_ptr": f"0x{row.selector_ptrs[2]:04X}",
                "selector_1_writes": counts[0],
                "selector_2_writes": counts[1],
                "selector_3_writes": counts[2],
                "total_writes": len(row.writes),
                "unique_final_addresses": len(row.final_tiles),
                "visible_tile_count": visible,
                "bbox_x0": "" if bbox[0] is None else bbox[0],
                "bbox_y0": "" if bbox[1] is None else bbox[1],
                "bbox_x1": "" if bbox[2] is None else bbox[2],
                "bbox_y1": "" if bbox[3] is None else bbox[3],
                "low_fe_chr_bank": f"0x{row.profile.chr_c000:02X}",
                "sha1_12": row.digest,
                "notes": "canonical background asset" if row.profile.asset_alias == row.profile.index else "setup variant sharing canonical background asset",
            })


def write_ppu_csv(rows: list[BackgroundProfile], path: Path) -> None:
    fields = (
        "profile_index", "asset_alias_of", "selector", "sequence", "ppu_address",
        "value", "kind", "tile_x", "tile_y", "low_fe_chr_bank",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            for item in row.writes:
                tile_x = tile_y = ""
                if NAMETABLE_START <= item.address < NAMETABLE_TILE_END:
                    offset = item.address - NAMETABLE_START
                    y, x = divmod(offset, VISIBLE_COLUMNS)
                    tile_x, tile_y = x, y
                writer.writerow({
                    "profile_index": f"0x{row.profile.index:02X}",
                    "asset_alias_of": f"0x{row.profile.asset_alias:02X}",
                    "selector": item.selector,
                    "sequence": item.sequence,
                    "ppu_address": f"0x{item.address:04X}",
                    "value": f"0x{item.value:02X}",
                    "kind": item.kind,
                    "tile_x": tile_x,
                    "tile_y": tile_y,
                    "low_fe_chr_bank": f"0x{row.profile.chr_c000:02X}",
                })


def transparent_tile(chr_rom: bytes, bank_id: int, tile_id: int, colors: tuple[tuple[int, int, int, int], ...]) -> Image.Image:
    start = bank_id * CHR_BANK_SIZE + tile_id * TILE_BYTES
    raw = chr_rom[start:start + TILE_BYTES]
    if len(raw) != TILE_BYTES:
        raise SystemExit(f"ERROR: CHR bank {bank_id:02X} tile {tile_id:02X} is missing")
    pixels = decode_tile(raw)
    tile = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    tile.putdata([colors[pixel] for pixel in pixels])
    return tile


def bg_palette(patch: bytes) -> tuple[tuple[int, int, int, int], ...]:
    # $3F0D-$3F0F are BG palette 3 colors 1-3. The common backdrop at $3F00
    # is outside the profile patch, so color zero remains transparent.
    return (
        (0, 0, 0, 0),
        NES_RGB[patch[0] & 0x3F] + (255,),
        NES_RGB[patch[1] & 0x3F] + (255,),
        NES_RGB[patch[2] & 0x3F] + (255,),
    )


def render_background(chr_rom: bytes, row: BackgroundProfile, patch: bytes) -> Image.Image:
    canvas = Image.new("RGBA", (256, 240), (0, 0, 0, 0))
    colors = bg_palette(patch)
    for address, tile_id in row.final_tiles:
        if not (NAMETABLE_START <= address < NAMETABLE_TILE_END):
            continue
        offset = address - NAMETABLE_START
        tile_y, tile_x = divmod(offset, VISIBLE_COLUMNS)
        if tile_y >= VISIBLE_ROWS:
            continue
        tile = transparent_tile(chr_rom, row.profile.chr_c000, tile_id, colors)
        canvas.alpha_composite(tile, (tile_x * 8, tile_y * 8))
    return canvas


def render_sprite_layer(chr_rom: bytes, pose: Pose, patch: bytes, behind: bool) -> Image.Image:
    canvas = Image.new("RGBA", (256, 240), (0, 0, 0, 0))
    bank_start = pose.chr_bank * CHR_BANK_SIZE
    bank = chr_rom[bank_start:bank_start + CHR_BANK_SIZE]
    if len(bank) != CHR_BANK_SIZE:
        raise SystemExit(f"ERROR: missing CHR bank {pose.chr_bank:02X}")
    # Higher OAM indices draw first; lower indices retain priority.
    for sprite in reversed(pose.sprites):
        if sprite.behind_bg != behind:
            continue
        start = sprite.tile * TILE_BYTES
        pixels = decode_tile(bank[start:start + TILE_BYTES])
        colors = sprite_palette(patch, sprite.palette)
        tile = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        tile.putdata([colors[value] for value in pixels])
        if sprite.hflip:
            tile = tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if sprite.vflip:
            tile = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        canvas.alpha_composite(tile, (sprite.x, sprite.y))
    return canvas


def checkerboard(size: tuple[int, int], cell: int = 8) -> Image.Image:
    image = Image.new("RGBA", size, (38, 38, 38, 255))
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], cell):
        for x in range(0, size[0], cell):
            if ((x // cell) + (y // cell)) & 1:
                draw.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(54, 54, 54, 255))
    return image


def render_composite(chr_rom: bytes, row: BackgroundProfile, pose: Pose, patch: bytes, scale: int) -> Image.Image:
    full = checkerboard((256, 240))
    behind = render_sprite_layer(chr_rom, pose, patch, True)
    background = render_background(chr_rom, row, patch)
    front = render_sprite_layer(chr_rom, pose, patch, False)
    full.alpha_composite(behind)
    full.alpha_composite(background)
    full.alpha_composite(front)
    crop = full.crop(PORTRAIT_CROP)
    if scale != 1:
        crop = crop.resize((crop.width * scale, crop.height * scale), Image.Resampling.NEAREST)
    return crop


def make_panel(chr_rom: bytes, row: BackgroundProfile, pose: Pose, patch: bytes, variant: str, scale: int) -> Image.Image:
    art = render_composite(chr_rom, row, pose, patch, scale)
    header = 40
    width = max(art.width, 330)
    panel = Image.new("RGBA", (width, header + art.height), (24, 24, 24, 255))
    panel.alpha_composite(art, ((width - art.width) // 2, header))
    draw = ImageDraw.Draw(panel)
    draw.text((5, 4), f"POSE {pose.pose_slot}  ${pose.pose_ptr:04X}  PAL {variant}", fill=(255, 255, 255, 255), font=ImageFont.load_default())
    draw.text((5, 19), f"BG ${row.profile.ptr0:04X}  CHR low/FE {row.profile.chr_c000:02X}  high/FE {pose.chr_bank:02X}  {len(row.final_tiles)} final writes", fill=(205, 205, 205, 255), font=ImageFont.load_default())
    return panel


def write_previews(prg: bytes, chr_rom: bytes, rows: list[BackgroundProfile], out_dir: Path, scale: int) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    canonical_images: list[Image.Image] = []
    background_images: list[Image.Image] = []
    for row in rows:
        profile = row.profile
        if profile.asset_alias != profile.index:
            continue
        patch_a = read_bank9_bytes(prg, profile.ptr10, PRESENTATION_PATCH_SIZE)
        patch_b = read_bank9_bytes(prg, profile.ptr12, PRESENTATION_PATCH_SIZE)
        poses = (extract_pose(prg, profile, 0), extract_pose(prg, profile, 1))
        panels = [
            make_panel(chr_rom, row, poses[0], patch_a, "A", scale),
            make_panel(chr_rom, row, poses[1], patch_a, "A", scale),
            make_panel(chr_rom, row, poses[0], patch_b, "B", scale),
            make_panel(chr_rom, row, poses[1], patch_b, "B", scale),
        ]
        cell_w = max(panel.width for panel in panels)
        cell_h = max(panel.height for panel in panels)
        title_h = 34
        image = Image.new("RGBA", (cell_w * 2, title_h + cell_h * 2), (46, 46, 46, 255))
        draw = ImageDraw.Draw(image)
        draw.text((5, 7), f"PRESENTATION ASSET {profile.index:02X}  COMPOSITED BG+OAM  CFG 05/{profile.chr_c000:02X}/00/{profile.chr_e000:02X}", fill=(255, 255, 255, 255), font=ImageFont.load_default())
        for index, panel in enumerate(panels):
            image.alpha_composite(panel, ((index & 1) * cell_w, title_h + (index >> 1) * cell_h))
        path = out_dir / f"presentation_asset_{profile.index:02X}_background_oam.png"
        image.save(path)
        outputs.append(path)
        canonical_images.append(image)

        bg = checkerboard((PORTRAIT_CROP[2] - PORTRAIT_CROP[0], PORTRAIT_CROP[3] - PORTRAIT_CROP[1]))
        rendered_bg = render_background(chr_rom, row, patch_a).crop(PORTRAIT_CROP)
        bg.alpha_composite(rendered_bg)
        if scale != 1:
            bg = bg.resize((bg.width * scale, bg.height * scale), Image.Resampling.NEAREST)
        bg_header = Image.new("RGBA", (max(bg.width, 330), 34 + bg.height), (24, 24, 24, 255))
        bg_header.alpha_composite(bg, ((bg_header.width - bg.width) // 2, 34))
        ImageDraw.Draw(bg_header).text((5, 7), f"ASSET {profile.index:02X} BACKGROUND ONLY  {len(row.final_tiles)} final PPU addresses", fill=(255,255,255,255), font=ImageFont.load_default())
        background_images.append(bg_header)

    def montage(images: list[Image.Image], path: Path, columns: int) -> None:
        if not images:
            return
        cell_w = max(image.width for image in images)
        cell_h = max(image.height for image in images)
        rows_count = (len(images) + columns - 1) // columns
        result = Image.new("RGBA", (cell_w * columns, cell_h * rows_count), (62, 62, 62, 255))
        for index, image in enumerate(images):
            result.alpha_composite(image, ((index % columns) * cell_w, (index // columns) * cell_h))
        result.save(path)
        outputs.append(path)

    montage(canonical_images, out_dir / "presentation_background_oam_montage.png", 2)
    montage(background_images, out_dir / "presentation_background_only_montage.png", 3)
    return outputs


def write_summary(rows: list[BackgroundProfile], path: Path) -> None:
    canonical = [row for row in rows if row.profile.asset_alias == row.profile.index]
    selector2 = [row.profile.index for row in canonical if row.selector_ptrs[1] != 0]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A opponent-presentation background extraction\n")
        handle.write(f"profiles: {len(rows)}\n")
        handle.write(f"canonical asset groups: {len(canonical)}\n")
        handle.write(f"total exact PPU writes across all profiles: {sum(len(row.writes) for row in rows)}\n")
        handle.write(f"canonical final visible tile range: {min(sum(1 for a,_ in row.final_tiles if NAMETABLE_START <= a < NAMETABLE_TILE_END) for row in canonical)}-{max(sum(1 for a,_ in row.final_tiles if NAMETABLE_START <= a < NAMETABLE_TILE_END) for row in canonical)}\n")
        handle.write(f"canonical profiles with non-null optional selector 2: {', '.join(f'{value:02X}' for value in selector2)}\n\n")
        handle.write("Confirmed path:\n")
        handle.write("  profile +$00 -> selector pointer table\n")
        handle.write("  $BD1B selector 1\n")
        handle.write("  $BD20 selector 2 only when $03D1 >= 2\n")
        handle.write("  $BD2C selector 3\n")
        handle.write("  $C105/$C140-$C247 compressed PPU command interpreter\n\n")
        handle.write("Rendering notes:\n")
        handle.write("  profile tiles use initial low/FE $C000 CHR bank\n")
        handle.write("  profile patch $3F0D-$3F0F supplies BG palette 3 colors 1-3\n")
        handle.write("  common presentation backdrop/frame and universal color are outside +$00\n")
        handle.write("  private previews therefore keep color zero transparent/checkerboard\n")
        handle.write("  all three selectors are applied in previews; selector 2 is conditional in-game\n\n")
        handle.write("Canonical groups:\n")
        for row in canonical:
            counts = [sum(1 for item in row.writes if item.selector == selector) for selector in SELECTORS]
            bbox = row.tile_bbox
            handle.write(
                f"  {row.profile.index:02X}: ptr ${row.profile.ptr0:04X}; selector ptrs "
                f"${row.selector_ptrs[0]:04X}/${row.selector_ptrs[1]:04X}/${row.selector_ptrs[2]:04X}; "
                f"writes {counts[0]}/{counts[1]}/{counts[2]}; final {len(row.final_tiles)}; "
                f"bbox {bbox}; low/FE CHR {row.profile.chr_c000:02X}\n"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--profiles-csv", type=Path, default=Path("presentation_background_profiles.csv"))
    parser.add_argument("--writes-csv", type=Path, default=Path("presentation_background_ppu_writes.csv"))
    parser.add_argument("--summary", type=Path, default=Path("presentation_backgrounds_summary.txt"))
    parser.add_argument("--preview-dir", type=Path)
    parser.add_argument("--scale", type=int, default=3)
    args = parser.parse_args()

    image = read_ines(args.rom)
    validate_signatures(image.prg)
    profiles = read_profiles(image.prg)
    rows = [extract_background(image.prg, profile) for profile in profiles]
    write_profile_csv(rows, args.profiles_csv)
    write_ppu_csv(rows, args.writes_csv)
    write_summary(rows, args.summary)
    outputs: list[Path] = []
    if args.preview_dir:
        outputs = write_previews(image.prg, image.chr_rom, rows, args.preview_dir, args.scale)

    print(f"profiles: {len(rows)}")
    print(f"exact PPU writes: {sum(len(row.writes) for row in rows)}")
    print(args.profiles_csv)
    print(args.writes_csv)
    print(args.summary)
    for output in outputs[-2:]:
        print(output)


if __name__ == "__main__":
    main()
