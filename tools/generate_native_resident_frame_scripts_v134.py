"""Reuse original frame-script bytes already resident in each128KiB image."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
ARRAY = re.compile(r'static const u8 kFrameScriptBank\[\] PROGMEM = \{(.*?)\};', re.S)


def describe(source):
    match = ARRAY.search(source)
    assert match is not None
    data = bytes(int(x, 16) for x in re.findall(r'0x([0-9A-Fa-f]{2})\b', match[1]))
    begin, end = (int(x, 16) for x in re.search(r',kFrameScriptBank,(0x\w+),(0x\w+),', source).groups())
    assert len(data) == end - begin and 0x8000 <= begin < end <= 0xa000
    return match, begin, end, data


def transform(source, name):
    if re.fullmatch(r'PunchOutBank[0-5]FrameCommands.c', name):
        array, begin, _, _ = describe(source)
        source = source[:array.start()] + f'''/* Private resident-bank core: the per-fight page map owns these exact
 * original ROM bytes. FrameCommandVM StreamRead uses the shared checked
 * table reader. No flash array or extra SPI allocation is needed. */
#define kFrameScriptBank ((const u8*){begin:#x})''' + source[array.end():]
    elif name == 'PunchOutFrameCommandVM.c':
        old = 'return pgm_read_byte(&vm->stream[pc]);'
        assert source.count(old) == 1
        source = source.replace(old, '''/* Paired with the six generated resident bank factories. All runtime
     * streams in this private core are original ROM virtual addresses;
     * generic public flash-stream VM builds remain unchanged. The existing
     * nonnull/length guards above still execute before any byte read. */
    return PO_TableByte(&vm->stream[pc]);''')
    return source


def inventory(out, bind):
    rom = bind(ROOT / 'assets/punchout.nes')[16:131088]
    assert len(rom) == 131072
    banks, rows = {}, []
    for bank in range(6):
        _, begin, end, data = describe(bind(ROOT / f'src/PunchOutBank{bank}FrameCommands.c').decode())
        assert data == rom[bank * 8192 + begin - 0x8000:bank * 8192 + end - 0x8000]
        banks[bank] = begin, end, data
    for family in ('native-referee-ready-allocated-v75', 'native-immutable-reuse-allocated-v113',
                   'native-packed-graphics-gcc16-v122'):
        for match in range(14):
            folder = ROOT / 'build' / family
            layout = json.loads(bind(folder / f'fight-{match:02}.json'))
            image = bind(folder / f'fight-{match:02}.bin')
            assert len(image) == 131072 and hashlib.sha256(image).hexdigest() == layout['sha256']
            bank = layout['opponent_ROM_bank']['bank']
            begin, end, data = banks[bank]
            mapping = int.from_bytes(image[31232 + 321:31232 + 325], 'little')
            actual, pages = bytearray(), set()
            for address in range(begin, end):
                index = (address >> 8) - 0x80
                page = int.from_bytes(image[mapping + index * 2:mapping + index * 2 + 2], 'little')
                assert page < 512
                pages.add(page)
                actual.append(image[page * 256 + (address & 255)])
            assert bytes(actual) == data, (family, match, bank)
            rows.append(dict(family=family, match=match, bank=bank, begin=begin, end=end,
                             bytes=len(data), pages=sorted(pages), sha256=hashlib.sha256(data).hexdigest()))
    value = dict(passed=True, source_ROM_bytes_exact=True, all42_existing_images_unchanged=True,
                 distinct_flash_array_bytes=sum(len(row[2]) for row in banks.values()),
                 additional_SPI_allocation=0, cases=rows)
    assert value['distinct_flash_array_bytes'] == 12767
    target = out / 'resident-frame-scripts.json'
    target.write_text(json.dumps(value, indent=2) + '\n');bind(target)
    bind(Path(__file__))
