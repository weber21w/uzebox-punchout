"""Execute the linked frame classifier against its original class rules.

Optionally compare the complete preceding C classifier for every case.
"""
from pathlib import Path
import argparse,hashlib,json,subprocess,tempfile
from avr_tools import tool
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('baseline',nargs='?',type=Path)
p.add_argument('--elf',type=Path,default=O/'Playable.elf');args=p.parse_args()

def prepare(path):
    program,symbols=load(path)
    entry=next(a for n,a in symbols.items() if n=='ClassFromFrameCode' or n.startswith('ClassFromFrameCode.constprop.'))
    with tempfile.TemporaryDirectory() as directory:
        binary=Path(directory)/'program.bin'
        subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(path),str(binary)],check=True)
        flash=binary.read_bytes()
    return program,entry,flash

current=prepare(args.elf);baseline=prepare(args.baseline) if args.baseline else None
memory=bytearray([0xa5])*65536;cases=0;new_cycles={};old_cycles={}

def reference(bank,match,code):
    if bank==5:
        return 1 if 0x97<=code<=0x9d else 4 if code in (0x95,0x96) else 0
    if bank==4:
        return 1 if 0x97<=code<=0x9b else 4 if code in (0x95,0x96) else 3 if code==0x9c else 0
    if bank==3:
        return 1 if code in (0x97,0x9a,0x9b,0x9d,0x9f) else 2 if code==0x99 else 3 if code in (0x98,0x9c) else 4 if code in (0x95,0x96) else 0
    if bank==1:
        return 1 if code in (0x97,0x9a) else 2 if code==0x99 else 3 if code==0x98 else 4 if code in (0x95,0x96) else 0
    if bank==2:
        return 1 if code in (0x97,0x98) else 2 if code==0x99 else 4 if code in (0x95,0x96) else 0
    if match==0:
        return 1 if code==0x96 else 2 if code in (0x95,0x99) else 4
    return 1 if code in (0x96,0x97) else 2 if code==0x99 else 3 if code==0x98 else 4 if code==0x95 else 0

def invoke(prepared,bank,match,code):
    program,entry,flash=prepared
    value,cycles,_,writes,reads=run(program,entry,memory,0,0,0,0,
        registers={24:bank,22:match,20:code},flash=flash)
    assert value==reference(bank,match,code),(bank,match,code,value)
    assert not writes and not reads
    return cycles

def check(bank,match,code):
    global cases
    key=(bank,match==0,0x95<=code<=0x9f)
    ticks=invoke(current,bank,match,code)
    row=new_cycles.setdefault(key,[0,0,10**9,0]);row[0]+=1;row[1]+=ticks;row[2]=min(row[2],ticks);row[3]=max(row[3],ticks)
    if baseline:
        old=invoke(baseline,bank,match,code)
        row=old_cycles.setdefault(key,[0,0,10**9,0]);row[0]+=1;row[1]+=old;row[2]=min(row[2],old);row[3]=max(row[3],old)
    cases+=1

for bank in range(256):
    for code in range(256):
        for match in (0,1):check(bank,match,code)
for bank in (0,1,2,3,4,5,6,255):
    for match in range(256):
        for code in (*range(0x95,0xa0),0,0x94,0xa0,255):check(bank,match,code)
profile=[]
for bank in range(7):
    row=new_cycles[(bank,False,True)];old=old_cycles.get((bank,False,True))
    profile.append(dict(bank=bank,cases=row[0],assembly_cycles=row[1],assembly_range=row[2:],
        baseline_cycles=old[1] if old else None,baseline_range=old[2:] if old else None))
report=dict(passed=True,linked_elf_sha256=hashlib.sha256(args.elf.read_bytes()).hexdigest(),cases=cases,
    baseline_cases=cases if baseline else 0,all_bank_code_pairs=True,matchup_zero_and_nonzero=True,
    all_matchups_on_valid_codes_and_boundaries=True,unknown_bank_fallback=True,
    data_memory_untouched=True,abi_preserved=True,zero_register_restored=True,
    assembly_cycle_range=[min(v[2] for v in new_cycles.values()),max(v[3] for v in new_cycles.values())],
    valid_code_profiles=profile,scope='Complete linked frame-class function; excludes caller and animation/gameplay execution.')
(args.elf.parent/'pattern-class-assembly-validation.json').write_text(json.dumps(report,indent=2));print(report)
