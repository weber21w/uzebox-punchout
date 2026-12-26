#!/usr/bin/env python3
"""Resolve confirmed Punch-Out!! Rev-A MMC2 CHR configurations.

This report goes beyond the raw register-write audit by recording complete
$B000/$C000/$D000/$E000 configurations at confirmed setup call sites.  It also
captures the two NMI shadow-driven register updates and the dynamic opponent-
presentation profile loader.

The PNG previews are private analysis output.  No ROM graphics are embedded in
this source tree.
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

from extract_chr_graphics import CHR_BANK_SIZE, read_ines, render_bank

PRG_BANK_SIZE = 8192
FIXED_BANK = 13
FIXED_BASE = 0xA000


@dataclass(frozen=True)
class Setup:
    setup_id: str
    cpu_address: int
    context: str
    b000: int | None
    c000: int | None
    d000: int | None
    e000: int | None
    source: str
    confidence: str
    notes: str

    @property
    def fixed(self) -> bool:
        return None not in (self.b000, self.c000, self.d000, self.e000)

    @property
    def config(self) -> tuple[int, int, int, int]:
        if not self.fixed:
            raise ValueError("dynamic setup has no fixed quartet")
        return (int(self.b000), int(self.c000), int(self.d000), int(self.e000))


def fixed_offset(address: int) -> int:
    if not (FIXED_BASE <= address < FIXED_BASE + PRG_BANK_SIZE):
        raise ValueError(f"${address:04X} is outside fixed PRG bank {FIXED_BANK}")
    return FIXED_BANK * PRG_BANK_SIZE + (address - FIXED_BASE)


def expect(prg: bytes, address: int, expected: bytes, label: str) -> None:
    offset = fixed_offset(address)
    actual = prg[offset:offset + len(expected)]
    if actual != expected:
        raise SystemExit(
            f"ERROR: {label} signature mismatch at ${address:04X}: "
            f"expected {expected.hex(' ')}, got {actual.hex(' ')}"
        )


def validate_rom_facts(prg: bytes) -> None:
    # $BF55: A->$E000, 0->$D000, X->$B000/$C000, X->$A9.
    expect(
        prg,
        0xBF55,
        bytes.fromhex("8D 00 E0 A9 00 8D 00 D0 8E 00 B0 8E 00 C0 86 A9 60"),
        "$BF55 CHR helper",
    )

    # Live fight path: $AF43 copies 12 bytes and returns with A equal to source[0].
    expect(prg, 0xAF43, bytes.fromhex("A0 0B B9 4F AF 99 00 02 88 10 F7 60"), "$AF43 OAM seed copy")
    expect(prg, 0xAF4F, bytes.fromhex("5D 00 20 FC 00 FD 20 00 00 FE 20 00"), "$AF4F OAM seed")
    expect(prg, 0xAB8B, bytes.fromhex("20 43 AF A2 05 20 55 BF"), "$AB90 live-fight setup")

    # Confirm fixed immediate call sites and post-helper overrides used below.
    signatures = {
        0xB670: "A2 08 A9 07 20 55 BF A2 04 8E 00 B0",
        0xB6D5: "A9 04 A2 04 20 55 BF",
        0xB70E: "A9 00 A2 05 20 55 BF",
        0xB7FF: "A9 00 A2 07 20 55 BF",
        0xB88D: "A9 07 A2 04 20 55 BF",
        0xB8CB: "A9 07 A2 07 20 55 BF",
        0xB906: "A2 01 86 14 A9 03 20 55 BF 8D 00 B0",
        0xB961: "A9 07 A2 04 AC D3 03 C0 02 D0 02 A2 07 20 55 BF",
        0xBA77: "A9 04 A2 05 20 55 BF",
        0xBD03: "A9 00 8D 00 D0 AD EE 06 8D 00 E0 A9 05 8D 00 B0 AD EF 06 8D 00 C0 85 A9",
        0xBD45: "A2 00 A9 00 20 55 BF",
        0xA5D5: "A5 A9 8D 00 C0",
        0xA5E5: "A5 69 8D 00 E0",
    }
    for address, hex_bytes in signatures.items():
        expect(prg, address, bytes.fromhex(hex_bytes), f"MMC2 setup ${address:04X}")


def setups() -> list[Setup]:
    return [
        Setup(
            "live_fight_base",
            0xAB90,
            "live fight initialization via $AB58",
            0x05, 0x05, 0x00, 0x1D,
            "$AF43 exits with A=$5D from $AF4F[0]; LDX #$05; JSR $BF55; mapper masks A to $1D",
            "high",
            "First confirmed gameplay-fight quartet. $A9 is initialized to $05 for later NMI $C000 restores.",
        ),
        Setup(
            "setup_B666",
            0xB674,
            "fixed-bank graphics setup rooted at $B666",
            0x04, 0x08, 0x00, 0x07,
            "A=$07/X=$08 -> $BF55, then X=$04 -> $B000 at $B679",
            "high",
            "Post-helper override changes only the low-table FD bank.",
        ),
        Setup(
            "reset_path_B6CB",
            0xB6D9,
            "reset/startup graphics path called from $A2DA",
            0x04, 0x04, 0x00, 0x04,
            "A=$04/X=$04 -> $BF55",
            "high",
            "Scene name remains intentionally conservative until palette/nametable callers are traced.",
        ),
        Setup(
            "setup_B70B",
            0xB712,
            "fixed-bank setup called from state path near $A4CC",
            0x05, 0x05, 0x00, 0x00,
            "A=$00/X=$05 -> $BF55",
            "high",
            "Exact screen label remains open.",
        ),
        Setup(
            "presentation_sequence_B7FF",
            0xB803,
            "opponent presentation/attract sequence",
            0x07, 0x07, 0x00, 0x00,
            "A=$00/X=$07 -> $BF55",
            "medium",
            "$B7C0-$B7F8 iterates presentation-profile indices before this common setup.",
        ),
        Setup(
            "setup_B88A",
            0xB891,
            "fixed-bank presentation/setup path",
            0x04, 0x04, 0x00, 0x07,
            "A=$07/X=$04 -> $BF55",
            "high",
            "Exact screen label remains open.",
        ),
        Setup(
            "setup_B8C1",
            0xB8CF,
            "fixed-bank presentation/setup path",
            0x07, 0x07, 0x00, 0x07,
            "A=$07/X=$07 -> $BF55",
            "high",
            "Exact screen label remains open.",
        ),
        Setup(
            "setup_B8FF",
            0xB90C,
            "fixed-bank setup rooted at $B8FF",
            0x03, 0x01, 0x00, 0x03,
            "A=$03/X=$01 -> $BF55, then A=$03 -> $B000 at $B90F",
            "high",
            "Post-helper override makes the low-table FD and high-table FE banks both $03.",
        ),
        Setup(
            "conditional_setup_B957_default",
            0xB96E,
            "conditional fixed-bank setup when $03D3 != $02",
            0x04, 0x04, 0x00, 0x07,
            "A=$07; X defaults to $04; JSR $BF55",
            "high",
            "Shares a quartet with setup_B88A.",
        ),
        Setup(
            "conditional_setup_B957_alt",
            0xB96E,
            "conditional fixed-bank setup when $03D3 == $02",
            0x07, 0x07, 0x00, 0x07,
            "A=$07; X changes to $07 when $03D3==$02; JSR $BF55",
            "high",
            "Shares a quartet with setup_B8C1.",
        ),
        Setup(
            "presentation_base_BA74",
            0xBA7B,
            "opponent presentation base setup",
            0x05, 0x05, 0x00, 0x04,
            "A=$04/X=$05 -> $BF55",
            "medium",
            "Used near the bank-9 presentation-profile copy/apply path.",
        ),
        Setup(
            "blank_chr_BD45",
            0xBD49,
            "all-zero CHR setup",
            0x00, 0x00, 0x00, 0x00,
            "A=$00/X=$00 -> $BF55",
            "high",
            "Likely transition/blanking utility; exact caller-state label remains open.",
        ),
        Setup(
            "presentation_profile_apply",
            0xBD03,
            "16-entry bank-9 opponent-presentation profile apply",
            0x05, None, 0x00, None,
            "$B000=$05; $C000=$06EF; $D000=$00; $E000=$06EE",
            "high",
            "The 16 records resolve $06EE/$06EF to four initial quartets; see opponent_presentation_graphics_profiles.csv.",
        ),
        Setup(
            "nmi_low_fe_restore",
            0xA5D7,
            "NMI low-pattern FE-bank restore",
            None, None, None, None,
            "$A9 -> $C000 when the NMI path tests $17",
            "high",
            "$A9 is the low-pattern FE shadow; $BF55 and $BD03 both maintain it.",
        ),
        Setup(
            "nmi_high_fe_update",
            0xA5E7,
            "NMI high-pattern FE-bank update",
            None, None, None, None,
            "$69 -> $E000 while request byte $60 is active/nonnegative",
            "high",
            "Bank-11 stream token $FD loads the dynamic E000 bank into $69.",
        ),
    ]


def value(value: int | None) -> str:
    return "dynamic" if value is None else f"0x{value:02X}"


def write_csv(rows: list[Setup], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = (
        "setup_id", "cpu_address", "context", "chr_b000_fd", "chr_c000_fe",
        "chr_d000_fd", "chr_e000_fe", "source_evidence", "confidence", "notes",
    )
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "setup_id": row.setup_id,
                    "cpu_address": f"0x{row.cpu_address:04X}",
                    "context": row.context,
                    "chr_b000_fd": value(row.b000),
                    "chr_c000_fe": value(row.c000),
                    "chr_d000_fd": value(row.d000),
                    "chr_e000_fe": value(row.e000),
                    "source_evidence": row.source,
                    "confidence": row.confidence,
                    "notes": row.notes,
                }
            )


def write_summary(rows: list[Setup], path: Path) -> None:
    fixed = [row for row in rows if row.fixed]
    unique: dict[tuple[int, int, int, int], list[str]] = {}
    for row in fixed:
        unique.setdefault(row.config, []).append(row.setup_id)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A resolved MMC2 setup summary\n")
        handle.write(f"fixed setup rows: {len(fixed)}\n")
        handle.write(f"unique fixed quartets: {len(unique)}\n")
        handle.write(f"dynamic/profile rows: {len(rows) - len(fixed)}\n\n")
        handle.write("Live fight base: 05/05/00/1D ($B000/$C000/$D000/$E000)\n\n")
        handle.write("Unique fixed quartets:\n")
        for config, ids in sorted(unique.items()):
            handle.write("  " + "/".join(f"{v:02X}" for v in config) + ": " + ", ".join(ids) + "\n")


def bank_panel(chr_rom: bytes, bank_id: int, register: str, scale: int) -> Image.Image:
    start = bank_id * CHR_BANK_SIZE
    bank = chr_rom[start:start + CHR_BANK_SIZE]
    if len(bank) != CHR_BANK_SIZE:
        raise SystemExit(f"ERROR: CHR bank {bank_id:02X} is missing")
    base = render_bank(bank, bank_id, scale, labels=False)
    header = 24
    image = Image.new("RGBA", (base.width, base.height + header), (24, 24, 24, 255))
    image.alpha_composite(base, (0, header))
    ImageDraw.Draw(image).text(
        (3, 3), f"{register} -> CHR {bank_id:02X}", fill=(255, 255, 255, 255), font=ImageFont.load_default()
    )
    return image


def render_setup(chr_rom: bytes, row: Setup, scale: int) -> Image.Image:
    entries = zip(row.config, ("$B000 low/FD", "$C000 low/FE", "$D000 high/FD", "$E000 high/FE"))
    panels = [bank_panel(chr_rom, bank, register, scale) for bank, register in entries]
    title_h = 32
    cell_w = max(panel.width for panel in panels)
    cell_h = max(panel.height for panel in panels)
    image = Image.new("RGBA", (2 * cell_w, title_h + 2 * cell_h), (48, 48, 48, 255))
    draw = ImageDraw.Draw(image)
    draw.text(
        (4, 5),
        f"{row.setup_id}  " + "/".join(f"{v:02X}" for v in row.config),
        fill=(255, 255, 255, 255),
        font=ImageFont.load_default(),
    )
    for index, panel in enumerate(panels):
        image.alpha_composite(panel, ((index & 1) * cell_w, title_h + (index >> 1) * cell_h))
    return image


def write_previews(chr_rom: bytes, rows: list[Setup], out_dir: Path, scale: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    unique: dict[tuple[int, int, int, int], Setup] = {}
    for row in rows:
        if row.fixed:
            unique.setdefault(row.config, row)

    images: list[Image.Image] = []
    for config, row in unique.items():
        image = render_setup(chr_rom, row, scale)
        filename = "mmc2_" + "_".join(f"{value:02x}" for value in config) + f"_{row.setup_id}.png"
        image.save(out_dir / filename)
        images.append(image)
        if row.setup_id == "live_fight_base":
            image.save(out_dir / "live_fight_base_mmc2.png")

    columns = 3
    cell_w = max(image.width for image in images)
    cell_h = max(image.height for image in images)
    rows_count = (len(images) + columns - 1) // columns
    montage = Image.new("RGBA", (columns * cell_w, rows_count * cell_h), (64, 64, 64, 255))
    for index, image in enumerate(images):
        montage.alpha_composite(image, ((index % columns) * cell_w, (index // columns) * cell_h))
    montage.save(out_dir / "resolved_mmc2_setups_montage.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--csv", type=Path, default=Path("mmc2_scene_setups.csv"))
    parser.add_argument("--summary", type=Path, default=Path("mmc2_scene_setups_summary.txt"))
    parser.add_argument("--preview-dir", type=Path)
    parser.add_argument("--scale", type=int, default=1, choices=range(1, 5))
    args = parser.parse_args()

    image = read_ines(args.rom)
    if image.mapper != 9:
        raise SystemExit(f"ERROR: expected mapper 9/MMC2, ROM reports mapper {image.mapper}")
    validate_rom_facts(image.prg)
    rows = setups()
    write_csv(rows, args.csv)
    write_summary(rows, args.summary)
    if args.preview_dir:
        write_previews(image.chr_rom, rows, args.preview_dir, args.scale)

    fixed = [row for row in rows if row.fixed]
    print(f"resolved fixed rows: {len(fixed)}")
    print(f"unique fixed quartets: {len({row.config for row in fixed})}")
    print(f"dynamic/profile rows: {len(rows) - len(fixed)}")
    print(args.csv)
    print(args.summary)
    if args.preview_dir:
        print(args.preview_dir / "live_fight_base_mmc2.png")
        print(args.preview_dir / "resolved_mmc2_setups_montage.png")


if __name__ == "__main__":
    main()
