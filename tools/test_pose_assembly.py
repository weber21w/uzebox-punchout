"""Validate linked pose assembly on every asset and instruction-level IRQs.

Use --compare-c to compile the preserved C implementation for an isolated
decoder cycle comparison, or pass an existing baseline ELF.
"""
from pathlib import Path
import struct,json,sys,hashlib,subprocess
from avr_tools import tool
from pose_codec import pack
from pose_avr_test_cpu import load,run

R=Path(__file__).resolve().parents[1];O=R/'default/playable'
program,symbols=load(O/'Playable.elf')
baseline_path=None
if '--compare-c' in sys.argv:
    baseline_path=O/'pose-decoder-c-reference.elf'
    definitions=','.join('--defsym='+name+'='+hex(symbols[name]) for name in ('po_lines','po_commands','po_epoch'))
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffreestanding','-fno-inline-small-functions','-fomit-frame-pointer','-nostartfiles','-Wl,'+definitions+',-e,PO_DecodePoseBaseline',str(R/'tools/pose_decoder_c_reference.c'),'-o',str(baseline_path)],check=True)
elif len(sys.argv)>1:baseline_path=Path(sys.argv[1])
baseline=load(baseline_path) if baseline_path else None

def reference(stream,height):
    result=bytearray([0xa5])*912;pos=0
    for channel in range(3):
        values=[]
        while len(values)<height:
            token=stream[pos];pos+=1
            if token&128:
                distance=stream[pos];pos+=1;assert distance and distance<=len(values)
                for _ in range((token&127)+3):values.append(values[-distance])
            else:
                assert token;values.extend(stream[pos:pos+token]);pos+=token
        assert len(values)==height
        previous=0
        for row,value in enumerate(values):
            previous=(previous+value)&255;result[row*6+channel]=previous
    assert pos==len(stream)
    return result

def invoke(prog,sym,stream,height,epoch=17,inject=None,name='PO_DecodePose'):
    mem=bytearray([0xa5])*65536
    source=sym['po_lines']&65535;commands=sym['po_commands']&65535;clock=sym['po_epoch']&65535
    mem[source:source+len(stream)]=stream;mem[clock]=epoch
    ret,cycles,steps,writes,reads=run(prog,sym[name],mem,height,epoch,source,clock,inject)
    assert all(commands<=at<commands+height*6 and (at-commands)%6<3 for at in writes),('write overrun',inject)
    assert all((source<=at<source+448) or (commands<=at<commands+height*6) or at==clock for at in reads),('read overrun',inject,source,commands,clock,[at for at in reads if not ((source<=at<source+448) or (commands<=at<commands+height*6) or at==clock)][:12])
    return ret,mem[commands:commands+912],cycles,steps

cases=[]
for match in range(14):
    b=(O/f'PF{match:02}.DAT').read_bytes();height=b[12];base=struct.unpack_from('<I',b,32)[0]-32768
    for pose in sorted(set(b[64:320])-{255}):
        offset,count=struct.unpack_from('<HH',b,320+pose*4)
        cases.append((f'{match}:{pose}',b[base+offset:base+offset+count],height))
# Literal lengths, overlapping distance-one copies, maximum token length,
# and modulo-256 delta arithmetic, at the smallest and largest pose sizes.
for height in (1,3,6,127,130,151):
    for variant in range(3):
        planes=[bytes(((j*73+channel*131)&255) if variant==0 else (255 if variant==1 else j%3) for j in range(height)) for channel in range(3)]
        if height>=127 and variant==0:planes[2]=bytes(height) # Keep the real 448-byte scratch bound.
        stream=b''.join(pack(p) for p in planes);assert len(stream)<=448
        cases.append((f'edge:{height}:{variant}',stream,height))

asm_cycles=c_cycles=0;comparisons=0;ratios=[]
for label,stream,height in cases:
    expected=reference(stream,height);actual=invoke(program,symbols,stream,height)
    assert actual[0]==1 and actual[1]==expected,(label,actual[0])
    asm_cycles+=actual[2];comparisons+=1
    if baseline:
        old=invoke(*baseline,stream,height,name='PO_DecodePoseBaseline')
        assert old[0]==1 and old[1]==expected,('C baseline',label)
        c_cycles+=old[2];ratios.append(actual[2]/old[2])

interruptions=0;successful_tail_interruptions=0
for label,stream,height in [cases[-13],cases[-1]]:
    expected=reference(stream,height);steps=invoke(program,symbols,stream,height)[3]
    points=range(steps) if height<=6 else range(0,steps,29)
    for epoch in (17,255):
        for point in points:
            actual=invoke(program,symbols,stream,height,epoch,point)
            if actual[0]:
                assert actual[1]==expected,('undetected corrupted output',label,point)
                successful_tail_interruptions+=1
            else:assert actual[0]==0
            interruptions+=1

report=dict(passed=True,poses=comparisons,asset_poses=len(cases)-18,synthetic_cases=18,interruptions=interruptions,epoch_wrap_tested=True,successful_tail_interruptions=successful_tail_interruptions,executable_fields_preserved=True,asm_cycles=asm_cycles,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
if baseline:
    report.update(c_reference_sha256=hashlib.sha256((R/'tools/pose_decoder_c_reference.c').read_bytes()).hexdigest(),c_cycles=c_cycles,isolated_decoder_cycle_reduction_percent=round(100*(1-asm_cycles/c_cycles),2),per_pose_ratio_range=[min(ratios),max(ratios)],cycle_scope='Isolated decoder function bodies including prologue/epilogue/RET; excludes caller CALL and SPI reads. C reference compiled -Os with direct register saves; not a whole-frame speedup.')
(O/'pose-assembly-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
