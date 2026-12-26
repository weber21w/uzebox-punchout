"""Exercise the linked literal reader and its rejected graphics/cache reads."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from pose_avr_test_cpu import load,run


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('build',type=Path);args=p.parse_args()
    program,symbols=load(args.build/'Playable.elf')
    # Model GCC's shared zero-local-byte save/restore helpers with equivalent
    # pushes/pops, as the small interpreter has a logical stack, not an SP.
    # All validation, address mapping, SPI calls and zeroing stay linked code.
    program=dict(program);entry=symbols['PO_ReadPackedFight']
    assert program[entry][1]==['r27','0x00'] and program[entry+2][1]==['r26','0x00']
    jump=entry+8;assert program[jump][0]=='jmp'
    saves=[];pc=program[jump][3]
    while program[pc][0]=='push':saves.append(program[pc][1][0]);pc+=2
    assert saves and program[pc][1]==['r28','0x3d']
    wrapper=0x100000;restore=0x101000
    program[entry]=('jmp',[],4,wrapper)
    for i,r in enumerate(saves):program[wrapper+i*2]=('push',[r],2,None)
    program[wrapper+len(saves)*2]=('jmp',[],4,jump+4)
    end=min(at for at in symbols.values() if entry<at<65536)
    exits=[at for at in program if entry<at<end and program[at][0]=='jmp' and
           symbols['__epilogue_restores__']<=program[at][3]<symbols['__epilogue_restores__']+100]
    assert len(exits)==1
    program[exits[0]]=('jmp',[],4,restore)
    for i,r in enumerate(reversed(saves)):program[restore+i*2]=('pop',[r],2,None)
    program[restore+len(saves)*2]=('ret',[],2,None)
    image=(args.build/'PORASTER.UZE').read_bytes();flash=image[512:512+61440]
    source=(args.build/'Playable.c').read_text()
    def define(name):return int(re.search(r'^#define '+name+r' (\d+)',source,re.M)[1])
    size,header,start,table=(define(n) for n in ('PACKED_FIGHT_SIZE','PACKED_HEADER_OFFSET','PACKED_TABLE_START','PACKED_TABLE_ADDRESS'))
    spans=[tuple(map(int,pair)) for pair in re.findall(r'\{(\d+)UL,(\d+)\}',source.split('packed_spans[] PROGMEM=')[1].split(';',1)[0])]
    def header_address(offset):
        for at,length in spans:
            if offset<length:return at+offset
            offset-=length
        raise AssertionError(offset)
    def pattern(address,count):return bytes(((address+i)*29+((address+i)>>8)*17)&255 for i in range(count))
    cases=0
    for offset in (0,27,64,255,256,319,500,511,512,513,1024,start-1,start,start+1,size-16,size-1,size):
        for count in (1,2,16,64):
            address=32768+offset;destination=0xc00
            valid=(offset+count<=512 or start<=offset and offset+count<=size)
            mem=bytearray([165])*65536;error=symbols['po_error']&65535;mem[error]=0
            before=mem[:];calls=[]
            def read(regs,ram):
                at=sum(regs[22+i]<<(8*i) for i in range(4));to=regs[20]|regs[21]<<8;n=regs[18]|regs[19]<<8
                assert destination<=to and to+n<=destination+count
                calls.append((at,to,n));ram[to:to+n]=pattern(at,n)
            regs={22+i:(address>>(8*i))&255 for i in range(4)}
            regs.update({20:destination&255,21:destination>>8,18:count,19:0})
            run(program,symbols['PO_ReadPackedFight'],mem,0,0,0,0,registers=regs,flash=flash,
                call_hooks={symbols['scene_read']:read})
            expected=pattern(header_address(header+offset) if offset<512 else table+offset-start,count) if valid else bytes(count)
            assert mem[destination:destination+count]==expected,(offset,count,valid)
            assert mem[error]==(0 if valid else 30),(offset,count)
            assert bool(calls)==valid,(offset,count,calls)
            before[destination:destination+count]=expected;before[error]=0 if valid else 30
            assert mem==before,(offset,count,'Unexpected memory write')
            cases+=1
    assert not any(n.startswith('packed_cached_pages') or n=='packed_cache_next' for n in symbols)
    report=dict(passed=True,cases=cases,literal_header_bytes=512,invalid_reads_zeroed=True,
                invalid_reads_access_no_spi=True,no_page_cache_state=True,
                scope='Linked reader body; SPI and GCC shared zero-local-byte prologue/epilogue modeled.',
                linked_elf_sha256=hashlib.sha256((args.build/'Playable.elf').read_bytes()).hexdigest())
    (args.build/'literal-fight-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
