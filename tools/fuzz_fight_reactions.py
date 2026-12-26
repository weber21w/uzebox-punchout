"""Repeatable attack streams against original NES NMI gameplay and host core.

Invincibility is injected only into the host test copy and reference runner.
Inputs advance once per logical update, never per SD-loading/video field.
Stops comparing a case at its first divergence; later cascades are not bugs.
"""
import argparse,hashlib,json,random,shutil,subprocess,time
import itertools
from collections import deque
from pathlib import Path
from avr_tools import host_compiler
from nes_fight_reference import NesFight,capture
from test_live_fight_graphics_bridge import write_stubs

R=Path(__file__).resolve().parents[1];O=R/'build/attack-fuzz'
FIELDS={'mac_script':(0x50,),'opponent_state':(0x90,),'opponent_pose':(0xa1,),
        'opponent_hp':(0x398,),'hearts':(0x321,0x322),'stars':(0x342,)}
DETAIL=tuple(dict.fromkeys(a for group in FIELDS.values() for a in group))+(0x320,0x323,0x324,0x51,0x58,0x61,0x74,0x75,0x90,0x91,0x97,0x98,0xb0,0xb1,0xb6,0xb7,0xb8,0xb9,0x4a,0x4b,0x18,0x19,0x42,0x43,0xd0)

def value(name,row,addresses):
    # The adapter retains the request bit while the original dispatcher
    # consumes it. Compare the selected state; pose/HP still catch timing.
    if name=='hearts' and not (row[0x321] or row[0x322] or row[0x320]&128):return [row[0x323],row[0x324]]
    return [row[a]&127 if name=='opponent_state' else row[a] for a in addresses]

def source_digest():return hashlib.sha256(b''.join(p.read_bytes() for p in sorted((R/'src').glob('PunchOut*')) if p.suffix in ('.c','.h','.inc'))).hexdigest()

def validate_reference():
    stamp=O/'nes-reference-validation.json'
    report=json.loads(stamp.read_text()) if stamp.exists() else {}
    runner=hashlib.sha256((R/'tools/nes_fight_reference.py').read_bytes()).hexdigest()
    rom=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest()
    if not report.get('passed') or report.get('runner_sha256')!=runner or report.get('rom_sha256')!=rom:
        import sys
        subprocess.run([sys.executable,'-B',str(R/'tools/test_nes_fight_reference.py')],check=True)

def build():
    O.mkdir(parents=True,exist_ok=True)
    if not (O/'avr').exists():write_stubs(O)
    core=(R/'src/PunchOutCore.c').read_text()
    needle='static void FightHitRules(PunchOutCore *po)\n{'
    assert needle in core
    core=core.replace(needle,needle+'''
    /* TEST ONLY: acknowledge incoming contact as a miss before damage/reaction. */
    if(PO_RamRead8(po,0x98)&128){
        PO_RamWrite8(po,0x98,2);PO_RamWrite8(po,0xBD,2);
        PO_RamWrite8(po,0xB4,0);PO_RamWrite8(po,0xB5,0);
    }
''',1)
    (O/'Core-invincible.c').write_text(core)
    (O/'replay.c').write_text(r'''
#include <stdio.h>
#include <stdlib.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include "Core-invincible.c"
static PunchOutCore c;static PunchOutRenderState f;
int main(int argc,char **argv){
 unsigned char entry[2048];FILE *in=fopen(argv[2],"rb");
 if(!in||fread(entry,1,2048,in)!=2048)return 2;fclose(in);
 PO_Init(&c);PO_StartMatch(&c,atoi(argv[1]));
 PO_GameplayRam_SetMacHearts(c.ram,PO_RAM_SIZE,entry[0x323]*10+entry[0x324]);SyncGameplayFieldsFromRam(&c);
 c.fight_frame=entry[0x1e];c.input_now=entry[0xd0];
 PO_RamWrite8(&c,0x19,entry[0x19]);PO_RamWrite8(&c,0x42,entry[0x42]);PO_RamWrite8(&c,0x43,entry[0x43]);
 unsigned seconds=180-(entry[0x302]*60+entry[0x304]*10+entry[0x305]);
 PO_RamWrite8(&c,0x302,seconds/60);PO_RamWrite8(&c,0x304,seconds%60/10);PO_RamWrite8(&c,0x305,seconds%10);
 PO_RamWrite8(&c,0x306,entry[0x306]);PO_RamWrite8(&c,0x307,entry[0x307]);
#ifdef _WIN32
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
 int b;while((b=getchar())!=EOF){PO_SetInput(&c,b);PO_Frame(&c,&f);fwrite(c.ram,1,2048,stdout);}return 0;
}
''')
    files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
    subprocess.run([host_compiler(),'-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'replay.c'),'-o',str(O/'replay.exe')],check=True)
    (O/'build-state.json').write_text(json.dumps(dict(source_sha256=source_digest(),harness_sha256=hashlib.sha256((O/'replay.c').read_bytes()).hexdigest()),indent=2)+'\n')

def stream(seed,frames):
    rng=random.Random(seed);result=bytearray()
    while len(result)<frames:
        hand=rng.choice((128,64,128|8,64|8,16))
        result.extend(bytes((hand,))*rng.choice((1,2,3,4,8,12,20,30)))
        result.extend(bytes(rng.choice((1,2,3,5,8,12,16,20,24,30,40))))
    return bytes(result[:frames])

def run_case(match,seed,frames,buttons=None):
    # Keep independent cases from replacing another replay's entry snapshot.
    entry=capture(match)['handoff_ram'];entry_file=O/f'entry-m{match:02}-s{seed:08x}.bin';entry_file.write_bytes(entry)
    buttons=buttons if buttons is not None else stream(seed,frames)
    actual=subprocess.check_output([str(O/'replay.exe'),str(match),str(entry_file)],input=buttons)
    assert len(actual)==len(buttons)*2048
    assert all(actual[i*2048+0x391]==96 for i in range(len(buttons))),('host invincibility failed',match,seed)
    nes=NesFight(match,entry,invincible=True);history=deque(maxlen=32);hits=0;last=96
    for tick,mask in enumerate(buttons,1):
        a=actual[(tick-1)*2048:tick*2048];n=nes.frame(mask)
        assert a[0x391]==96 and n[0x391]==96,('invincibility failed',match,tick,a[0x391],n[0x391])
        differences={name:{'nes':value(name,n,addresses),'port':value(name,a,addresses)} for name,addresses in FIELDS.items() if value(name,a,addresses)!=value(name,n,addresses)}
        if n[0x398]<last:hits+=1
        last=n[0x398]
        history.append(dict(tick=tick,input=mask,nes={f'{x:03x}':n[x] for x in DETAIL},port={f'{x:03x}':a[x] for x in DETAIL}))
        if differences:
            stem=f'm{match:02}-s{seed:08x}'
            (O/f'{stem}.inputs').write_bytes(buttons[:tick])
            result=dict(match=match,seed=seed,compared_updates=tick,first_difference=differences,
                recent_updates=list(history),input_replay=f'{stem}.inputs',incoming_hits_suppressed=nes.incoming_suppressed)
            (O/f'{stem}.json').write_text(json.dumps(result,indent=2)+'\n')
            return {k:v for k,v in result.items() if k!='recent_updates'}
        if n[5]:return dict(match=match,seed=seed,compared_updates=tick,stopped='opponent knockdown',hits=hits,incoming_hits_suppressed=nes.incoming_suppressed)
    return dict(match=match,seed=seed,compared_updates=len(buttons),hits=hits,incoming_hits_suppressed=nes.incoming_suppressed)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--seeds',type=int,default=4);p.add_argument('--forever',action='store_true');p.add_argument('--frames',type=int,default=512);p.add_argument('--seed',type=lambda x:int(x,0),default=0x504f0000);p.add_argument('--replay',type=Path);p.add_argument('--no-build',action='store_true');args=p.parse_args()
    if not args.no_build:build()
    else:assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest(),'Rebuild the fuzz harness after gameplay changes'
    validate_reference()
    results=deque(maxlen=1024);start=time.monotonic();case_count=updates=failures=0;interrupted=False;stop_reason=None;digest=source_digest()
    try:
        for i in itertools.count() if args.forever else range(args.seeds):
            for match in args.matches:
                if args.forever and shutil.disk_usage(O).free<16*1024*1024:
                    stop_reason='low disk space';break
                result=run_case(match,args.seed+i,args.frames,args.replay.read_bytes() if args.replay else None)
                results.append(result);case_count+=1;updates+=result['compared_updates'];failures+='first_difference' in result
                print(json.dumps(result),flush=True)
                # Flush every case; bounded in-memory history keeps an endless
                # campaign from growing the process for each tested seed.
                with (O/'progress.jsonl').open('a') as log:log.write(json.dumps(dict(source_sha256=digest,**result))+'\n')
            if stop_reason:break
    except KeyboardInterrupt:interrupted=True
    report=dict(passed=failures==0,cases=list(results),case_count=case_count,divergent_cases=failures,interrupted=interrupted,stop_reason=stop_reason,
        compared_updates=updates,seconds=round(time.monotonic()-start,2),
        test_only_invincibility=True,no_incoming_hit_reactions=True,
        entry_alignment='Frame/RNG accumulator, prior input, crowd timer/offset, clock and heart total seeded once at entry; no outcome-based resynchronization.',
        normalization='Compare the opponent state without its request bit, and queued heart target when present, otherwise current hearts. The native one-update HUD lag remains in diagnostic traces.',
        scope='Original ROM NMI/gameplay code versus host portable core; not cycle-exact AVR replay.',
        rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest(),
        source_sha256=digest)
    (O/'campaign.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'}),flush=True)

if __name__=='__main__':main()
