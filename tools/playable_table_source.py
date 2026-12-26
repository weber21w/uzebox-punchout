"""Adapt gameplay source to the resident table map and packed fight RAM."""
import re


TABLE_ARRAY = re.compile(
    r'(?:static\s+)?const\s+(\w+)\s+(\w+)\s*((?:\[[^\]]*\])+)[ \t]+'
    r'PROGMEM\s*=\s*(?:\{.*?\}|"[^"]*");', re.S)


def relocate(source, symbols):
    def replace(match):
        address, size = symbols[source.stem + '_' + match[2]]
        shape = match[3] if match[3] != '[]' else f'[{size}/sizeof({match[1]})]'
        return f'#define {match[2]} (*(const {match[1]} (*){shape}){address:#x})'

    code = TABLE_ARRAY.sub(replace, source.read_text())
    code = code.replace('pgm_read_byte(', 'PO_TableByte(')
    code = code.replace('pgm_read_word(', 'PO_TableWord(').replace('memcpy_P(', 'PO_TableCopy(')
    code = re.sub(r'(po->ram|ram)\[([^\]]+)\]\s*=\s*([^;]+);', r'PO_PackedWrite(\1, \2, \3);', code)
    code = re.sub(r'(po->ram|ram)\[([^\]]+)\]', r'PO_PackedRead(\1, \2)', code)
    code = code.replace('memset(po->ram, 0, PO_RAM_SIZE)', 'memset(po->ram, 0, PO_PACKED_BYTES)')
    return '#include "PlayableStorage.h"\n' + code
