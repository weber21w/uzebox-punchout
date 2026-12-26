#!/usr/bin/env python3
"""Expand Punch-Out!! Rev-A opponent-presentation pose records into NES OAM.

The bank-9 profile record's pointer at +$02 selects a two-entry pose table.  The
fixed-bank $C85C renderer expands each pose through the original position
($C978), attribute ($CC8B), and tile ($D176) command interpreters.  This tool
executes those original routines with a small official-opcode 6502 interpreter,
then exports deterministic pose and per-sprite manifests.

Private PNG previews render sprites from the profile's initial high/FE MMC2 CHR
bank ($E000) and either 11-byte presentation palette patch.  The project source
does not embed ROM graphics or generated pose pixels.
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
from extract_palette_profiles import NES_RGB, PRESENTATION_PATCH_DEST, PRESENTATION_PATCH_SIZE, read_bank9_bytes
from mini6502 import CPU

PRG_BANK_SIZE = 8192
OAM_BASE = 0x0200
OAM_SIZE = 256
POSE_TABLE_PTR_OFFSET = 2
POSE_COUNT = 2
POSE_RENDER_ENTRY = 0xC85C
OAM_HIDDEN_Y = 0xF8
LATCH_SPRITE_COUNT = 3
OAM_SEED_ADDRESS = 0xAF4F
OAM_SEED_SIZE = 12


@dataclass(frozen=True)
class Sprite:
    oam_index: int
    y_raw: int
    tile: int
    attr: int
    x: int

    @property
    def y(self) -> int:
        return (self.y_raw + 1) & 0xFF

    @property
    def palette(self) -> int:
        return self.attr & 0x03

    @property
    def behind_bg(self) -> bool:
        return bool(self.attr & 0x20)

    @property
    def hflip(self) -> bool:
        return bool(self.attr & 0x40)

    @property
    def vflip(self) -> bool:
        return bool(self.attr & 0x80)


@dataclass(frozen=True)
class Pose:
    profile_index: int
    asset_alias: int
    pose_slot: int
    pose_ptr: int
    ptr2: int
    oam_seed_ptr: int
    chr_bank: int
    steps: int
    sprites: tuple[Sprite, ...]
    oam_sha1: str

    @property
    def bbox(self) -> tuple[int, int, int, int] | None:
        if not self.sprites:
            return None
        return (
            min(sprite.x for sprite in self.sprites),
            min(sprite.y for sprite in self.sprites),
            max(sprite.x + 7 for sprite in self.sprites),
            max(sprite.y + 7 for sprite in self.sprites),
        )

    @property
    def tiles(self) -> tuple[int, ...]:
        return tuple(sorted({sprite.tile for sprite in self.sprites}))

    @property
    def palettes(self) -> tuple[int, ...]:
        return tuple(sorted({sprite.palette for sprite in self.sprites}))


def le16(data: bytes | bytearray, offset: int) -> int:
    return data[offset] | (data[offset + 1] << 8)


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
    expect(prg, 0xAF43, 13, 0xA000, bytes.fromhex("A0 0B B9 4F AF 99 00 02 88 10 F7 60"), "$AF43 OAM latch seed copy")
    expect(prg, 0xAF4F, 13, 0xA000, bytes.fromhex("5D 00 20 FC 00 FD 20 00 00 FE 20 00"), "$AF4F OAM latch seed")
    expect(prg, 0xBEED, 13, 0xA000, bytes.fromhex("B1 E0 C9 FF F0 0B C8 AA B1 E0 C8 20 FF BE 4C ED BE 60"), "$BEED OAM patch-list loader")
    expect(prg, 0xC85C, 14, 0xC000, bytes.fromhex("AD E2 06 85 E0 AD E3 06 85 E1 A4 A1 B1 E0 85 A3"), "$C85C profile pose-table entry")
    expect(prg, 0xC978, 14, 0xC000, bytes.fromhex("A6 AA B1 A3 C8 85 B2 18 65 B0 9D 0F 02"), "$C978 position stream")
    expect(prg, 0xCC8B, 14, 0xC000, bytes.fromhex("A4 A5 B1 A3 C8 85 A6 B1 A3 C8 84 A5 85 A7"), "$CC8B attribute stream")
    expect(prg, 0xD176, 14, 0xC000, bytes.fromhex("A4 A5 A6 AA B1 A3 F0 EF C8 85 A8 84 A5"), "$D176 tile stream")


def make_memory(prg: bytes, selected_bank: int = 9) -> bytearray:
    if len(prg) < 16 * PRG_BANK_SIZE:
        raise SystemExit("ERROR: expected 16 8-KiB PRG banks")
    memory = bytearray(65536)
    memory[0x8000:0xA000] = prg[selected_bank * PRG_BANK_SIZE:(selected_bank + 1) * PRG_BANK_SIZE]
    memory[0xA000:0xC000] = prg[13 * PRG_BANK_SIZE:14 * PRG_BANK_SIZE]
    memory[0xC000:0xE000] = prg[14 * PRG_BANK_SIZE:15 * PRG_BANK_SIZE]
    memory[0xE000:0x10000] = prg[15 * PRG_BANK_SIZE:16 * PRG_BANK_SIZE]
    return memory


def apply_oam_patch_list(memory: bytearray, pointer: int) -> None:
    cursor = pointer
    for _ in range(128):
        destination = memory[cursor]
        cursor += 1
        if destination == 0xFF:
            return
        length = memory[cursor]
        cursor += 1
        if cursor + length > 0xA000:
            raise SystemExit(f"ERROR: OAM patch list ${pointer:04X} overruns bank 9")
        memory[OAM_BASE + destination:OAM_BASE + destination + length] = memory[cursor:cursor + length]
        cursor += length
    raise SystemExit(f"ERROR: OAM patch list ${pointer:04X} has no terminator")


def initial_memory(prg: bytes, profile: OpponentPresentationProfile) -> bytearray:
    memory = make_memory(prg)
    for offset in range(0, OAM_SIZE, 4):
        memory[OAM_BASE + offset] = OAM_HIDDEN_Y
    memory[OAM_BASE:OAM_BASE + OAM_SEED_SIZE] = memory[OAM_SEED_ADDRESS:OAM_SEED_ADDRESS + OAM_SEED_SIZE]
    apply_oam_patch_list(memory, profile.post_record_oam_ptr)
    memory[0x06E2] = profile.ptr2 & 0xFF
    memory[0x06E3] = profile.ptr2 >> 8
    return memory


def extract_pose(prg: bytes, profile: OpponentPresentationProfile, pose_slot: int) -> Pose:
    memory = initial_memory(prg, profile)
    pose_ptr = le16(memory, profile.ptr2 + pose_slot * 2)
    if not (0x8000 <= pose_ptr < 0xA000):
        raise SystemExit(f"ERROR: profile {profile.index:02X} pose {pose_slot} pointer ${pose_ptr:04X} is invalid")
    memory[0x00A1] = pose_slot * 2
    cpu = CPU(memory)
    steps = cpu.call(POSE_RENDER_ENTRY, maxsteps=200000)
    oam = bytes(memory[OAM_BASE:OAM_BASE + OAM_SIZE])
    sprites: list[Sprite] = []
    for index in range(LATCH_SPRITE_COUNT, 64):
        start = index * 4
        y_raw, tile, attr, x = oam[start:start + 4]
        if y_raw < 0xEF:
            sprites.append(Sprite(index, y_raw, tile, attr, x))
    return Pose(
        profile_index=profile.index,
        asset_alias=profile.asset_alias,
        pose_slot=pose_slot,
        pose_ptr=pose_ptr,
        ptr2=profile.ptr2,
        oam_seed_ptr=profile.post_record_oam_ptr,
        chr_bank=profile.chr_e000,
        steps=steps,
        sprites=tuple(sprites),
        oam_sha1=hashlib.sha1(oam).hexdigest()[:12],
    )


def write_pose_csv(poses: list[Pose], path: Path) -> None:
    fields = (
        "profile_index", "asset_alias_of", "pose_slot", "pose_ptr", "pose_table_ptr",
        "oam_seed_ptr", "high_fe_chr_bank", "sprite_count", "bbox_x0", "bbox_y0",
        "bbox_x1", "bbox_y1", "tiles", "palettes", "hflip_count", "vflip_count",
        "priority_behind_count", "emulated_instructions", "oam_sha1_12", "notes",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for pose in poses:
            bbox = pose.bbox or (None, None, None, None)
            writer.writerow(
                {
                    "profile_index": f"0x{pose.profile_index:02X}",
                    "asset_alias_of": f"0x{pose.asset_alias:02X}",
                    "pose_slot": pose.pose_slot,
                    "pose_ptr": f"0x{pose.pose_ptr:04X}",
                    "pose_table_ptr": f"0x{pose.ptr2:04X}",
                    "oam_seed_ptr": f"0x{pose.oam_seed_ptr:04X}",
                    "high_fe_chr_bank": f"0x{pose.chr_bank:02X}",
                    "sprite_count": len(pose.sprites),
                    "bbox_x0": "" if bbox[0] is None else bbox[0],
                    "bbox_y0": "" if bbox[1] is None else bbox[1],
                    "bbox_x1": "" if bbox[2] is None else bbox[2],
                    "bbox_y1": "" if bbox[3] is None else bbox[3],
                    "tiles": " ".join(f"{value:02X}" for value in pose.tiles),
                    "palettes": " ".join(str(value) for value in pose.palettes),
                    "hflip_count": sum(sprite.hflip for sprite in pose.sprites),
                    "vflip_count": sum(sprite.vflip for sprite in pose.sprites),
                    "priority_behind_count": sum(sprite.behind_bg for sprite in pose.sprites),
                    "emulated_instructions": pose.steps,
                    "oam_sha1_12": pose.oam_sha1,
                    "notes": "canonical asset pose" if pose.asset_alias == pose.profile_index else "alias profile reusing canonical pose data",
                }
            )


def write_sprite_csv(poses: list[Pose], path: Path) -> None:
    fields = (
        "profile_index", "asset_alias_of", "pose_slot", "pose_ptr", "oam_index",
        "x", "y", "y_raw", "tile", "attr", "palette", "priority_behind_bg",
        "hflip", "vflip", "high_fe_chr_bank",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for pose in poses:
            for sprite in pose.sprites:
                writer.writerow(
                    {
                        "profile_index": f"0x{pose.profile_index:02X}",
                        "asset_alias_of": f"0x{pose.asset_alias:02X}",
                        "pose_slot": pose.pose_slot,
                        "pose_ptr": f"0x{pose.pose_ptr:04X}",
                        "oam_index": f"0x{sprite.oam_index:02X}",
                        "x": sprite.x,
                        "y": sprite.y,
                        "y_raw": f"0x{sprite.y_raw:02X}",
                        "tile": f"0x{sprite.tile:02X}",
                        "attr": f"0x{sprite.attr:02X}",
                        "palette": sprite.palette,
                        "priority_behind_bg": int(sprite.behind_bg),
                        "hflip": int(sprite.hflip),
                        "vflip": int(sprite.vflip),
                        "high_fe_chr_bank": f"0x{pose.chr_bank:02X}",
                    }
                )


def sprite_palette(patch: bytes, palette_id: int) -> tuple[tuple[int, int, int, int], ...]:
    palette_ram = [0x0F] * 32
    for offset, value in enumerate(patch):
        palette_ram[PRESENTATION_PATCH_DEST + offset] = value & 0x3F
    colors = [(0, 0, 0, 0)]
    base = 0x11 + palette_id * 4
    for color in range(3):
        value = palette_ram[base + color] & 0x3F
        colors.append(NES_RGB[value] + (255,))
    return tuple(colors)


def checkerboard(width: int, height: int, size: int = 8) -> Image.Image:
    image = Image.new("RGBA", (width, height), (42, 42, 42, 255))
    draw = ImageDraw.Draw(image)
    for y in range(0, height, size):
        for x in range(0, width, size):
            if ((x // size) + (y // size)) & 1:
                draw.rectangle((x, y, x + size - 1, y + size - 1), fill=(58, 58, 58, 255))
    return image


def render_pose(chr_rom: bytes, pose: Pose, patch: bytes, scale: int = 3) -> Image.Image:
    bbox = pose.bbox or (0, 0, 7, 7)
    pad = 8
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(255, bbox[2] + pad)
    y1 = min(239, bbox[3] + pad)
    canvas = checkerboard(x1 - x0 + 1, y1 - y0 + 1)
    bank_start = pose.chr_bank * CHR_BANK_SIZE
    bank = chr_rom[bank_start:bank_start + CHR_BANK_SIZE]
    if len(bank) != CHR_BANK_SIZE:
        raise SystemExit(f"ERROR: missing CHR bank {pose.chr_bank:02X}")

    # Draw high OAM indices first so lower indices retain NES sprite priority.
    for sprite in reversed(pose.sprites):
        tile_start = sprite.tile * TILE_BYTES
        pixels = decode_tile(bank[tile_start:tile_start + TILE_BYTES])
        colors = sprite_palette(patch, sprite.palette)
        tile = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        tile.putdata([colors[value] for value in pixels])
        if sprite.hflip:
            tile = tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if sprite.vflip:
            tile = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        canvas.alpha_composite(tile, (sprite.x - x0, sprite.y - y0))

    if scale != 1:
        canvas = canvas.resize((canvas.width * scale, canvas.height * scale), Image.Resampling.NEAREST)
    return canvas


def panel(chr_rom: bytes, pose: Pose, patch: bytes, variant: str, scale: int) -> Image.Image:
    art = render_pose(chr_rom, pose, patch, scale)
    header = 36
    width = max(art.width, 260)
    image = Image.new("RGBA", (width, header + art.height), (28, 28, 28, 255))
    image.alpha_composite(art, ((width - art.width) // 2, header))
    draw = ImageDraw.Draw(image)
    draw.text((5, 4), f"POSE {pose.pose_slot}  ${pose.pose_ptr:04X}  PAL {variant}", fill=(255, 255, 255, 255), font=ImageFont.load_default())
    bbox = pose.bbox or (0, 0, 0, 0)
    draw.text((5, 18), f"{len(pose.sprites)} sprites  bbox {bbox[0]},{bbox[1]}-{bbox[2]},{bbox[3]}  CHR {pose.chr_bank:02X}", fill=(205, 205, 205, 255), font=ImageFont.load_default())
    return image


def render_canonical_profiles(
    image_prg: bytes,
    chr_rom: bytes,
    profiles: list[OpponentPresentationProfile],
    pose_map: dict[tuple[int, int], Pose],
    out_dir: Path,
    scale: int,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    for profile in profiles:
        if profile.asset_alias != profile.index:
            continue
        patch_a = read_bank9_bytes(image_prg, profile.ptr10, PRESENTATION_PATCH_SIZE)
        patch_b = read_bank9_bytes(image_prg, profile.ptr12, PRESENTATION_PATCH_SIZE)
        panels = [
            panel(chr_rom, pose_map[(profile.index, 0)], patch_a, "A", scale),
            panel(chr_rom, pose_map[(profile.index, 1)], patch_a, "A", scale),
            panel(chr_rom, pose_map[(profile.index, 0)], patch_b, "B", scale),
            panel(chr_rom, pose_map[(profile.index, 1)], patch_b, "B", scale),
        ]
        cell_w = max(p.width for p in panels)
        cell_h = max(p.height for p in panels)
        title_h = 32
        result = Image.new("RGBA", (cell_w * 2, title_h + cell_h * 2), (48, 48, 48, 255))
        draw = ImageDraw.Draw(result)
        draw.text(
            (5, 6),
            f"PRESENTATION ASSET {profile.index:02X}  OAM ${profile.post_record_oam_ptr:04X}  CFG 05/{profile.chr_c000:02X}/00/{profile.chr_e000:02X}",
            fill=(255, 255, 255, 255),
            font=ImageFont.load_default(),
        )
        for i, item in enumerate(panels):
            result.alpha_composite(item, ((i & 1) * cell_w, title_h + (i >> 1) * cell_h))
        path = out_dir / f"presentation_asset_{profile.index:02X}_poses.png"
        result.save(path)
        outputs.append(path)

    if outputs:
        images = [Image.open(path).convert("RGBA") for path in outputs]
        cell_w = max(im.width for im in images)
        cell_h = max(im.height for im in images)
        columns = 2
        rows = (len(images) + columns - 1) // columns
        montage = Image.new("RGBA", (cell_w * columns, cell_h * rows), (64, 64, 64, 255))
        for index, item in enumerate(images):
            montage.alpha_composite(item, ((index % columns) * cell_w, (index // columns) * cell_h))
        montage_path = out_dir / "presentation_oam_poses_montage.png"
        montage.save(montage_path)
        outputs.append(montage_path)
    return outputs


def write_summary(profiles: list[OpponentPresentationProfile], poses: list[Pose], path: Path) -> None:
    canonical = [profile for profile in profiles if profile.asset_alias == profile.index]
    unique_pose_ptrs = sorted({pose.pose_ptr for pose in poses})
    canonical_poses = [pose for pose in poses if pose.asset_alias == pose.profile_index]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A opponent-presentation OAM pose extraction\n")
        handle.write(f"profiles: {len(profiles)}\n")
        handle.write(f"canonical asset groups: {len(canonical)}\n")
        handle.write(f"profile pose rows: {len(poses)}\n")
        handle.write(f"unique pose pointers: {len(unique_pose_ptrs)}\n")
        handle.write(f"canonical visible sprites across both poses: {sum(len(p.sprites) for p in canonical_poses)}\n")
        handle.write(f"sprite count range per pose: {min(len(p.sprites) for p in canonical_poses)}-{max(len(p.sprites) for p in canonical_poses)}\n\n")
        handle.write("Expansion chain:\n")
        handle.write("  profile +$02 -> two-entry pose table\n")
        handle.write("  $C85C -> $C978 position stream -> $CC8B attribute stream -> $D176 tile stream\n")
        handle.write("  $BEED post-record patch seeds OAM fields before pose expansion\n")
        handle.write("  $AF4F installs the three MMC2 latch-trigger sprites at OAM 0-2\n\n")
        handle.write("Canonical pose groups:\n")
        for profile in canonical:
            p0 = next(p for p in poses if p.profile_index == profile.index and p.pose_slot == 0)
            p1 = next(p for p in poses if p.profile_index == profile.index and p.pose_slot == 1)
            handle.write(
                f"  {profile.index:02X}: ptr2 ${profile.ptr2:04X}, OAM seed ${profile.post_record_oam_ptr:04X}, "
                f"CHR E=${profile.chr_e000:02X}; pose0 ${p0.pose_ptr:04X}/{len(p0.sprites)} sprites, "
                f"pose1 ${p1.pose_ptr:04X}/{len(p1.sprites)} sprites\n"
            )
        handle.write("\nNotes:\n")
        handle.write("  Preview rendering uses the initial $E000 high/FE CHR bank and the exact 11-byte A/B palette patch.\n")
        handle.write("  Profile names remain unassigned; the table is still labeled by ROM profile/asset index.\n")
        handle.write("  This pass extracts presentation poses, not the live-fight Mac/opponent animation streams.\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--pose-csv", type=Path, default=Path("presentation_oam_poses.csv"))
    parser.add_argument("--sprite-csv", type=Path, default=Path("presentation_oam_sprites.csv"))
    parser.add_argument("--summary", type=Path, default=Path("presentation_oam_poses_summary.txt"))
    parser.add_argument("--preview-dir", type=Path)
    parser.add_argument("--scale", type=int, default=3, choices=range(1, 7))
    args = parser.parse_args()

    image = read_ines(args.rom)
    if image.mapper != 9:
        raise SystemExit(f"ERROR: expected mapper 9/MMC2, ROM reports mapper {image.mapper}")
    validate_signatures(image.prg)
    profiles = read_profiles(image.prg)
    poses = [extract_pose(image.prg, profile, pose_slot) for profile in profiles for pose_slot in range(POSE_COUNT)]
    write_pose_csv(poses, args.pose_csv)
    write_sprite_csv(poses, args.sprite_csv)
    write_summary(profiles, poses, args.summary)

    outputs: list[Path] = []
    if args.preview_dir:
        pose_map = {(pose.profile_index, pose.pose_slot): pose for pose in poses}
        outputs = render_canonical_profiles(image.prg, image.chr_rom, profiles, pose_map, args.preview_dir, args.scale)

    canonical_poses = [pose for pose in poses if pose.asset_alias == pose.profile_index]
    print(f"profiles: {len(profiles)}")
    print(f"canonical asset groups: {len({p.asset_alias for p in profiles})}")
    print(f"profile pose rows: {len(poses)}")
    print(f"unique pose pointers: {len({pose.pose_ptr for pose in poses})}")
    print(f"canonical visible sprites: {sum(len(pose.sprites) for pose in canonical_poses)}")
    print(args.pose_csv)
    print(args.sprite_csv)
    print(args.summary)
    if outputs:
        print(outputs[-1])


if __name__ == "__main__":
    main()
