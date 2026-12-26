"""Execute the linked palette decoder, checking pixels, bounds and AVR ABI."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import resource,ROOT
from avr_tools import tool


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    args=parser.parse_args()
    elf=args.build/'Playable.elf'
    program,symbols=load(elf)
    image=args.build/'palette-probe-flash.bin'
    subprocess.run([tool('avr-objcopy'),'-O','binary','-j','.text',str(elf),str(image)],check=True)
    flash=bytearray(image.read_bytes())
    flash.extend(bytes(65536-len(flash)))
    source=symbols[next(n for n in symbols if n.startswith('colors.'))]
    values=symbols['fight_color_values']
    assert values%16==0,'Palette nibble lookup requires a 16-byte-aligned codebook'
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    fight=resource(cartridge,11);crowd=resource(cartridge,107)
    profile=512+struct.unpack_from('<H',fight,10)[0]*32+3840
    palette=fight[48:64]+crowd[profile+320:profile+896]
    book=list(dict.fromkeys(palette))
    assert bytes(flash[values:values+len(book)])==bytes(book)
    cases=0
    elapsed_cycles=[]

    def check(at,data,dest):
        nonlocal cases
        mem=bytearray([165])*65536
        expected=bytearray(mem);expected[dest:dest+len(data)]=data
        _,elapsed,_,writes,reads=run(program,symbols['copy_fight_colors'],mem,dest&255,0,0,0,
            registers={25:dest>>8,22:at&255,23:at>>8,20:len(data)},flash=flash)
        assert mem==expected and all(dest<=p<dest+len(data) for p in writes)
        assert not reads
        elapsed_cycles.append(elapsed)
        cases+=1

    for offset,count in ((0,16),(16,192),(208,192),(400,192)):
        check(source+offset//2,palette[offset:offset+count],0x500+offset)
    for a in range(len(book)):
        for b in range(len(book)):
            flash[0xf0ff]=(a<<4)|b
            check(0xf0ff,bytes((book[a],book[b])),0x5ff)
    for count in (16,192):
        data=bytes((i*7)%len(book) for i in range(count))
        flash[0xf0ff:0xf0ff+count//2]=bytes((a<<4)|b for a,b in zip(data[::2],data[1::2]))
        check(0xf0ff,bytes(book[i] for i in data),0x5ff)
    check(0xf0ff,b'',0x5ff)
    report=dict(passed=True,cases=cases,all_codebook_pairs=True,source_and_output_page_crossings=True,
        palette_copy_cycles=elapsed_cycles[:4],
        output_guards=True,avr_abi_preserved=True,
        linked_elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (args.build/'palette-decode-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
