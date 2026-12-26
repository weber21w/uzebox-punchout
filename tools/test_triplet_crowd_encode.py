"""Execute the persistent-page crowd hash for all native nibble triplets."""
import hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-crowd-encode'


def main():
    OUT.mkdir(parents=True,exist_ok=True);elf=OUT/'encode.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler-with-cpp',
        '-Wl,--defsym=po_triplet_crowd_hash=0x800400,--defsym=po_triplet_dispatch=0x800540',
        str(ROOT/'src/TripletCrowdEncode.s'),'-o',str(elf)],check=True)
    program,symbols=load(elf);rng=random.Random(128);table=bytes(rng.randrange(192) for _ in range(256));disp=rng.randbytes(64)
    cases=0;timings={}
    def execute(values,parity):
        mem=bytearray([165])*4096;mem[0x400:0x500]=table;mem[0x540:0x580]=disp
        source=([14] if parity else [])+list(values)
        if len(source)&1:source.append(13)
        raw=bytes((source[i]<<4)|source[i+1] for i in range(0,len(source),2))
        mem[0xa00:0xa00+len(raw)]=raw;before=bytes(mem);count=len(values)//3
        expected=bytes(64+table[((a|(b<<4))+disp[(c<<2)|(a>>2)])&255] for a,b,c in zip(values[::3],values[1::3],values[2::3]))
        _,cycles,_,writes,reads=run(program,symbols['PO_TripletCrowdEncode'],mem,0,0,0,0,
            registers={24:0,25:9,22:0,23:10,20:count,18:parity})
        assert writes==list(range(0x900,0x900+count))
        assert mem[0x900:0x900+count]==expected
        assert mem[:0x900]==before[:0x900] and mem[0x900+count:]==before[0x900+count:]
        timings[count,parity]=cycles
    for key in range(4096):
        values=[key>>8,(key>>4)&15,key&15]
        for parity in (0,1):execute(values,parity);cases+=1
    for count in (0,2,3,22,23,80,255):
        for parity in (0,1):execute([rng.randrange(16) for _ in range(count*3)],parity);cases+=1
    report=dict(passed=True,cases=cases,native_triplets=4096,both_nibble_alignments=True,
        lookup_page=0x400,dispatch_address=0x540,code_bias=64,
        row_23_cycles={str(p):timings[23,p] for p in (0,1)},
        text_bytes=sum(row[2] for row in program.values()),
        exact_codes=True,write_guards=True,avr_abi_preserved=True,
        live_crowd_integrated=False,whole_bout_pacing_verified=False,
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in
            ('src/TripletCrowdEncode.s','src/CompactCrowdEncode.s')},
        elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
