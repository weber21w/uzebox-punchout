"""Test linked VM guards and all direct selector reads in the defensive build."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import ROOT,resource


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('build',type=Path);args=p.parse_args()
    program,symbols=load(args.build/'Playable.elf')
    image=(args.build/'PORASTER.UZE').read_bytes();flash=bytearray(image[512:61952])
    source=(args.build/'Playable.c').read_text()
    def define(name):return int(re.search(r'^#define '+name+r' (\d+)',source,re.M)[1])
    size,start,table,selector=(define(n) for n in ('PACKED_FIGHT_SIZE','PACKED_TABLE_START','PACKED_TABLE_ADDRESS','PACKED_SELECTOR_ADDRESS'))
    directory=source.split('packed_table_directory[][3] PROGMEM=')[1].split(';',1)[0]
    entries=re.findall(r'\{(\d+),(\d+),(\d+)\}',directory);assert entries
    table_at=symbols['packed_table_directory']
    def pattern(at,n):return bytes(((at+i)*29+((at+i)>>8)*17)&255 for i in range(n))
    cases=0
    for offset in (-32768,-16,0,16,256,496,512,start-16,start,start+16,size-32,size-16,size,size+16):
        aligned=offset&~15;valid=start<=aligned and aligned+16<=size
        for index in (0,1,7,15):
            patched=bytearray(flash)
            for n in range(len(entries)):
                struct.pack_into('<3H',patched,table_at+n*6,0x9000,0x9010,(32768+aligned)//8)
            ram=bytearray([165])*65536;error=symbols['po_error']&65535;ram[error]=0;calls=[]
            def read(regs,mem):
                at=sum(regs[22+i]<<(i*8) for i in range(4));to=regs[20]|regs[21]<<8;n=regs[18]|regs[19]<<8
                assert valid and at==table+aligned-start and n==16
                assert symbols['__bss_start']&65535<=to<=(symbols['__bss_end']&65535)-n
                calls.append((at,n));mem[to:to+n]=pattern(at,n)
            result,*_=run(program,symbols['PO_TableByte'],ram,0,0,0,0,
                registers={24:index,25:0x90},flash=patched,call_hooks={symbols['scene_read']:read})
            assert result==(pattern(table+aligned-start,16)[index] if valid else 0),(offset,index,result)
            assert ram[error]==(0 if valid else 30) and bool(calls)==valid,(offset,index)
            cases+=1
    spans=[tuple(map(int,pair)) for pair in re.findall(r'\{(\d+)UL,(\d+)\}',source.split('packed_spans[] PROGMEM=')[1].split(';',1)[0])]
    physical=selector+65536;offset=0
    for address,length in spans:
        if address<=physical<address+length:
            offset+=physical-address;break
        offset+=length
    else:raise AssertionError('Selector outside literal spans')
    native=resource((ROOT/'default/PUNCHOUT.UZE').read_bytes(),11)[64:320]
    data=image[61952+spans[0][0]+offset:61952+spans[0][0]+offset+256];assert data==native
    entry=symbols['compact_fight_selector'];assert program[entry+8][0]=='jmp'
    body=entry+12
    end=next(at for at in sorted(program) if entry<at<entry+100 and program[at][:2]==('adiw',['r28','0x01']))
    for value in range(256):
        ram=bytearray([165])*65536;before=ram[:];frame=0xc00;calls=[]
        def read_selector(regs,mem):
            at=regs[22]|regs[23]<<8;to=regs[20]|regs[21]<<8;n=regs[18]|regs[19]<<8
            assert (regs[24],at,to,n)==(1,selector+value,frame+1,1)
            calls.append(at);mem[to]=data[value]
        result,*_=run(program,body,ram,0,0,0,0,registers={24:value,28:frame&255,29:frame>>8},
                      stop_pc=end,call_hooks={symbols['CrowdRead']:read_selector})
        assert result==native[value] and calls==[selector+value]
        before[frame+1]=native[value];assert ram==before
    report=dict(passed=True,vm_guard_cases=cases,direct_selector_cases=256,invalid_vm_reads_zeroed=True,
                invalid_vm_reads_access_no_spi=True,selector_bytes_match_native=True,
                scope='Linked PO_TableByte and direct-selector bodies; VM directory data and SPI modeled, selector stack frame reserved.',
                linked_elf_sha256=hashlib.sha256((args.build/'Playable.elf').read_bytes()).hexdigest())
    (args.build/'vm-selector-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
