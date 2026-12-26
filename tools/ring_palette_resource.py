"""Extract the crowd renderer's static palette for each fight resource."""
import re


def extract_palette(header):
    arrays = []
    for name in ('first', 'second', 'third'):
        pattern = (r'const uint8_t po_ring_' + name
                   + r'\[\] PROGMEM __attribute__\(\(aligned\(1\)\)\)=\{([^}]+)\};')
        match = re.search(pattern, header)
        if not match:
            raise ValueError(f'Missing ring palette: {name}')
        values = [int(value) for value in match[1].split(',')]
        if len(values) != 108:
            raise ValueError(f'Unexpected ring palette length: {name}')
        arrays.append(values)
        header = header[:match.start()] + header[match.end():]
    # The bytes stay in their original three pages and are read directly
    # into the same SRAM destinations when the ring is initialized.
    return header, bytes(sum(arrays, []))
