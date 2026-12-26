#!/usr/bin/env python3
"""Audit candidate MMC2 CHR-register writes in a local iNES ROM.

The report is metadata only: PRG bank/address, opcode, target register, and simple
immediate-value inference.  It does not dump ROM bytes or graphics.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from disasm_6502 import OPS

PRG_BANK_SIZE = 8192
REGISTERS = {
    0xB000: "ppu0000_latch_fd",
    0xC000: "ppu0000_latch_fe",
    0xD000: "ppu1000_latch_fd",
    0xE000: "ppu1000_latch_fe",
}
STORE_OPS = {
    0x8D: ("STA", "A"),
    0x8E: ("STX", "X"),
    0x8C: ("STY", "Y"),
}
LOAD_IMMEDIATE = {
    0xA9: ("A", 2),
    0xA2: ("X", 2),
    0xA0: ("Y", 2),
}
CONTROL_FLOW = {
    0x00, 0x10, 0x20, 0x30, 0x40, 0x4C, 0x50, 0x60, 0x6C, 0x70,
    0x90, 0xB0, 0xD0, 0xF0,
}


@dataclass(frozen=True)
class InesImage:
    header: bytes
    prg: bytes

    @property
    def mapper(self) -> int:
        return (self.header[6] >> 4) | (self.header[7] & 0xF0)


def read_ines(path: Path) -> InesImage:
    data = path.read_bytes()
    if len(data) < 16 or data[:4] != b"NES\x1a":
        raise SystemExit(f"ERROR: {path} is not an iNES ROM")
    trainer = 512 if (data[6] & 0x04) else 0
    prg_size = data[4] * 16 * 1024
    start = 16 + trainer
    end = start + prg_size
    if len(data) < end:
        raise SystemExit("ERROR: truncated PRG ROM")
    return InesImage(data[:16], data[start:end])


def bank_base(bank: int, total_banks: int) -> int:
    # MMC2 fixes the final three 8 KiB banks at $A000/$C000/$E000 and maps one
    # selectable bank at $8000.  Punch-Out has 16 total 8 KiB PRG banks.
    if bank == total_banks - 3:
        return 0xA000
    if bank == total_banks - 2:
        return 0xC000
    if bank == total_banks - 1:
        return 0xE000
    return 0x8000


def infer_immediate(bank: bytes, store_offset: int, register: str) -> str:
    # Immediate predecessor is unambiguous and covers the most useful mapper
    # setup writes without pretending to perform whole-program data flow.
    if store_offset >= 2:
        op = bank[store_offset - 2]
        value = bank[store_offset - 1]
        loaded = LOAD_IMMEDIATE.get(op)
        if loaded and loaded[0] == register:
            return f"0x{value:02X}"
    return ""


def decode_window_to(bank: bytes, end: int, max_back: int = 16) -> list[tuple[int, int, int]]:
    """Return the longest plausible instruction sequence ending exactly at end."""
    best: list[tuple[int, int, int]] = []
    for start in range(max(0, end - max_back), end):
        pc = start
        seq: list[tuple[int, int, int]] = []
        valid = True
        while pc < end:
            op = bank[pc]
            size = OPS.get(op, ("", "", 1))[2]
            if pc + size > end:
                valid = False
                break
            seq.append((pc, op, size))
            pc += size
        if valid and pc == end and len(seq) > len(best):
            best = seq
    return best


def infer_bf55_args(bank: bytes, call_offset: int) -> tuple[str, str]:
    values: dict[str, int] = {}
    for offset, op, size in decode_window_to(bank, call_offset):
        if op in CONTROL_FLOW:
            values.clear()
            continue
        loaded = LOAD_IMMEDIATE.get(op)
        if loaded and size == 2:
            values[loaded[0]] = bank[offset + 1]
        # Conservative invalidation for common register-changing operations.
        if op in (0x68, 0x8A):  # PLA / TXA
            values.pop("A", None)
        elif op in (0xAA, 0xE8, 0xCA):  # TAX / INX / DEX
            values.pop("X", None)
    a = f"0x{values['A']:02X}" if "A" in values else ""
    x = f"0x{values['X']:02X}" if "X" in values else ""
    return a, x


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rom", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()

    image = read_ines(args.rom)
    total_banks = len(image.prg) // PRG_BANK_SIZE
    rows: list[dict[str, str]] = []

    for bank_id in range(total_banks):
        bank = image.prg[bank_id * PRG_BANK_SIZE:(bank_id + 1) * PRG_BANK_SIZE]
        base = bank_base(bank_id, total_banks)
        for offset in range(len(bank) - 2):
            op_info = STORE_OPS.get(bank[offset])
            if not op_info:
                continue
            target = bank[offset + 1] | (bank[offset + 2] << 8)
            if target not in REGISTERS:
                continue
            mnemonic, register = op_info
            rows.append(
                {
                    "kind": "direct_store_candidate",
                    "prg_8k_bank": str(bank_id),
                    "cpu_address": f"0x{base + offset:04X}",
                    "instruction": f"{mnemonic} ${target:04X}",
                    "mapper_register": f"0x{target:04X}",
                    "register_role": REGISTERS[target],
                    "value_a": infer_immediate(bank, offset, register) if register == "A" else "",
                    "value_x": infer_immediate(bank, offset, register) if register == "X" else "",
                    "notes": "Static candidate; confirm code reachability before binding assets.",
                }
            )

        # $BF55 is the confirmed fixed-bank helper in this ROM.  It writes
        # A->$E000, 0->$D000, and X->$B000/$C000.
        for offset in range(len(bank) - 2):
            if bank[offset:offset + 3] != bytes((0x20, 0x55, 0xBF)):
                continue
            a_value, x_value = infer_bf55_args(bank, offset)
            rows.append(
                {
                    "kind": "call_bf55_chr_setup",
                    "prg_8k_bank": str(bank_id),
                    "cpu_address": f"0x{base + offset:04X}",
                    "instruction": "JSR $BF55",
                    "mapper_register": "0xB000/0xC000/0xD000/0xE000",
                    "register_role": "A->E000, 0->D000, X->B000/C000",
                    "value_a": a_value,
                    "value_x": x_value,
                    "notes": "Confirmed helper semantics from fixed bank 13.",
                }
            )

    fieldnames = (
        "kind", "prg_8k_bank", "cpu_address", "instruction",
        "mapper_register", "register_role", "value_a", "value_x", "notes",
    )
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print(f"mapper: {image.mapper}")
    print(f"PRG 8 KiB banks: {total_banks}")
    print(f"candidate/report rows: {len(rows)}")
    for row in rows:
        print(
            f"{row['kind']:24s} bank={int(row['prg_8k_bank']):02d} "
            f"cpu={row['cpu_address']} {row['instruction']:<15s} "
            f"A={row['value_a'] or '--'} X={row['value_x'] or '--'}"
        )


if __name__ == "__main__":
    main()
