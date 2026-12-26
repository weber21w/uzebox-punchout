"""Pair a private ASM frame reader with inactive capture storage and block IO."""
from pathlib import Path
from generate_native_resident_frame_scripts_v134 import inventory, transform as resident

ROOT = Path(__file__).resolve().parents[1]


def transform(source, name):
    source = resident(source, name)
    if name == 'PunchOutFrameCommandVM.c':
        start = source.index('static u8 StreamRead(')
        end = source.index('\n}', start) + 2
        source = source[:start] + '''#include "NativeFrameScriptCache.h"
static u8 StreamRead(PO_FrameCommandVM *vm,u8 pc){
    return PO_NativeFrameScript_Read(vm,pc);
}''' + source[end:]
    return source


def storage(source):
    return source + '''
/* Private immutable original-ROM block reader. Do not touch the shared
 * lo/hi/base or16-byte Mac/table cache. The VM owns its destination across
 * video IRQs, and TABLE_READ retries each completed transfer on epoch changes.
 */
__attribute__((noinline)) u8 PO_NativeFrameScript_ReadBlock(u16 at,u8 *to){
    if(at<0x8000 || at>=0xa000 || (at&15)){po_error=31;return 0;}
    u16 page;
    TABLE_READ(native_map+(u16)((at>>8)-0x80)*2,&page,2);
    if(page>=512){po_error=31;return 0;}
    TABLE_READ(((u32)page<<8)|(u8)at,to,16);
    return 1;
}
'''


def prepare(out, bind):
    inventory(out, bind)
    for path in (Path(__file__), ROOT / 'src/NativeFrameScriptCache.h', ROOT / 'src/NativeFrameScriptCache.s'):
        bind(path)


def add_storage(out, units, bind):
    old = ROOT / 'src/PlayableStorage.c'
    path = out / 'NativeFrameScriptStorage.c'
    path.write_text(storage(bind(old).decode()));bind(path)
    assert units.count(old) == 1
    return [path if unit == old else unit for unit in units] + [ROOT / 'src/NativeFrameScriptCache.s']
