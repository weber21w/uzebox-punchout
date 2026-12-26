#!/usr/bin/env python3
"""Bridge proven fight frame codes to the Rev-A live graphics renderer.

This pass executes the original fixed-bank $C550 frame-command dispatcher for
all currently proven per-opponent frame-code bindings, then resolves the
resulting $A0/$A1 state through the exact $C890 live graphics header/pointer
families.  It also executes one representative reset-baseline $C890 render per
fight profile and exports the resulting OAM write footprint.

The reset-baseline render is diagnostic, not a final standalone metasprite:
several $C890 record families intentionally transform persistent OAM seeded by
other fight layers or earlier poses.  The CSV distinguishes direct/full family
records from relative/overlay records and keeps this dependency explicit.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ModuleNotFoundError as exc:
    raise SystemExit("ERROR: Pillow is required (python3 -m pip install Pillow)") from exc

from extract_chr_graphics import CHR_BANK_SIZE, TILE_BYTES, decode_tile, read_ines
from extract_palette_profiles import FIGHT_ROWS, NES_RGB, read_fight_profiles
from mini6502 import CPU

PRG_BANK_SIZE = 8192
OAM_BASE = 0x0200
OAM_SIZE = 256
C550_ENTRY = 0xC550
C890_ENTRY = 0xC890
TRAMPOLINE = 0x0700
TRAMPOLINE_RETURN = TRAMPOLINE + 3
LIVE_CHR_HIGH_FE = 0x1D

REV_A_SIGNATURES = {
    0xAA6E: bytes.fromhex("A2 00 A8 F0 02 A0 03 B9 81 AA 95 80 C8 E8 E0 03 D0 F5 60 08 01 FF 10 02 FE"),
    0xC550: bytes.fromhex("A4 93 B1 94 E6 93 29 0F AA B1 94 C8 20 99 BF 20 D4 AE"),
    0xC890: bytes.fromhex("A5 A0 F0 FB AA A9 50 85 E7 A4 03 B9 00 80 85 E0 B9 01 80 85 E1"),
}

NAME_ALIASES = {
    "Glass Joe": "Glass Joe",
    "Don Flamenco 1": "Don Flamenco 1",
    "Don Flamenco 2": "Don Flamenco 2",
    "King Hippo": "King Hippo",
    "Von Kaiser": "Von Kaiser",
    "Great Tiger": "Great Tiger",
    "Bald Bull demo": "Bald Bull demo/attract",
    "Bald Bull demo/attract": "Bald Bull demo/attract",
    "Bald Bull 1": "Bald Bull 1",
    "Bald Bull 2": "Bald Bull 2",
    "Mr. Sandman": "Mr. Sandman",
    "Soda Popinski": "Soda Popinski",
    "Super Macho Man": "Super Macho Man",
    "Piston Honda 1": "Piston Honda 1",
    "Piston Honda 2": "Piston Honda 2",
    "Mike Tyson / Mr. Dream": "Mike Tyson",
    "Mike Tyson": "Mike Tyson",
}

@dataclass(frozen=True)
class Binding:
    opponent: str
    frame_code: int
    stream_ptr: int
    source: str

@dataclass(frozen=True)
class Header:
    opponent: str
    raw_match: int
    body_bank: int
    matchup: int
    root_ptr: int
    family0_ptr: int
    family1_ptr: int
    family2_ptr: int
    profile_ptr: int
    base_b0: int
    base_b1: int

@dataclass
class StateRow:
    binding: Binding
    header: Header
    status: str
    instructions: int = 0
    pc93: int = 0
    delay92: int = 0
    a0: int = 0
    a1: int = 0
    b0: int = 0
    b1: int = 0
    family: str = ""
    family_selector: int = 0
    family_table_ptr: int = 0
    pose_ptr: int = 0
    error: str = ""


def le16(data: bytes | bytearray, offset: int) -> int:
    return data[offset] | (data[offset + 1] << 8)


def validate_rev_a_signatures(prg: bytes) -> None:
    """Reject other revisions before executing fixed-address renderer code."""
    for address, expected in REV_A_SIGNATURES.items():
        offset = 14 * PRG_BANK_SIZE + (address - 0xC000)
        actual = prg[offset:offset + len(expected)]
        if actual != expected:
            raise SystemExit(
                f"ERROR: Rev-A signature mismatch at ${address:04X}: "
                f"expected {expected.hex(' ')}, got {actual.hex(' ')}"
            )


def make_memory(prg: bytes, header: Header) -> bytearray:
    memory = bytearray(65536)
    bank = header.body_bank
    memory[0x8000:0xA000] = prg[bank * PRG_BANK_SIZE:(bank + 1) * PRG_BANK_SIZE]
    memory[0xA000:0xC000] = prg[13 * PRG_BANK_SIZE:14 * PRG_BANK_SIZE]
    memory[0xC000:0xE000] = prg[14 * PRG_BANK_SIZE:15 * PRG_BANK_SIZE]
    memory[0xE000:0x10000] = prg[15 * PRG_BANK_SIZE:16 * PRG_BANK_SIZE]
    memory[0x0002] = bank
    memory[0x0003] = header.matchup
    source = bank * PRG_BANK_SIZE + (header.profile_ptr - 0x8000)
    memory[0x05A0:0x0600] = prg[source:source + 0x60]
    # $AB65 -> $AA6E initializes the geometry interpreter for this profile.
    # Leaving $80/$81/$82 at zero collapses vertical placement and tile strides.
    geometry = CPU(memory)
    geometry.a = memory[0x05CC]
    geometry.call(0xAA6E)
    memory[0x00B0] = header.base_b0
    memory[0x00B1] = header.base_b1
    # Match $AF38 then $AF43: every OAM byte is $F8, then three MMC2 latch sprites.
    memory[OAM_BASE:OAM_BASE + OAM_SIZE] = bytes([0xF8]) * OAM_SIZE
    memory[OAM_BASE:OAM_BASE + 12] = memory[0xAF4F:0xAF5B]
    memory[0x00A9] = 0x05
    memory[0x0069] = LIVE_CHR_HIGH_FE
    return memory


def call_dispatch_routine(memory: bytearray, address: int, max_steps: int = 300000) -> int:
    """Call a routine that may consume its own JSR return address.

    $AED4 dispatches by popping the return address of its caller, so CPU.call's
    simple depth counter cannot represent $C550 directly.  A RAM JSR trampoline
    gives the ROM code a genuine outer return address; execution stops as soon
    as the handler returns to the byte after that JSR.
    """
    memory[TRAMPOLINE:TRAMPOLINE + 4] = bytes((0x20, address & 0xFF, address >> 8, 0xEA))
    cpu = CPU(memory)
    cpu.pc = TRAMPOLINE
    cpu.depth = 0
    for steps in range(1, max_steps + 1):
        cpu.step()
        if cpu.pc == TRAMPOLINE_RETURN:
            return steps
    raise RuntimeError(f"${address:04X} timeout after {max_steps} instructions")


def read_headers(prg: bytes) -> list[Header]:
    headers: list[Header] = []
    for raw_match, name, body_bank, matchup in FIGHT_ROWS:
        bank_start = body_bank * PRG_BANK_SIZE
        header_off = bank_start + matchup
        root_ptr = le16(prg, header_off)
        profile_ptr = le16(prg, header_off + 14)
        root_off = bank_start + (root_ptr - 0x8000)
        family0_ptr = le16(prg, root_off)
        family1_ptr = le16(prg, root_off + 2)
        family2_ptr = le16(prg, root_off + 4)
        profile_off = bank_start + (profile_ptr - 0x8000)
        base_b0 = prg[profile_off + 0x2E]
        base_b1 = prg[profile_off + 0x2F]
        headers.append(Header(name, raw_match, body_bank, matchup, root_ptr,
                              family0_ptr, family1_ptr, family2_ptr,
                              profile_ptr, base_b0, base_b1))
    return headers


def parse_csv_bindings(path: Path, default_name: str | None = None) -> list[Binding]:
    if not path.exists():
        return []
    rows: list[Binding] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            status = row.get("status", "proven")
            if status != "proven":
                continue
            name = row.get("name") or row.get("opponent") or default_name
            ptr = row.get("ptr") or row.get("pointer")
            if not name or not ptr:
                continue
            canonical = NAME_ALIASES.get(name.strip())
            if canonical is None:
                continue
            rows.append(Binding(canonical, int(row["frame_code"], 16), int(ptr, 16), path.name))
    return rows


def parse_bank5_markdown(path: Path) -> list[Binding]:
    rows: list[Binding] = []
    pattern = re.compile(r"^(.*?)\s+code=\$([0-9A-Fa-f]{2}).*?ptr=\$([0-9A-Fa-f]{4})\s+bound$")
    in_rows = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "## Proven binding rows":
            in_rows = True
            continue
        if in_rows and line.startswith("## "):
            break
        match = pattern.match(line.strip())
        if not match:
            continue
        canonical = NAME_ALIASES.get(match.group(1).strip())
        if canonical:
            rows.append(Binding(canonical, int(match.group(2), 16), int(match.group(3), 16), path.name))
    return rows


def load_bindings(project_root: Path) -> list[Binding]:
    docs = project_root / "docs"
    rows: list[Binding] = []
    rows += parse_csv_bindings(docs / "bank0_frame_command_binding_trace.csv")
    rows += parse_csv_bindings(docs / "bank1_frame_command_binding_trace.csv", "King Hippo")
    rows += parse_csv_bindings(docs / "bank2_frame_command_binding_trace.csv")
    rows += parse_csv_bindings(docs / "bank3_frame_command_binding_trace.csv")
    rows += parse_csv_bindings(docs / "bank4_frame_command_binding_trace.csv")
    rows += parse_bank5_markdown(docs / "bank5_frame_command_bindings.md")
    # De-duplicate aliases/table rows while preserving deterministic order.
    unique: dict[tuple[str, int, int], Binding] = {}
    for row in rows:
        unique[(row.opponent, row.frame_code, row.stream_ptr)] = row
    return sorted(unique.values(), key=lambda item: (item.opponent, item.frame_code, item.stream_ptr))


def resolve_pose(memory: bytearray, header: Header, a0: int, a1: int) -> tuple[str, int, int, int]:
    if a0 == 0:
        return "none", 0, 0, 0
    if a1 < 0x80:
        family, selector, table = "family0_full", a1, header.family0_ptr
    elif a1 < 0xC0:
        family, selector, table = "family1_relative", a1 - 0x80, header.family1_ptr
    else:
        family, selector, table = "family2_relative", a1 - 0xC0, header.family2_ptr
    if not (0x8000 <= table < 0xA000) or table + selector + 1 >= 0xA000:
        return family, selector, table, 0
    return family, selector, table, le16(memory, table + selector)


def execute_binding(prg: bytes, header: Header, binding: Binding) -> tuple[StateRow, bytearray]:
    memory = make_memory(prg, header)
    memory[0x0094] = binding.stream_ptr & 0xFF
    memory[0x0095] = binding.stream_ptr >> 8
    memory[0x0093] = 0
    row = StateRow(binding=binding, header=header, status="ok")
    try:
        row.instructions = call_dispatch_routine(memory, C550_ENTRY)
        row.pc93 = memory[0x0093]
        row.delay92 = memory[0x0092]
        row.a0 = memory[0x00A0]
        row.a1 = memory[0x00A1]
        row.b0 = memory[0x00B0]
        row.b1 = memory[0x00B1]
        row.family, row.family_selector, row.family_table_ptr, row.pose_ptr = resolve_pose(
            memory, header, row.a0, row.a1
        )
        if row.a0 == 0:
            row.status = "no_graphics_write_on_first_dispatch"
        elif row.pose_ptr == 0:
            row.status = "unresolved_pose_pointer"
    except Exception as exc:  # deterministic diagnostic row rather than aborting the full catalog
        row.status = "emulation_error"
        row.error = str(exc)
    return row, memory


def write_headers_csv(headers: list[Header], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ("raw_match", "opponent", "body_bank", "matchup", "graphics_root_ptr",
              "family0_table_ptr", "family1_table_ptr", "family2_table_ptr",
              "profile_60b_ptr", "initial_b0", "initial_b1")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for h in headers:
            writer.writerow({
                "raw_match": f"0x{h.raw_match:02X}", "opponent": h.opponent,
                "body_bank": f"0x{h.body_bank:02X}", "matchup": f"0x{h.matchup:02X}",
                "graphics_root_ptr": f"0x{h.root_ptr:04X}",
                "family0_table_ptr": f"0x{h.family0_ptr:04X}",
                "family1_table_ptr": f"0x{h.family1_ptr:04X}",
                "family2_table_ptr": f"0x{h.family2_ptr:04X}",
                "profile_60b_ptr": f"0x{h.profile_ptr:04X}",
                "initial_b0": f"0x{h.base_b0:02X}", "initial_b1": f"0x{h.base_b1:02X}",
            })


def write_states_csv(rows: list[StateRow], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ("opponent", "body_bank", "matchup", "frame_code", "stream_ptr", "binding_source",
              "status", "c550_instructions", "pc_93", "delay_92", "a0", "a1", "b0", "b1",
              "c890_family", "family_selector_byte_offset", "family_table_ptr", "pose_record_ptr",
              "record_dependency", "error")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            dependency = {
                "family0_full": "full position/attribute/tile expansion",
                "family1_relative": "relative transform; persistent OAM baseline required",
                "family2_relative": "relative transform/overlay; persistent OAM baseline required",
                "none": "no $C890 write on first dispatch",
            }.get(row.family, "unresolved")
            writer.writerow({
                "opponent": row.binding.opponent, "body_bank": f"0x{row.header.body_bank:02X}",
                "matchup": f"0x{row.header.matchup:02X}", "frame_code": f"0x{row.binding.frame_code:02X}",
                "stream_ptr": f"0x{row.binding.stream_ptr:04X}", "binding_source": row.binding.source,
                "status": row.status, "c550_instructions": row.instructions,
                "pc_93": f"0x{row.pc93:02X}", "delay_92": f"0x{row.delay92:02X}",
                "a0": f"0x{row.a0:02X}", "a1": f"0x{row.a1:02X}",
                "b0": f"0x{row.b0:02X}", "b1": f"0x{row.b1:02X}",
                "c890_family": row.family, "family_selector_byte_offset": f"0x{row.family_selector:02X}",
                "family_table_ptr": f"0x{row.family_table_ptr:04X}" if row.family_table_ptr else "",
                "pose_record_ptr": f"0x{row.pose_ptr:04X}" if row.pose_ptr else "",
                "record_dependency": dependency, "error": row.error,
            })


def sprite_colors(raw_palette: bytes, palette_id: int) -> tuple[tuple[int, int, int, int], ...]:
    # $3F10 mirrors $3F00; transparent sprite pixel 0 is not drawn.
    result = [(0, 0, 0, 0)]
    base = 0x10 + palette_id * 4
    for i in range(1, 4):
        result.append(NES_RGB[raw_palette[(base + i) & 0x1F] & 0x3F] + (255,))
    return tuple(result)


def render_oam(chr_rom: bytes, raw_palette: bytes, memory: bytearray, scale: int = 2) -> tuple[Image.Image, int, str]:
    canvas = Image.new("RGBA", (256, 240), (36, 36, 36, 255))
    bank = chr_rom[LIVE_CHR_HIGH_FE * CHR_BANK_SIZE:(LIVE_CHR_HIGH_FE + 1) * CHR_BANK_SIZE]
    visible = 0
    # High OAM index first; low OAM indices win normal NES sprite priority.
    for index in reversed(range(3, 64)):
        start = OAM_BASE + index * 4
        y_raw, tile, attr, x = memory[start:start + 4]
        y = (y_raw + 1) & 0xFF
        if y_raw >= 0xEF or y >= 240:
            continue
        visible += 1
        pixels = decode_tile(bank[tile * TILE_BYTES:(tile + 1) * TILE_BYTES])
        colors = sprite_colors(raw_palette, attr & 3)
        image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        image.putdata([colors[p] for p in pixels])
        if attr & 0x40:
            image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if attr & 0x80:
            image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        canvas.alpha_composite(image, (x, y))
    digest = hashlib.sha1(bytes(memory[OAM_BASE:OAM_BASE + OAM_SIZE])).hexdigest()[:12]
    if scale != 1:
        canvas = canvas.resize((256 * scale, 240 * scale), Image.Resampling.NEAREST)
    return canvas, visible, digest


def representative_rows(rows: list[StateRow], headers: list[Header]) -> list[StateRow]:
    by_name: dict[str, list[StateRow]] = {}
    for row in rows:
        if row.status in ("ok", "no_graphics_write_on_first_dispatch"):
            by_name.setdefault(row.binding.opponent, []).append(row)
    selected: list[StateRow] = []
    for header in headers:
        candidates = by_name.get(header.opponent, [])
        usable = [r for r in candidates if r.pose_ptr and r.a0]
        if not usable:
            continue
        # Prefer control/idle code $40, then common neutral/contact $02/$10/$01,
        # then a full-family record over relative records.
        rank_code = {0x40: 0, 0x02: 1, 0x10: 2, 0x01: 3, 0x41: 4}
        usable.sort(key=lambda r: (rank_code.get(r.binding.frame_code, 10), 0 if r.family == "family0_full" else 1, r.binding.frame_code))
        selected.append(usable[0])
    return selected


def write_snapshots(prg: bytes, chr_rom: bytes, fight_palette_map: dict[str, bytes], rows: list[StateRow], out_dir: Path, sprite_csv: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    sprite_csv.parent.mkdir(parents=True, exist_ok=True)
    fields = ("opponent", "frame_code", "stream_ptr", "a0", "a1", "b0", "b1", "pose_record_ptr",
              "oam_index", "x", "y", "y_raw", "tile", "attr", "palette", "hflip", "vflip",
              "behind_bg", "high_fe_chr_bank", "reset_baseline_warning")
    outputs: list[Path] = []
    panels: list[Image.Image] = []
    with sprite_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            _, memory = execute_binding(prg, row.header, row.binding)
            try:
                CPU(memory).call(C890_ENTRY, maxsteps=400000)
            except Exception as exc:
                row.status = "c890_emulation_error"
                row.error = str(exc)
                continue
            palette = fight_palette_map[row.binding.opponent]
            art, visible, digest = render_oam(chr_rom, palette, memory, scale=2)
            header_h = 44
            panel = Image.new("RGBA", (art.width, art.height + header_h), (24, 24, 24, 255))
            panel.alpha_composite(art, (0, header_h))
            draw = ImageDraw.Draw(panel)
            draw.text((5, 4), f"{row.binding.opponent}  frame ${row.binding.frame_code:02X}  A1=${row.a1:02X}  pose ${row.pose_ptr:04X}", fill="white", font=ImageFont.load_default())
            draw.text((5, 19), f"{row.family}; reset-baseline diagnostic; {visible} visible OAM; sha1 {digest}", fill=(205,205,205,255), font=ImageFont.load_default())
            path = out_dir / f"{row.header.raw_match:02X}_{row.binding.opponent.lower().replace(' ','_').replace('/','_')}_frame_{row.binding.frame_code:02X}.png"
            panel.save(path)
            outputs.append(path)
            panels.append(panel)
            for index in range(3, 64):
                start = OAM_BASE + index * 4
                y_raw, tile, attr, x = memory[start:start + 4]
                if y_raw >= 0xEF:
                    continue
                writer.writerow({
                    "opponent": row.binding.opponent, "frame_code": f"0x{row.binding.frame_code:02X}",
                    "stream_ptr": f"0x{row.binding.stream_ptr:04X}", "a0": f"0x{row.a0:02X}",
                    "a1": f"0x{row.a1:02X}", "b0": f"0x{row.b0:02X}", "b1": f"0x{row.b1:02X}",
                    "pose_record_ptr": f"0x{row.pose_ptr:04X}", "oam_index": f"0x{index:02X}",
                    "x": x, "y": (y_raw + 1) & 0xFF, "y_raw": f"0x{y_raw:02X}",
                    "tile": f"0x{tile:02X}", "attr": f"0x{attr:02X}", "palette": attr & 3,
                    "hflip": int(bool(attr & 0x40)), "vflip": int(bool(attr & 0x80)),
                    "behind_bg": int(bool(attr & 0x20)), "high_fe_chr_bank": "0x1D",
                    "reset_baseline_warning": "not a standalone metasprite; persistent/common OAM baseline may be required",
                })
    if panels:
        cell_w, cell_h = max(p.width for p in panels), max(p.height for p in panels)
        cols = 3
        rows_n = (len(panels) + cols - 1) // cols
        montage = Image.new("RGBA", (cell_w * cols, cell_h * rows_n), (48,48,48,255))
        for i, panel in enumerate(panels):
            montage.alpha_composite(panel, ((i % cols) * cell_w, (i // cols) * cell_h))
        montage_path = out_dir / "live_fight_reset_baseline_oam_montage.png"
        montage.save(montage_path)
        outputs.append(montage_path)
    return outputs


def write_summary(headers: list[Header], states: list[StateRow], reps: list[StateRow], path: Path) -> None:
    ok = [r for r in states if r.status == "ok"]
    no_write = [r for r in states if r.status == "no_graphics_write_on_first_dispatch"]
    errors = [r for r in states if r.status == "emulation_error"]
    unique_poses = sorted({(r.header.body_bank, r.pose_ptr) for r in ok if r.pose_ptr})
    families: dict[str, int] = {}
    for r in ok:
        families[r.family] = families.get(r.family, 0) + 1
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("Punch-Out!! Rev-A live-fight graphics state bridge\n")
        handle.write(f"fight profiles: {len(headers)}\n")
        handle.write(f"proven frame-code bindings examined: {len(states)}\n")
        handle.write(f"first-dispatch graphics states resolved: {len(ok)}\n")
        handle.write(f"first-dispatch no-write states: {len(no_write)}\n")
        handle.write(f"emulation errors: {len(errors)}\n")
        handle.write(f"unique bank-local pose record pointers: {len(unique_poses)}\n")
        handle.write(f"representative reset-baseline OAM snapshots: {len(reps)}\n\n")
        handle.write("Resolved $C890 families:\n")
        for family in sorted(families):
            handle.write(f"  {family}: {families[family]}\n")
        handle.write("\nExact bridge:\n")
        handle.write("  proven frame code -> opponent frame-command pointer -> original $C550\n")
        handle.write("  $C550 -> $A0/$A1/$B0/$B1 -> original $C890\n")
        handle.write("  $C890 -> profile root + family table + byte selector -> pose record\n\n")
        handle.write("Critical reconstruction note:\n")
        handle.write("  family0 records perform the full position/attribute/tile expansion path.\n")
        handle.write("  family1/family2 records are relative transformations/overlays and require persistent OAM.\n")
        handle.write("  Even family0 records can reference the common latch/base sprites installed by fight setup.\n")
        handle.write("  Therefore reset-baseline PNGs are diagnostic write footprints, not finished boxer metasprites.\n")
        handle.write("  A correct live composite must execute the common Mac/referee/OAM layers in original frame order.\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--headers-csv", type=Path, default=Path("live_fight_graphics_headers.csv"))
    parser.add_argument("--states-csv", type=Path, default=Path("live_fight_frame_graphics_states.csv"))
    parser.add_argument("--sprites-csv", type=Path, default=Path("live_fight_reset_baseline_oam_sprites.csv"))
    parser.add_argument("--summary", type=Path, default=Path("live_fight_graphics_states_summary.txt"))
    parser.add_argument("--preview-dir", type=Path)
    args = parser.parse_args()

    image = read_ines(args.rom)
    if image.mapper != 9:
        raise SystemExit(f"ERROR: expected mapper 9/MMC2, got mapper {image.mapper}")
    validate_rev_a_signatures(image.prg)
    headers = read_headers(image.prg)
    by_name = {header.opponent: header for header in headers}
    bindings = load_bindings(args.project_root)
    missing = sorted({b.opponent for b in bindings if b.opponent not in by_name})
    if missing:
        raise SystemExit("ERROR: bindings have no fight profile: " + ", ".join(missing))

    states: list[StateRow] = []
    for binding in bindings:
        row, _ = execute_binding(image.prg, by_name[binding.opponent], binding)
        states.append(row)
    reps = representative_rows(states, headers)

    write_headers_csv(headers, args.headers_csv)
    write_states_csv(states, args.states_csv)
    fight_profiles = read_fight_profiles(image.prg)
    palette_map = {profile.name: profile.raw for profile in fight_profiles}
    outputs: list[Path] = []
    if args.preview_dir:
        outputs = write_snapshots(image.prg, image.chr_rom, palette_map, reps, args.preview_dir, args.sprites_csv)
    else:
        args.sprites_csv.parent.mkdir(parents=True, exist_ok=True)
        args.sprites_csv.write_text("", encoding="utf-8")
    write_summary(headers, states, reps, args.summary)

    print(f"fight profiles: {len(headers)}")
    print(f"proven bindings: {len(states)}")
    print(f"resolved graphics states: {sum(r.status == 'ok' for r in states)}")
    print(f"no-write first dispatches: {sum(r.status == 'no_graphics_write_on_first_dispatch' for r in states)}")
    print(f"emulation errors: {sum(r.status == 'emulation_error' for r in states)}")
    print(f"unique pose records: {len({(r.header.body_bank, r.pose_ptr) for r in states if r.pose_ptr})}")
    print(f"representative snapshots: {len(reps)}")
    print(args.headers_csv)
    print(args.states_csv)
    print(args.sprites_csv)
    print(args.summary)
    if outputs:
        print(outputs[-1])

if __name__ == "__main__":
    main()
