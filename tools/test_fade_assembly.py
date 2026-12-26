"""Execute linked palette fades for every RGB byte and threshold, plus spans."""
from pathlib import Path
import argparse,hashlib,json,random
from pose_avr_test_cpu import load,run
from fade_assets import fade_data
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('baseline',nargs='?',type=Path);parser.add_argument('--elf',type=Path,default=O/'Playable.elf');args=parser.parse_args()
program,symbols=load(args.elf);baseline=load(args.baseline) if args.baseline else None
rng=random.Random(0xfade);memory=bytearray([0xa5])*65536;ptr=0x100
core=lambda sym:next(a&65535 for n,a in sym.items() if n=='core' or n.startswith('core.lto_priv.'))
map_addresses={id(symbols):core(symbols)+496}
if baseline:map_addresses[id(baseline[1])]=core(baseline[1])+496
def invoke(prog,sym,data,limit,lut):
    # PunchOutCore.ram is the first member; the live fade map uses its last
    # 320 packed-RAM bytes, starting at offset 496.
    at=map_addresses[id(sym)];n=len(data);assert ptr+n<=at or ptr>=at+320
    expected=bytes(lut[256+(lut[v]-16 if lut[v]>=16 else 15)] if lut[v]>=limit else v for v in data)
    memory[at:at+320]=lut;memory[ptr:ptr+n]=data;memory[ptr-1]=0x93;memory[ptr+n]=0x7a
    regs={24:ptr&255,25:ptr>>8,22:n&255,23:n>>8,20:limit}
    _,cycles,_,writes,reads=run(prog,sym['fade_span'],memory,0,0,0,0,registers=regs)
    assert memory[ptr:ptr+n]==expected,('pixels',n,limit)
    assert memory[at:at+320]==lut and memory[ptr-1]==0x93 and memory[ptr+n]==0x7a
    assert all(ptr<=a<ptr+n for a in writes)
    assert all(ptr<=a<ptr+n or at<=a<at+320 for a in reads),('read guard',n,limit)
    if not n:assert not writes and not reads
    return cycles
native=fade_data();synthetic=bytes(i%64 for i in range(256))+rng.randbytes(64)
cases=0;byte_count=0;samples=[];bulk=[]
def check(data,limit,lut,compare=False):
    global cases,byte_count
    cycles=invoke(program,symbols,data,limit,lut)
    old=invoke(*baseline,data,limit,lut) if compare and baseline else None
    if old is not None:samples.append([len(data),cycles,old])
    cases+=1;byte_count+=len(data)
    return cycles,old
for lut in (native,synthetic):
    for limit in range(256):
        for value in range(256):check(bytes((value,)),limit,lut,cases%511==0)
for n in (0,1,4,108,127,255,256,257,768):
    for limit in (48,32,16,0):
        for kind in range(4):
            data=bytes(n) if kind==0 else bytes([255])*n if kind==1 else bytes(i&255 for i in range(n)) if kind==2 else rng.randbytes(n)
            ticks,old=check(data,limit,native,True)
            bulk.append(dict(bytes=n,limit=limit,kind=kind,assembly_cycles=ticks,baseline_cycles=old))
report=dict(passed=True,linked_elf_sha256=hashlib.sha256(args.elf.read_bytes()).hexdigest(),cases=cases,bytes_processed=byte_count,
    all_rgb_bytes=True,all_thresholds=True,lookup_variants=2,native_bulk_lengths=[0,1,4,108,127,255,256,257,768],
    zero_count_safe=True,lookup_unchanged=True,read_write_guards=True,abi_preserved=True,
    baseline_samples=len(samples),sampled_assembly_cycles=sum(a for n,a,b in samples),sampled_baseline_cycles=sum(b for n,a,b in samples),
    bulk=bulk,scope='Complete linked fade-span functions, including call-body setup/return; excludes scene waits and the surrounding transition.')
(args.elf.parent/'fade-assembly-validation.json').write_text(json.dumps(report,indent=2))
print({k:v for k,v in report.items() if k!='bulk'})
