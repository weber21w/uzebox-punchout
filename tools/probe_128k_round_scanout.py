"""Link and test compact round scanout on two SPI banks in CUEX.

The diagnostic displays fixed frames from the round-buffer probe. It isolates
the raster and packaged load from the work needed to play patches in real time.
"""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import re
import socket
import struct
import subprocess
import sys
import time

from PIL import Image, ImageChops

from avr_tools import tool
from probe_128k_round_buffers import HEADER, PALETTE_BYTES, ROW, original_frames, resource

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / 'default/crowd-playable'
KERNEL = ROOT / 'kernel'
PALETTE_AT = 0x100
RAW_AT = 1024
CROPPED_AT = 32768

MAIN = r'''
volatile uint8_t crop_mode, crop_banks, crop_error, crop_ready;
int main(void){
    mark_stack();SetUserPostVsyncCallback(PO_AudioVsync);
    fs.bufp=sector;
    uint8_t error=FS_Init(&fs);
    if(error){crop_error=10+error;return 0;}
    crop_banks=SpiRamInitGetSize();
    if(crop_banks!=2){crop_error=2;return 0;}
    FS_Select_Root(&fs);
    uint32_t cluster=FS_Find(&fs,0x504f,0x5241,0x5354,0x4552,0x555a,0x4500);
    if(!cluster){crop_error=3;return 0;}
    FS_Select_Cluster(&fs,cluster);
    for(uint8_t i=0;i<121;i++)if(FS_Next_Sector(&fs)){crop_error=4;return 0;}
    if(FS_Read_Sector(&fs)){crop_error=5;return 0;}
    uint8_t left=sector[0];
    for(uint16_t offset=0;left;offset+=512){
        SpiRamWriteFrom(1,offset,sector,512);
        if(!--left)break;
        if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs)){crop_error=6;return 0;}
    }
    SpiRamReadInto(1,256,(uint8_t*)po_palette,768);
    po_scene_palette=1;
    po_scene_bank=1;
    po_scene_offset=1024;
    crop_ready=1;
    SetRenderingParameters(16,192);
    for(;;)WaitVsync(1);
}
'''


def raster_source():
    video = (RELEASE / 'PlayableMode/videoMode.s').read_text()
    start = video.index('.Lscene:')
    row_start = video.index('.Lscene_row:', start)
    scan_start = video[start:row_start].replace(
        ' lds r13,po_scene_offset+1',
        ' lds r13,po_scene_offset+1\n.global crop_raster_latch\ncrop_raster_latch:')
    raw = video[row_start:]
    native = (ROOT / 'src/native_intro_raster.inc').read_text()
    pixels = native[native.index(' tst r16'):native.index(' sbi _SFR_IO_ADDR(PORTA),4\n WAIT r19,62')]
    # Test the right margin before the last triplet's third pixel. This leaves
    # room to blank at +3 clocks, matching the shipping uncropped raster.
    old_end = ' nop\n out VIDEO_PORT,r20\n tst r21\n breq .Lnative_no_right\n WAIT r19,3'
    new_end = ' tst r21\n out VIDEO_PORT,r20\n breq .Lnative_no_right\n WAIT r19,4'
    old_blank = ' WAIT r19,3\n.Lnative_no_right:\n clr r20\n nop\n out VIDEO_PORT,r20\n'
    new_blank = ' WAIT r19,2\n.Lnative_no_right:\n out VIDEO_PORT,r3\n WAIT r19,3\n'
    assert old_end in pixels and old_blank in pixels
    pixels = pixels.replace(old_end, new_end).replace(old_blank, new_blank)
    tail = video[video.index('.Lend:'):
                 video.index(' #include "PlayableMode/mac_rows.inc"')]
    # Equal dispatch cost for each mode. Both start the same SPI transaction.
    dispatch = '''.global sub_video_realtime
.section .text
sub_video_realtime:
 lds r20,crop_ready
 tst r20
 brne .Lprobe_ready
 WAIT r19,1347
 ldi r16,232
.Lprobe_blank:
 call hsync_pulse
 WAIT r19,1000
 WAIT r19,620
 dec r16
 brne .Lprobe_blank
 jmp .Lend
.Lprobe_ready:
''' + scan_start.split('\n', 1)[1].replace('WAIT r19,1240', 'WAIT r19,1241') + '''
 lds r20,crop_mode
 tst r20
 breq .Lraw_path
 rjmp .Lcropped_row
.Lraw_path:
 nop
'''
    compact = '''.Lcropped_row:
 call hsync_pulse
 ldi r18,255
 in r16,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 in r17,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 WAIT r19,16
 mov ZH,r2
 in ZL,_SFR_IO_ADDR(SPDR)
 out _SFR_IO_ADDR(SPDR),r18
 ld r15,Z
 mov r20,r15
 clr r3
 ldi r21,80
 sub r21,r16
 sub r21,r17
 WAIT r19,30
'''
    return dispatch + raw + compact + pixels + ''' WAIT r19,90
 dec r14
 brne .Lcropped_next
 sbi _SFR_IO_ADDR(PORTA),4
 jmp .Lend_sync
.Lcropped_next:
 nop
 nop
 rjmp .Lcropped_row
''' + tail


def frames_to_test(cartridge, assets, matches):
    for match in matches:
        for round_number, number in ((2, 53 + match), (3, 67 + match)):
            bundle = resource(cartridge, number)
            coach = struct.unpack_from('<I', bundle, 4)[0]
            frames, _ = original_frames(bundle[coach:])
            blob = (assets / f'm{match:02}-r{round_number}.bin').read_bytes()
            _, count, *_ = HEADER.unpack_from(blob)
            rows = list(ROW.iter_unpack(blob[HEADER.size:HEADER.size + count * ROW.size]))
            for index in sorted({0, len(frames) // 2, len(frames) - 1}):
                due, pixels, palette = frames[index]
                cropped = bytearray()
                for y, (_, _, left, count, margin) in enumerate(rows):
                    cropped.extend((left, count, margin))
                    cropped += pixels[y * 80 + left:y * 80 + left + count]
                yield (match, round_number, due, pixels, palette, bytes(cropped))


def link_and_pack(out, main_source, payload, *, transform=lambda code: code, extra_flags=(), assembly=(),
                  c_units=(), scratch_bytes=448, payload_transform=None):
    mode = out / 'PlayableMode'
    mode.mkdir(parents=True, exist_ok=True)
    for name in ('videoMode.def.h', 'videoMode.h'):
        (mode / name).write_bytes((RELEASE / 'PlayableMode' / name).read_bytes())
    if scratch_bytes!=448:
        assert scratch_bytes==512
        header=mode/'videoMode.h'
        header.write_text(header.read_text().replace('po_lines[448]','po_lines[512]'))
    video = raster_source()
    if '-DPO_PROBE_FIGHT_RASTER=1' in extra_flags:
        shipping = (RELEASE / 'PlayableMode/videoMode.s').read_text()
        fight = shipping[shipping.index('.Lfight_active:'):shipping.index('.Lend:')]
        for bank, wait, address in ((1, 16, 'po_ring_base'), (3, 15, 'po_crowd_front')):
            old = f' ldi r20,{bank}\n out _SFR_IO_ADDR(SPDR),r20\n WAIT r19,{wait}\n lds r20,{address}+1'
            assert old in fight
            fight = fight.replace(old, old.replace(f'ldi r20,{bank}', 'ldi r20,0'))
        fight = fight.replace('.Lfight_active:', '.Lfight_active:\n.global handoff_fight_scan\nhandoff_fight_scan:')
        fight = fight.replace(' breq .Lend\n rjmp .Lbody',
                              ' breq handoff_fight_end\n rjmp .Lbody\n'
                              '.global handoff_fight_end\nhandoff_fight_end:')
        video = video.replace('.Lprobe_ready:\n', '.Lprobe_ready:\n'
                              ' lds r20,po_scene\n tst r20\n brne .Lprobe_scene\n'
                              ' rjmp .Lfight_active\n.Lprobe_scene:\n').replace(
                                  'WAIT r19,1241', 'WAIT r19,1236', 1)
        video = shipping[:shipping.index('/* Full NES')] + video.replace(
            '.Lend:\n', fight + '.Lend:\n', 1)
        (mode / 'packed_pixels.inc').write_bytes((RELEASE / 'PlayableMode/packed_pixels.inc').read_bytes())
    if '-DPO_PROBE_MAC_PUBLISH=1' in extra_flags:
        from mac_row_compiler import trim_delay_ladders
        lines,trimmed=trim_delay_ladders((RELEASE/'PlayableMode/mac_rows.inc').read_text().splitlines())
        (mode/'mac_rows.inc').write_text('\n'.join(lines)+'\n')
        (out/'mac-delay-trim.json').write_text(json.dumps(trimmed,indent=2)+'\n')
        video += '\n#include "PlayableMode/mac_rows.inc"\n'
    (mode / 'videoMode.s').write_text(video)
    source = out / 'Playable.c'
    source.write_text(transform((RELEASE / 'Playable.c').read_text().split('int main(void){', 1)[0])
                      + main_source)
    tree = ast.parse((ROOT / 'tools/build_playable.py').read_text())
    node = next(node for node in tree.body if isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == 'flags' for t in node.targets))
    flags = eval(compile(ast.Expression(node.value), 'avr flags', 'eval'),
                 dict(O=out, K=KERNEL, sys=sys))
    flags[-1] = str(RELEASE / 'PlayableStorage.h')
    flags.insert(-2, '-I' + str(RELEASE))
    flags[:0] = extra_flags

    def run(args):
        subprocess.run(args, cwd=out, check=True)

    gcc = tool('avr-gcc')
    run([gcc, *flags, '-c', str(source), '-o', 'Playable.o'])
    run([gcc, *flags[:-2], '-x', 'assembler-with-cpp', '-c',
         str(KERNEL / 'uzeboxVideoEngineCore.s'), '-o', 'uzeboxVideoEngineCore.o'])
    names = re.findall(r'^LOAD [^\n]*[/\\]([^/\\\n]+\.o)$',
                       (RELEASE / 'Playable.map').read_text(), re.M)
    names = [name for name in names if (RELEASE / name).is_file()]
    assert 'Playable.o' in names and 'uzeboxVideoEngineCore.o' in names
    objects = [name if name in ('Playable.o', 'uzeboxVideoEngineCore.o')
               else str(RELEASE / name) for name in names]
    for unit in c_units:
        obj = unit.with_suffix('.o').name
        local = out / unit.name
        local.write_bytes(unit.read_bytes())
        run([gcc, *flags, '-c', str(local), '-o', obj])
        objects = [item for item in objects if Path(item).name != obj]
        objects.append(obj)
    for unit in assembly:
        obj = unit.with_suffix('.o').name
        run([gcc, *flags[:-2], '-x', 'assembler-with-cpp', '-c', str(unit), '-o', obj])
        objects.append(obj)
    if '-DPO_PROBE_FIGHT_RASTER=1' in extra_flags:
        flags.append('-Wl,--defsym=po_crowd_front=po_storage+536')
    if '-DPO_COMPACT_CROWD_LOOKUP=1' in extra_flags:
        layout=out/'crowd-lookup.ld'
        layout.write_text('SECTIONS { po_crowd_lookup = ALIGN(po_lines, 256); } INSERT AFTER .bss;\n')
        flags.append('-Wl,-T,'+str(layout))
    run([gcc, *flags, '-Wl,--defsym=po_palette=0x800100,--defsym=po_commands=0x800200,'
         '--defsym=po_window=po_lines+265,-Tdata=0x800590,--gc-sections', *objects, '-o', 'Playable.elf'])
    sizes=subprocess.check_output([tool('avr-size'),'Playable.elf'],cwd=out,text=True).splitlines()[-1].split()
    assert int(sizes[0])+int(sizes[1])<=61440, 'Linked program exceeds the padded UZE program area'
    run([tool('avr-objcopy'), '-O', 'ihex', '-R', '.eeprom', 'Playable.elf', 'Playable.hex'])
    if payload_transform is not None:
        linked=subprocess.check_output([tool('avr-nm'),'-n','Playable.elf'],cwd=out,text=True)
        original_length=len(payload)
        payload=payload_transform(payload,linked)
        assert len(payload)==original_length,'Post-link relocation changed payload layout'
    (out / 'frames.dat').write_bytes(payload)
    (out / 'gameinfo.properties').write_text(
        'name=PunchOut raster diagnostic\nyear=2026\nspiram=2\ndependency=frames.dat\n')
    run([str(ROOT.parents[1] / 'bin/packrom'), 'Playable.hex', 'PORASTER.UZE', 'gameinfo.properties'])
    (out / 'frames.dat').unlink()
    symbols = subprocess.check_output([tool('avr-nm'), '-n', 'Playable.elf'], cwd=out, text=True)
    if '-DPO_PACKED_FIGHT_PALETTE=1' in extra_flags:
        book=next(int(line.split()[0],16) for line in symbols.splitlines() if line.endswith(' fight_color_values'))
        assert book%16==0,'Packed palette codebook must not cross a page'
    if '-DPO_COMPACT_CROWD_LOOKUP=1' in extra_flags:
        scratch=next(int(line.split()[0],16) for line in symbols.splitlines() if line.endswith(' po_lines'))
        assert scratch%256<=192 and ((scratch+255)&0xffff00)+256<=scratch+384
    if '-DPO_PREPARE_OPENING_UPDATE=1' in extra_flags:
        storage = next(int(line.split()[0], 16) for line in symbols.splitlines()
                       if line.endswith(' po_storage'))
        assert 32 <= storage % 256 <= 64, 'Fight palette would overlap live variables'
    (out / 'symbols.txt').write_text(symbols)


def build(out, first):
    _, _, _, pixels, palette, cropped = first
    assert len(palette) == PALETTE_BYTES
    payload = bytearray(CROPPED_AT + len(cropped))
    payload[256:RAW_AT] = palette
    payload[RAW_AT:RAW_AT + len(pixels)] = pixels
    payload[CROPPED_AT:] = cropped
    payload += bytes((-len(payload)) % 512)
    payload[0] = len(payload) // 512
    link_and_pack(out, MAIN, payload)


def exercise(out, frames, emulator, port):
    cartridge = out / 'PORASTER.UZE'
    args = [str(emulator), '--headless', '--paused', '--unthrottled', '--api-port', str(port),
            '--config', str(out / 'cuzebox.cfg'), str(cartridge)]
    with subprocess.Popen(args, cwd=out, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
        try:
            for _ in range(100):
                try:
                    with socket.create_connection(('127.0.0.1', port), timeout=.2):
                        break
                except OSError:
                    assert process.poll() is None, 'Emulator exited at startup'
                    time.sleep(.1)
            else:
                raise TimeoutError('CUEX did not open its debug API port')
            os.environ.update(PUNCHOUT_PROBE_DIR=str(out), PUNCHOUT_API_PORT=str(port))
            import playable_probe as p

            def write(region, address, data):
                for i in range(0, len(data), 128):
                    p.cmd(f'WRITE_MEM {region} {address + i} ' + ' '.join(map(str, data[i:i+128])))

            def put(name, data):
                write('SRAM', p.symbols[name] & 4095, data)

            def screenshot():
                path = out / 'preview.bmp'
                p.cmd(f'SCREENSHOT {path}')
                return Image.open(io.BytesIO(path.read_bytes())).convert('RGB')

            p.cmd('EMU_SET system_messages 0')
            p.cmd(f'LOAD_ROM WAIT {cartridge}')
            p.run(900)
            assert p.var('crop_ready') == 1 and p.var('crop_banks') == 2, (p.var('crop_ready'), p.var('crop_banks'), p.var('crop_error'), p.cmd('READ_REGS')['pc'])
            assert p.read_region('SPIRAM', 65536 + RAW_AT, len(frames[0][3])) == frames[0][3]
            assert p.read_region('SPIRAM', 65536 + CROPPED_AT, len(frames[0][5])) == frames[0][5]
            checks = []
            for i, (match, round_number, due, pixels, palette, cropped) in enumerate(frames):
                if i:
                    write('SRAM', PALETTE_AT, palette)
                    write('SPIRAM', 65536 + RAW_AT, pixels)
                    write('SPIRAM', 65536 + CROPPED_AT, cropped)
                put('po_scene_offset', struct.pack('<H', RAW_AT))
                put('crop_mode', b'\x00')
                p.run(3)
                expected = screenshot()
                put('po_scene_offset', struct.pack('<H', CROPPED_AT))
                put('crop_mode', b'\x01')
                p.cmd('SCANLINE_PROFILE ENABLE')
                p.run(4)
                rows = []
                for y in range(15, 207, 16):
                    rows.extend(p.cmd(f'SCANLINE_PROFILE ROWS {y} 16')['rows'])
                assert all(row['valid'] and row['line_cycles'] == 1820 and not row['overrun']
                           for row in rows), (match, round_number, due,
                                             [(row['row'],row['line_cycles']) for row in rows if row['line_cycles']!=1820][:18])
                actual = screenshot()
                difference = ImageChops.difference(expected, actual)
                if difference.getbbox():
                    expected.save(out / "raw.png")
                    actual.save(out / "cropped.png")
                assert difference.getbbox() is None, (match, round_number, due, difference.getbbox())
                checks.append(dict(match=match, round=round_number, field=due,
                                   raster_cycles=1820, cropped_bytes=len(cropped)))
                print(checks[-1], flush=True)
            report = dict(passed=True, spi_banks=2, samples=checks,
                          cartridge_sha256=hashlib.sha256(cartridge.read_bytes()).hexdigest())
            (out / 'raster-validation.json').write_text(json.dumps(report, indent=2) + '\n')
        finally:
            process.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--matches', type=int, nargs='+', choices=range(14), default=(0, 11, 13))
    parser.add_argument('--port', type=int, default=19019)
    parser.add_argument('--emulator', type=Path, default=ROOT.parents[1] / 'tools/CUzeboxEX/cuzebox')
    args = parser.parse_args()
    out = args.out.resolve()
    cartridge = (ROOT / 'default/PUNCHOUT.UZE').read_bytes()
    report = json.loads((args.assets / 'report.json').read_text())
    assert report['cartridge_sha256'] == hashlib.sha256(cartridge).hexdigest()
    frames = list(frames_to_test(cartridge, args.assets, args.matches))
    build(out, frames[0])
    exercise(out, frames, args.emulator.resolve(), args.port)


if __name__ == '__main__':
    main()
