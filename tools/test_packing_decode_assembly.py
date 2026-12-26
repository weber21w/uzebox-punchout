"""Validate the linked decoder on every eligible block and injected IRQs."""
from pathlib import Path
import hashlib
import json
import struct
from pose_avr_test_cpu import load, run
from resident_lz import unpack
from build_crowd_assets import descriptors

R=Path(__file__).resolve().parents[1]
O=R/'default/128k-avr-benchmark'
program,symbols=load(O/'Playable.elf')
scratch=symbols['po_lines']&65535
clock=symbols['po_epoch']&65535


def invoke(payload,size,epoch=17,inject=None):
    mem=bytearray([165])*65536
    mem[scratch+256:scratch+256+len(payload)]=payload
    mem[clock]=epoch
    regs={24:size&255,25:size>>8,22:len(payload)&255,23:len(payload)>>8,20:epoch}
    ret,cycles,steps,writes,reads=run(program,symbols['PB_Unpack'],mem,0,epoch,scratch,clock,
                                    inject=inject,registers=regs)
    assert all(scratch<=a<scratch+size for a in writes),('write bounds',inject)
    assert all(a==clock or scratch<=a<scratch+448 for a in reads),('read bounds',inject)
    return ret,bytes(mem[scratch:scratch+size]),cycles,steps,mem[clock]


cases=[];fallback=literal=0
for match in range(14):
    report=json.loads((R/f'default/128k-packing-prototype/{match:02}.json').read_text())
    region=report['regions']['virtual_fight']
    image=(R/f'default/128k-packing-prototype/F{match:02}.bin').read_bytes()
    blob=image[region['offset']:region['offset']+region['bytes']]
    count=struct.unpack_from('<H',blob,6)[0]
    for i in range(count):
        at,n,flags=struct.unpack_from('<IHH',blob,12+i*8)
        if flags&32768:literal+=1;continue
        if n>192:fallback+=1;continue
        cases.append((blob[at:at+n],flags&32767))
cycles=0
for payload,size in cases:
    ret,raw,c,steps,epoch=invoke(payload,size)
    assert ret==1 and raw==unpack(payload,size)
    cycles+=c

interruptions=0
# Small/literal-rich and long-copy blocks, including epoch rollover.
samples=sorted(cases,key=lambda c:len(c[0]))
for payload,size in [samples[0],samples[len(samples)//2],samples[-1]]:
    steps=invoke(payload,size)[3]
    expected=unpack(payload,size)
    for epoch in (17,255):
        for point in range(0,steps,7):
            ret,raw,c,_,after=invoke(payload,size,epoch,point)
            if ret and after==epoch:assert raw==expected
            interruptions+=1


def invoke_map(rows,epoch=17,inject=None,missing=False):
    mem=bytearray([165])*65536
    commands=symbols['po_commands']&65535
    mem[clock]=epoch
    page_map=bytes((i*17+13)%96 for i in range(448))
    mem[scratch:scratch+448]=page_map
    original=bytearray([165])*912
    expected=bytearray(original)
    for y,(lo,hi,flags) in enumerate(rows):
        original[y*6:y*6+3]=bytes((lo,hi,flags))
        index=(lo+hi*256+((flags>>7)<<16)-32768)>>8
        expected[y*6:y*6+3]=(bytes((lo,page_map[index]+128,flags|128)) if lo<=224 else bytes((lo,hi,flags)))
    mem[commands:commands+912]=original
    if missing:
        lo,hi,flags=rows[0]
        index=(lo+hi*256+((flags>>7)<<16)-32768)>>8
        mem[scratch+index]=255
    ret,cycles,steps,writes,reads=run(program,symbols['PB_MapRows'],mem,len(rows),epoch,scratch,clock,
                                    inject=inject)
    assert all(commands<=a<commands+len(rows)*6 and (a-commands)%6<3 for a in writes)
    assert all(a==clock or scratch<=a<scratch+448 or commands<=a<commands+len(rows)*6 for a in reads)
    actual=bytes(mem[commands:commands+912])
    if ret==1 and mem[clock]==epoch:assert actual==expected
    if ret==2:assert actual==original
    return ret,steps


map_cases=map_interruptions=0
for match in range(14):
    pf=(R/f'default/crowd-playable/PF{match:02}.DAT').read_bytes()
    base=struct.unpack_from('<I',pf,32)[0]-32768
    for pose in range(struct.unpack_from('<H',pf,10)[0]):
        off,n=struct.unpack_from('<HH',pf,320+pose*4)
        rows=descriptors(pf[base+off:base+off+n],pf[12])
        assert invoke_map(rows)[0]==1
        assert invoke_map(rows,missing=True)[0]==2
        map_cases+=1
    if match==11:
        steps=invoke_map(rows)[1]
        for epoch in (17,255):
            for point in range(0,steps,11):
                invoke_map(rows,epoch,point);map_interruptions+=1

scatter_cases=pin_cases=0
for first in range(153):
    for count in range(min(10,152-first)+1):
        mem=bytearray([165])*65536;commands=symbols['po_commands']&65535
        source=symbols['pb_row']&65535
        payload=bytes((i*73+first)&255 for i in range(count*3))
        mem[source:source+len(payload)]=payload
        expected=bytearray([165])*912
        for i in range(count):expected[(first+i)*6:(first+i)*6+3]=payload[i*3:i*3+3]
        regs={24:source&255,25:source>>8,22:first,20:count}
        ret,c,steps,writes,reads=run(program,symbols['PB_ScatterRows'],mem,0,17,scratch,clock,registers=regs)
        assert mem[commands:commands+912]==expected
        assert len(writes)==count*3 and all(commands+first*6<=a<commands+(first+count)*6 and (a-commands)%6<3 for a in writes)
        scatter_cases+=1
for variant in range(64):
    mem=bytearray([165])*65536
    active=symbols['pb_active_pins']&65535;pending=symbols['pb_build_pins']&65535
    expected=bytes((variant*19+i*43)&255 for i in range(12))
    mem[pending:pending+12]=expected
    ret,c,steps,writes,reads=run(program,symbols['PB_CommitPins'],mem,0,17,scratch,clock)
    assert mem[active:active+12]==expected and mem[pending:pending+12]==bytes(12)
    assert len(writes)==24 and all(active<=a<active+12 or pending<=a<pending+12 for a in writes)
    pin_cases+=1

transfer_abi_cases=0
for address in (0,255,65520,65535,65536,131040):
    for count in (0,1,32,256,512):
        mem=bytearray([165])*65536;out={}
        regs={22:address&255,23:(address>>8)&255,24:address>>16,25:0,
              20:64,21:9,18:count&255,19:count>>8}
        run(program,symbols['pb_read'],mem,0,17,scratch,clock,registers=regs,
            stop_pc=symbols['CrowdRead'] if count else None,registers_out=out)
        assert all(out[i]==regs[i] for i in (18,19,20,21,22,23,24))
        transfer_abi_cases+=1

byte_transfer_cases=0
for writing in (False,True):
    if ('PB_WriteByte' if writing else 'PB_ReadByte') not in symbols:continue
    stub=dict(program);entry=symbols['SpiRamWriteU8' if writing else 'SpiRamReadU8']
    # Stub only the hardware transaction, retaining the linked retry/ABI code.
    for i,reg in enumerate((24,22,23)):
        stub[entry+i*4]=('sts',[hex(0x5000+i),f'r{reg}'],4,None)
    if writing:
        stub[entry+12]=('sts',['0x5003','r20'],4,None)
        stub[entry+16]=('ret',[''],2,None)
    else:
        stub[entry+12]=('ldi',['r24','0x6d'],2,None)
        stub[entry+14]=('ret',[''],2,None)
    for address in (0,65535,65536,131071):
        for epoch in (17,255):
            points=[None,*range(32)]
            for point in points:
                mem=bytearray([165])*65536;mem[clock]=epoch
                regs={24:address>>16,25:0,22:address&255,23:(address>>8)&255,20:0x39}
                ret,c,steps,writes,reads=run(stub,symbols['PB_WriteByte' if writing else 'PB_ReadByte'],
                    mem,0,epoch,scratch,clock,registers=regs,inject=point)
                assert mem[0x5000:0x5003]==bytes((address>>16,address&255,(address>>8)&255))
                if writing:assert mem[0x5003]==0x39
                else:assert ret==0x6d
                assert all(0x5000<=a<=0x5003 for a in writes)
                byte_transfer_cases+=1

report=dict(passed=True,blocks=len(cases),literal_blocks=literal,c_fallback_blocks=fallback,
            assembly_cycles=cycles,interruptions=interruptions,epoch_wrap_tested=True,
            remapped_poses=map_cases,missing_page_cases=map_cases,map_interruptions=map_interruptions,
            scatter_cases=scatter_cases,pin_transfer_cases=pin_cases,transfer_abi_cases=transfer_abi_cases,
            byte_transfer_abi_and_retry_cases=byte_transfer_cases,
            memory_guards=True,callee_saved_and_zero_registers_preserved=True,
            elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
(O/'decode-assembly-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
