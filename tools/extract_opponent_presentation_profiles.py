#!/usr/bin/env python3
"""Extract the fixed-bank Punch-Out!! opponent-presentation graphics table.

A Rev-A opponent-presentation path copies one of 16 records from PRG bank 9 into $06E0-$06EF
through $BCBE, then $BD03 programs the initial MMC2 state as:

    $B000 = $05
    $C000 = record[15]
    $D000 = $00
    $E000 = record[14]

Each 16-byte record also contains four PRG pointers and six setup bytes.  A fifth
pointer immediately following the record feeds the initial OAM-list loader.  This
tool extracts metadata and can render private four-register CHR previews without
embedding ROM graphics in the source tree.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ModuleNotFoundError as exc:
    raise SystemExit("ERROR: Pillow is required (python3 -m pip install Pillow)") from exc

from extract_chr_graphics import CHR_BANK_SIZE, iter_banks, read_ines, render_bank

PRG_BANK_SIZE = 8192
PROFILE_PRG_BANK = 9
PROFILE_COUNT = 16
PROFILE_RECORD_SIZE = 16
PROFILE_TABLE_PTR_OFFSET = 0


@dataclass(frozen=True)
class OpponentPresentationProfile:
    index: int
    table_offset: int
    record_ptr: int
    ptr0: int
    ptr2: int
    setup_bytes: bytes
    ptr10: int
    ptr12: int
    chr_e000: int
    chr_c000: int
    post_record_oam_ptr: int
    asset_alias: int

    @property
    def chr_b000(self) -> int:
        return 0x05

    @property
    def chr_d000(self) -> int:
        return 0x00

    @property
    def chr_config(self) -> tuple[int, int, int, int]:
        return self.chr_b000, self.chr_c000, self.chr_d000, self.chr_e000


def le16(data: bytes, offset: int) -> int:
    return data[offset] | (data[offset + 1] << 8)


def read_profiles(prg: bytes) -> list[OpponentPresentationProfile]:
    start = PROFILE_PRG_BANK * PRG_BANK_SIZE
    bank = prg[start:start + PRG_BANK_SIZE]
    if len(bank) != PRG_BANK_SIZE:
        raise SystemExit("ERROR: ROM does not contain PRG bank 9")

    table_ptr = le16(bank, PROFILE_TABLE_PTR_OFFSET)
    if not (0x8000 <= table_ptr < 0xA000):
        raise SystemExit(f"ERROR: bank-9 profile table pointer ${table_ptr:04X} is invalid")
    table_offset = table_ptr - 0x8000

    raw_rows: list[tuple[int, int, bytes, int]] = []
    for index in range(PROFILE_COUNT):
        record_ptr = le16(bank, table_offset + index * 2)
        if not (0x8000 <= record_ptr <= 0x9FEE):
            raise SystemExit(f"ERROR: profile {index:02d} record pointer ${record_ptr:04X} is invalid")
        record_offset = record_ptr - 0x8000
        record = bank[record_offset:record_offset + PROFILE_RECORD_SIZE]
        if len(record) != PROFILE_RECORD_SIZE:
            raise SystemExit(f"ERROR: profile {index:02d} record is truncated")
        post_ptr = le16(bank, record_offset + PROFILE_RECORD_SIZE)
        raw_rows.append((index, record_ptr, record, post_ptr))

    aliases: dict[bytes, int] = {}
    profiles: list[OpponentPresentationProfile] = []
    for index, record_ptr, record, post_ptr in raw_rows:
        # Setup bytes 4-9 distinguish presentation variants.  Asset aliasing deliberately
        # ignores those six bytes and groups records that reuse all pointer/CHR data.
        asset_signature = record[0:4] + record[10:16] + bytes((post_ptr & 0xFF, post_ptr >> 8))
        alias = aliases.setdefault(asset_signature, index)
        profiles.append(
            OpponentPresentationProfile(
                index=index,
                table_offset=index * 2,
                record_ptr=record_ptr,
                ptr0=le16(record, 0),
                ptr2=le16(record, 2),
                setup_bytes=record[4:10],
                ptr10=le16(record, 10),
                ptr12=le16(record, 12),
                chr_e000=record[14] & 0x1F,
                chr_c000=record[15] & 0x1F,
                post_record_oam_ptr=post_ptr,
                asset_alias=alias,
            )
        )
    return profiles


def write_csv(profiles: list[OpponentPresentationProfile], path: Path) -> None:
    fieldnames = (
        "profile_index", "table_y_offset", "record_ptr",
        "ptr_00", "ptr_02", "setup_04_09", "ptr_0a", "ptr_0c",
        "post_record_oam_ptr", "chr_b000_fd", "chr_c000_fe",
        "chr_d000_fd", "chr_e000_fe", "asset_alias_of", "notes",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for profile in profiles:
            alias_note = "canonical asset record" if profile.asset_alias == profile.index else "presentation/setup variant sharing pointer/CHR assets"
            writer.writerow(
                {
                    "profile_index": f"0x{profile.index:02X}",
                    "table_y_offset": f"0x{profile.table_offset:02X}",
                    "record_ptr": f"0x{profile.record_ptr:04X}",
                    "ptr_00": f"0x{profile.ptr0:04X}",
                    "ptr_02": f"0x{profile.ptr2:04X}",
                    "setup_04_09": profile.setup_bytes.hex(" ").upper(),
                    "ptr_0a": f"0x{profile.ptr10:04X}",
                    "ptr_0c": f"0x{profile.ptr12:04X}",
                    "post_record_oam_ptr": f"0x{profile.post_record_oam_ptr:04X}",
                    "chr_b000_fd": f"0x{profile.chr_b000:02X}",
                    "chr_c000_fe": f"0x{profile.chr_c000:02X}",
                    "chr_d000_fd": f"0x{profile.chr_d000:02X}",
                    "chr_e000_fe": f"0x{profile.chr_e000:02X}",
                    "asset_alias_of": f"0x{profile.asset_alias:02X}",
                    "notes": alias_note,
                }
            )


def labeled_bank_image(chr_rom: bytes, bank_id: int, register: str, scale: int) -> Image.Image:
    start = bank_id * CHR_BANK_SIZE
    bank = chr_rom[start:start + CHR_BANK_SIZE]
    if len(bank) != CHR_BANK_SIZE:
        raise SystemExit(f"ERROR: CHR bank {bank_id:02X} is missing")
    base = render_bank(bank, bank_id, scale, labels=False)
    header = 24
    image = Image.new("RGBA", (base.width, base.height + header), (24, 24, 24, 255))
    image.alpha_composite(base, (0, header))
    draw = ImageDraw.Draw(image)
    draw.text((3, 3), f"{register} -> CHR {bank_id:02X}", fill=(255, 255, 255, 255), font=ImageFont.load_default())
    return image


def render_profile(chr_rom: bytes, profile: OpponentPresentationProfile, scale: int) -> Image.Image:
    entries = (
        (profile.chr_b000, "$B000 low/FD"),
        (profile.chr_c000, "$C000 low/FE"),
        (profile.chr_d000, "$D000 high/FD"),
        (profile.chr_e000, "$E000 high/FE"),
    )
    panels = [labeled_bank_image(chr_rom, bank, label, scale) for bank, label in entries]
    title_h = 30
    cell_w = max(panel.width for panel in panels)
    cell_h = max(panel.height for panel in panels)
    image = Image.new("RGBA", (cell_w * 2, title_h + cell_h * 2), (48, 48, 48, 255))
    draw = ImageDraw.Draw(image)
    draw.text(
        (4, 5),
        f"PRESENTATION PROFILE {profile.index:02X}  ALIAS {profile.asset_alias:02X}  CFG 05/{profile.chr_c000:02X}/00/{profile.chr_e000:02X}",
        fill=(255, 255, 255, 255),
        font=ImageFont.load_default(),
    )
    for index, panel in enumerate(panels):
        image.alpha_composite(panel, ((index & 1) * cell_w, title_h + (index >> 1) * cell_h))
    return image


def write_preview_montage(images: list[Image.Image], path: Path, columns: int = 4) -> None:
    columns = max(1, columns)
    rows = (len(images) + columns - 1) // columns
    cell_w = max(image.width for image in images)
    cell_h = max(image.height for image in images)
    montage = Image.new("RGBA", (cell_w * columns, cell_h * rows), (64, 64, 64, 255))
    for index, image in enumerate(images):
        montage.alpha_composite(image, ((index % columns) * cell_w, (index // columns) * cell_h))
    montage.save(path)


def write_previews(chr_rom: bytes, profiles: list[OpponentPresentationProfile], out_dir: Path, scale: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    images: list[Image.Image] = []
    for profile in profiles:
        image = render_profile(chr_rom, profile, scale)
        image.save(out_dir / f"opponent_presentation_profile_{profile.index:02X}.png")
        images.append(image)
    write_preview_montage(images, out_dir / "opponent_presentation_profiles_montage.png")


def write_summary(profiles: list[OpponentPresentationProfile], path: Path) -> None:
    configs: dict[tuple[int, int, int, int], list[int]] = {}
    aliases: dict[int, list[int]] = {}
    for profile in profiles:
        configs.setdefault(profile.chr_config, []).append(profile.index)
        aliases.setdefault(profile.asset_alias, []).append(profile.index)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A opponent-presentation graphics profiles\n")
        handle.write(f"profiles: {len(profiles)}\n")
        handle.write(f"unique pointer/CHR asset records: {len(aliases)}\n")
        handle.write(f"unique initial MMC2 configurations: {len(configs)}\n\n")
        handle.write("Initial MMC2 configurations ($B000/$C000/$D000/$E000):\n")
        for config, indices in sorted(configs.items()):
            handle.write(
                "  " + "/".join(f"{value:02X}" for value in config)
                + ": " + ", ".join(f"{index:02X}" for index in indices) + "\n"
            )
        handle.write("\nAsset aliases (same four pointers, CHR pair, and OAM-list pointer):\n")
        for canonical, indices in sorted(aliases.items()):
            handle.write(f"  {canonical:02X}: " + ", ".join(f"{index:02X}" for index in indices) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--csv", type=Path, default=Path("opponent_presentation_graphics_profiles.csv"))
    parser.add_argument("--summary", type=Path, default=Path("opponent_presentation_graphics_profiles_summary.txt"))
    parser.add_argument("--preview-dir", type=Path)
    parser.add_argument("--scale", type=int, default=1, choices=range(1, 5))
    args = parser.parse_args()

    image = read_ines(args.rom)
    if image.mapper != 9:
        raise SystemExit(f"ERROR: expected mapper 9/MMC2, ROM reports mapper {image.mapper}")
    profiles = read_profiles(image.prg)
    write_csv(profiles, args.csv)
    write_summary(profiles, args.summary)
    if args.preview_dir:
        write_previews(image.chr_rom, profiles, args.preview_dir, args.scale)

    aliases = len({profile.asset_alias for profile in profiles})
    configs = len({profile.chr_config for profile in profiles})
    print(f"profiles: {len(profiles)}")
    print(f"unique pointer/CHR asset records: {aliases}")
    print(f"unique initial MMC2 configurations: {configs}")
    print(args.csv)
    print(args.summary)
    if args.preview_dir:
        print(args.preview_dir / "opponent_presentation_profiles_montage.png")


if __name__ == "__main__":
    main()
