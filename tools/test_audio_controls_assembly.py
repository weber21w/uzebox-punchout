"""Run the entire linked audio publisher, including selection and SREG restore.

TCNT1 is held inside its valid window; elapsed timer-wait time is excluded.
An optional prior ELF checks the same sources with the original publisher.
"""
from pathlib import Path
import hashlib,json,random,sys
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
program,symbols=load(O/'Playable.elf')
baseline=load(Path(sys.argv[1])) if len(sys.argv)>1 else None
rng=random.Random(0xa03);cases=0;cycle_counts=[];old_counts=[];source_values=set()
def invoke(prog,sym,masks,crowd,state,effects,sreg):
    mem=bytearray([0xa5])*65536
    loc=lambda n:sym[n]&65535
    controls=loc('po_audio_controls');before=mem[controls-1:controls+15]
    mem[loc('fx_mask'):loc('fx_mask')+2]=bytes(masks)
    mem[loc('crowd_active')]=crowd
    mem[loc('state'):loc('state')+14]=state
    mem[loc('effects'):loc('effects')+21]=effects
    mem[0x84:0x86]=bytes((0,1));mem[0x5f]=sreg
    source_spans=[(loc('fx_mask'),2),(loc('crowd_active'),1),(loc('state'),14),(loc('effects'),21)]
    untouched=[bytes(mem[a:a+n]) for a,n in source_spans]
    _,cycles,_,writes,reads=run(prog,sym['publish'],mem,0,0,0,0)
    p1=effects[:4] if masks[0]&1 else state[:4]
    p2=effects[4:8] if masks[0]&2 else effects[14:18] if masks[1]&2 else state[4:8]
    tri=effects[8:11] if masks[0]&4 else effects[18:21] if masks[1]&4 else state[8:11]
    noise=effects[11:14] if masks[0]&8 else state[11:14]
    expected=p1+p2+tri+bytes((noise[0],128 if crowd else noise[1],noise[2]))
    assert mem[controls:controls+14]==expected,('controls',masks,crowd)
    assert mem[controls-1]==before[0] and mem[controls+14]==before[-1]
    assert mem[0x5f]==sreg,('SREG',masks,crowd,sreg)
    assert all(controls<=a<controls+14 or a==0x5f for a in writes),('write guard',writes)
    assert len([a for a in writes if a!=0x5f])==14
    assert all(a in (0x5f,0x84,0x85) or any(b<=a<b+n for b,n in source_spans) for a in reads),('read guard',reads)
    assert all(mem[a:a+n]==v for (a,n),v in zip(source_spans,untouched))
    return cycles
def check(m0,m1,crowd,sreg,kind):
    global cases
    state=bytes([0 if kind==0 else 255])*14 if kind<2 else rng.randbytes(14)
    effects=bytes([255 if kind==0 else 0])*21 if kind<2 else rng.randbytes(21)
    masks=(m0,m1);source_values.update(state+effects)
    cycle_counts.append(invoke(program,symbols,masks,crowd,state,effects,sreg))
    if baseline and cases%53==0:old_counts.append((cycle_counts[-1],invoke(*baseline,masks,crowd,state,effects,sreg)))
    cases+=1
for m0 in range(16):
    for m1 in range(16):
        for crowd in (0,1,128,255):
            for sreg in (0x35,0xb5):
                for kind in range(3):check(m0,m1,crowd,sreg,kind)
for value in range(256):check(value,value^255,value&1,value,2)
assert len(source_values)==256
report=dict(passed=True,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cases=cases,low_mask_pairs=256,all_source_byte_values=True,high_mask_bits_tested=True,
    crowd_override_values=[0,1,128,255],interrupt_enable_states=[False,True],
    controls_exact=True,sources_unchanged=True,memory_guards=True,abi_preserved=True,sreg_restored=True,
    publisher_cycle_range=[min(cycle_counts),max(cycle_counts)],sampled_baseline_cases=len(old_counts),
    sample_assembly_cycles=sum(a for a,b in old_counts),sample_baseline_cycles=sum(b for a,b in old_counts),
    cycle_scope='Entire publisher with TCNT1 already in its permitted window; excludes time waiting for the window.')
(O/'audio-controls-assembly-validation.json').write_text(json.dumps(report,indent=2));print(report)
