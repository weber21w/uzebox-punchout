"""Bound the linked palette publication against its pre-render blank window."""
import argparse,hashlib,json,random,re
from pathlib import Path
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);args=p.parse_args();base=args.base.resolve()
    program,s=load(base/'Playable.elf');flash=(base/'Playable.bin').read_bytes();copies=[]
    destinations=[(s['po_ring_lookup']+64)&65535,(s['po_ring_lookup']-192)&65535,(s['po_palette']+64)&65535]
    shadow=(s['po_storage']+552)&65535
    expected={a+i for a in destinations for i in range(192)}|set(range(shadow,shadow+36))
    for profile in range(16):
        mem=bytearray(65536);mem[(s['po_storage']&65535)+544]=255;mem[s['po_triplet_mutable']&65535]=64
        mem[s['po_epoch']&65535]=17;mem[s['poses']&65535]=43
        _,cycles,_,writes,reads=run(program,s['crowd_publish_profile'],mem,0,17,0,0,registers={24:profile},flash=flash,
            max_steps=20000,io_read=lambda at,t:255 if at==0x4e else mem[at])
        assert reads.count(0x4e)==576 and {a for a in writes if a>=256}==expected
        assert all(mem[a]==255 for a in expected);copies.append(cycles)
    reti=min(pc for pc,v in program.items() if pc>=s['sync_end'] and v[0]=='reti');irqs=[];mixers=[]
    for seed in range(32):
        rng=random.Random(seed);mem=bytearray(rng.randrange(256) for _ in range(65536))
        mem[s['po_pcm_read']&65535]=seed%76;mem[s['po_pcm_div']&65535]=seed%8+1
        _,cycles,_,_,_=run(program,s['update_sound'],mem,0,0,0,0,registers={30:2},flash=flash,preserved_registers=())
        assert cycles==175;mixers.append(cycles)
    for timer in range(16,22):
        mem=bytearray(65536);mem[s['sync_phase']&65535]=1;mem[s['sync_pulse']&65535]=232
        mem[s['first_render_line']&65535]=31;mem[s['render_lines_count']&65535]=192;mem[0x5f]=128
        _,cycles,_,_,_=run(program,s['__vector_13'],mem,0,0,0,0,flash=flash,stop_pc=reti,
            call_hooks={s['update_sound']:lambda r,m:None},io_read=lambda at,t:timer if at==0x84 else mem[at])
        # The hook modeled RET's four clocks; replace that with the measured
        # mixer. Include hardware/vector entry and the final RETI explicitly.
        irqs.append(cycles-4+max(mixers)+6+4)
    source=ROOT/'src/TripletPrepare.inc';cutoff=int(re.search(r'#define PO_PROFILE_EARLY_PULSE (\d+)',source.read_text())[1])
    flags=json.loads((base/'budget.json').read_text())['additional_cflags']
    for flag in flags:
        if flag.startswith('-DPO_PROFILE_EARLY_PULSE='):cutoff=int(flag.split('=')[1])
    lines=cutoff-221-1;available=lines*1820
    # Covers the bounded eligible WaitVsync, guard, front-pointer commit,
    # metadata stores and function epilogue, well above their straight-line
    # instruction count. Include one additional IRQ for entry alignment.
    caller=1024;bound=max(copies)+caller+(lines+1)*max(irqs)
    assert bound<available,(bound,available)
    report=dict(passed=True,profiles=len(copies),palette_cycles=max(copies),palette_bytes=576,shadow_bytes=36,
        mixer_cases=len(mixers),mixer_cycles=max(mixers),normal_irq_cycles=max(irqs),early_pulse=cutoff,
        full_blank_lines=lines,available_cycles=available,caller_allowance=caller,publication_bound=bound,
        spare_cycles=available-bound,write_guards=True,
        elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest(),
        program_sha256=hashlib.sha256(flash).hexdigest(),source_sha256={str(v.relative_to(ROOT)):hashlib.sha256(v.read_bytes()).hexdigest() for v in (Path(__file__),source)})
    (base/'palette-window-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
