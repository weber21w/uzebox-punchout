"""Check linked opponent publication against independent row placement.

All resident poses, every height, signed clipping edges and X/bank packing.
--compare-c builds the preserved isolated C loop for sampled cycle checks.
"""
from pathlib import Path
import hashlib,json,random,struct,subprocess,sys,os
from avr_tools import tool
from pose_avr_test_cpu import load,run

R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/playable'))
program,symbols=load(O/'Playable.elf');commands=symbols['po_commands']&65535
baseline=None
if '--compare-c' in sys.argv:
    target=O/'publish-opponent-c-reference.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffreestanding','-fno-inline-small-functions','-fomit-frame-pointer','-nostartfiles','-Wl,--defsym=po_commands='+hex(symbols['po_commands'])+',-e,PO_PublishOpponentBaseline',str(R/'tools/publish_opponent_c_reference.c'),'-o',str(target)],check=True)
    baseline=load(target)

def unpack(stream,height):
    rows=bytearray([0xa5])*912;pos=0
    for channel in range(3):
        plane=[]
        while len(plane)<height:
            token=stream[pos];pos+=1
            if token&128:
                distance=stream[pos];pos+=1
                for _ in range((token&127)+3):plane.append(plane[-distance])
            else:plane.extend(stream[pos:pos+token]);pos+=token
        assert len(plane)==height
        prev=0
        for row,v in enumerate(plane):prev=(prev+v)&255;rows[row*6+channel]=prev
    assert pos==len(stream)
    return rows

def expected(raw,top,height,x,dummy):
    result=bytearray(raw)
    for row in range(152):
        source=(80 if row==151 else 81+row)-top;at=row*6
        if 0<=source<height:
            start=source*6;v=raw[start+2]
            result[at:at+3]=bytes((raw[start],raw[start+1],(((v&127)+x)&255)|(v&128)))
        else:result[at:at+3]=bytes((dummy&255,(dummy>>8)&255,64|(((dummy>>16)&1)<<7)))
    return result

def invoke(prog,sym,raw,top,height,x,dummy,name='PO_PublishOpponent',interrupt=None):
    mem=bytearray([0x97])*65536;mem[commands:commands+912]=raw
    registers={24:top&255,25:(top>>8)&255,22:height,20:x&255}
    registers.update({16+i:(dummy>>(i*8))&255 for i in range(4)})
    ret,cycles,steps,writes,reads=run(prog,sym[name],mem,0,0,sym.get('po_lines',0)&65535,sym.get('po_epoch',0)&65535,interrupt,registers)
    assert all(commands<=a<commands+912 and (a-commands)%6<3 for a in writes),('illegal write',top,height)
    assert all(commands<=a<commands+height*6 and (a-commands)%6<3 for a in reads),('illegal read',top,height)
    assert mem[:commands]==bytes([0x97])*commands and mem[commands+912:commands+916]==bytes([0x97])*4,('guard',top,height)
    return mem[commands:commands+912],cycles,steps

rng=random.Random(0x504f);cases=[];asset_poses=0
for match in range(14):
    b=(O/f'PF{match:02}.DAT').read_bytes();height=b[12];base=struct.unpack_from('<I',b,32)[0]-32768
    for pose in sorted(set(b[64:320])-{255}):
        offset,count=struct.unpack_from('<HH',b,320+pose*4);raw=unpack(b[base+offset:base+offset+count],height)
        # Distinct executable fields expose any accidental six-byte copies.
        for row in range(152):raw[row*6+3:row*6+6]=rng.randbytes(3)
        for top in (b[13]+b[14],80,233-height):cases.append((raw,top,height,struct.unpack_from('b',b,16)[0],0x12345))
        asset_poses+=1
for height in range(152):
    raw=rng.randbytes(912)
    for top in sorted(set((81-height,82-height,-182,0,80,81,82,232,233,32767,-32768))):
        cases.append((raw,top,height,rng.choice((-128,-28,0,28,127)),rng.getrandbits(32)))
for _ in range(256):cases.append((rng.randbytes(912),rng.randrange(-32768,32768),rng.randrange(152),rng.randrange(-128,128),rng.getrandbits(32)))

asm_total=c_total=bench_asm=0;bench_cases=0
for i,(raw,top,height,x,dummy) in enumerate(cases):
    wanted=expected(raw,top,height,x,dummy);actual=invoke(program,symbols,raw,top,height,x,dummy)
    assert actual[0]==wanted,('assembly',i,top,height,x)
    asm_total+=actual[1]
    if baseline and i%17==0:
        old=invoke(*baseline,raw,top,height,x,dummy,name='PO_PublishOpponentBaseline')
        assert old[0][:906]==wanted[:906],('C body rows',i,top,height,x)
        c_total+=old[1];bench_asm+=actual[1];bench_cases+=1

report=dict(passed=True,asset_poses=asset_poses,cases=len(cases),heights=152,signed_top_edges=True,all_mac_fields_preserved=True,bridge_row=80,asm_cycles=asm_total,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
if baseline:report.update(c_reference_sha256=hashlib.sha256((R/'tools/publish_opponent_c_reference.c').read_bytes()).hexdigest(),bench_cases=bench_cases,c_cycles=c_total,bench_asm_cycles=bench_asm,isolated_cycle_reduction_percent=round(100*(1-bench_asm/c_total),2),cycle_scope='Sampled isolated publication functions including entry/exit, excluding outer CALL; C reference uses -Os and direct register saves. Not a whole-frame speedup.')
(O/'publish-assembly-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
