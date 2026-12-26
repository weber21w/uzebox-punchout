"""State-oriented NES/host combat fuzzing, with mortal and invulnerable builds.

Entry scenarios modify both starting states once. No mid-fight RAM transplant,
healing, or outcome-based resynchronization is used. Only the matching prefix
counts as verified; later states blocked by its first difference are reported.
"""
import argparse,hashlib,json,random,subprocess,sys,time
from collections import Counter,deque
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from avr_tools import host_compiler
from fuzz_fight_reactions import R,source_digest,validate_reference,value,FIELDS,DETAIL,stream
from nes_fight_reference import NesFight,capture
from test_live_fight_graphics_bridge import write_stubs

O=R/'build/state-fuzz'
PRIMARY={**FIELDS,'mac_hp':(0x391,),'round':(6,)}
WATCH=tuple(dict.fromkeys((*DETAIL,6,5,0x300,0x391,0x392,0x399,0x3d2,0xbc,0xbd,0x36,0x37,0x328,
    0x6a,0x6b,0x76,0x77,0x348,0x3cb,0xf0,0xd2,0xd3,0xd4,0xd5,0xd6,0xd7,0xd8,0xd9)))
PLAN=(('fresh','idle',False),('fresh','defense',False),('fresh','hold-guard',False),('fresh','mixed',False),
      ('fresh','counters',False),('stars','uppercuts',False),
      ('one-heart','pressure',False),('one-health','get-up',False),
      ('one-opponent-health','pressure',False),('near-bell','idle',False),
      ('fresh','mixed',True),('fresh','defense',True),('fresh','hold-guard',True),
      ('exhausted','defense',True),('exhausted','mixed',True))
TARGETS=('guard','blocked_contact','duck','dodge','uppercut','hit_reaction','mac_down','mac_getup',
         'opponent_down','opponent_getup','exhausted','round_transition')

def build(extra_cflags=()):
    O.mkdir(parents=True,exist_ok=True)
    if not (O/'avr').exists():write_stubs(O)
    core=(R/'src/PunchOutCore.c').read_text()
    needle='static void FightHitRules(PunchOutCore *po)\n{';assert needle in core
    (O/'Core.c').write_text(core.replace(needle,needle+r'''
#if STATE_FUZZ_INVINCIBLE
    if(PO_RamRead8(po,0x98)&128){
        PO_RamWrite8(po,0x98,2);PO_RamWrite8(po,0xBD,2);
        PO_RamWrite8(po,0xB4,0);PO_RamWrite8(po,0xB5,0);
    }
#endif
''',1))
    (O/'replay.c').write_text(r'''
#include <stdio.h>
#include <assert.h>
#include <stdlib.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include "Core.c"
static PunchOutCore c;static PunchOutRenderState f;
int main(int argc,char **argv){
 unsigned char e[2048];FILE *in=fopen(argv[2],"rb");
 if(!in||fread(e,1,2048,in)!=2048)return 2;fclose(in);
 PO_Init(&c);PO_StartMatch(&c,atoi(argv[1]));
 PO_GameplayRam_SetMacHearts(c.ram,PO_RAM_SIZE,e[0x323]*10+e[0x324]);
 PO_GameplayRam_SetMacEnergy(c.ram,PO_RAM_SIZE,e[0x391]);
 PO_GameplayRam_SetOpponentHealth(c.ram,PO_RAM_SIZE,e[0x398]);
 PO_GameplayRam_SetMacStars(c.ram,PO_RAM_SIZE,e[0x342]);
 assert(PO_RamRead8(&c,0x348)==e[0x5B2]); /* Verify the real bout initializer before any controlled setup. */
 if(e[0x342])PO_RamWrite8(&c,0x348,e[0x348]); /* Controlled-star scenarios only. */
 else assert(PO_RamRead8(&c,0x348)==e[0x348]);
 if(!e[0xbc]){PO_RamWrite8(&c,0x50,0x82);PO_RamWrite8(&c,0x328,32);PO_RamWrite8(&c,0x36,4);}
 SyncGameplayFieldsFromRam(&c);
 c.fight_frame=e[0x1e];c.input_now=e[0xd0];
 PO_RamWrite8(&c,0x19,e[0x19]);PO_RamWrite8(&c,0x42,e[0x42]);PO_RamWrite8(&c,0x43,e[0x43]);
 unsigned seconds=180-(e[0x302]*60+e[0x304]*10+e[0x305]);
 PO_GameplayRam_SetClock(c.ram,PO_RAM_SIZE,seconds/60,seconds%60,e[0x306]);
 PO_RamWrite8(&c,0x306,e[0x306]);PO_RamWrite8(&c,0x307,e[0x307]);
 PO_RamWrite8(&c,0x30A,e[0x30A]); /* Pending entrance clock PPU write, once at setup. */
#ifdef _WIN32
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
 int b;while((b=getchar())!=EOF){PO_SetInput(&c,b);PO_Frame(&c,&f);fwrite(c.ram,1,2048,stdout);}return 0;
}''')
    files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
    if '-DPO_ROM_MAC_MOTION=1' in extra_cflags:
        files.extend(R/'src'/('PunchOut'+name+'.c') for name in ('MacSequence','Input','NativeContact','NativeRewards','NativeFight','NativeOpponent','NativeCrowd'))
        contact=(R/'src/PunchOutMacContact.inc').read_text()
        marker='    u8 *r=po->ram;'
        assert contact.count(marker)==1
        contact=contact.replace(marker,marker+r'''
#if STATE_FUZZ_INVINCIBLE
    if(r[0x98]&128){r[0x98]=r[0xBD]=2;r[0xB4]=r[0xB5]=0;}
#endif
''',1)
        (O/'PunchOutMacContact.inc').write_text(contact)
        replay=O/'replay.c';code=replay.read_text()
        code=code.replace('#include "Core.c"','#include "Core.c"'+r'''
static unsigned char movement_prg[131072];
u8 PO_MacMotionRead(void *context,u8 bank,u16 address){
 (void)context;
 return movement_prg[address>=0xA000?13*8192+address-0xA000:(bank&15)*8192+address-0x8000];
}
''')
        code=code.replace(' unsigned char e[2048];',
            ' FILE *movement_rom=fopen('+json.dumps(str(R/'assets/punchout.nes'))+',"rb");if(!movement_rom)return 3;fseek(movement_rom,16,SEEK_SET);if(fread(movement_prg,1,131072,movement_rom)!=131072)return 4;fclose(movement_rom);\n unsigned char e[2048];')
        replay.write_text(code)
    for god in (False,True):
        subprocess.run([host_compiler(),'-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',*extra_cflags,
            f'-DSTATE_FUZZ_INVINCIBLE={int(god)}','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'replay.c'),'-o',str(O/('invincible.exe' if god else 'mortal.exe'))],check=True)
    (O/'runner-source.py').write_bytes(Path(__file__).read_bytes())
    state=dict(extra_cflags=list(extra_cflags),rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest(),source_sha256=source_digest(),tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        executables_sha256={n:hashlib.sha256((O/n).read_bytes()).hexdigest() for n in ('mortal.exe','invincible.exe')},
        harness_sha256=hashlib.sha256((O/'replay.c').read_bytes()+(O/'Core.c').read_bytes()).hexdigest())
    (O/'build-state.json').write_text(json.dumps(state,indent=2)+'\n')

def entry_for(match,scenario):
    e=bytearray(capture(match)['handoff_ram'])
    if scenario=='stars':e[0x341]=0;e[0x342]=3;e[0x348]=0x43
    elif scenario=='one-heart':e[0x321:0x325]=bytes((0,0,0,1))
    elif scenario=='one-health':e[0x390:0x394]=bytes((1,1,1,1))
    elif scenario=='one-opponent-health':e[0x398:0x39b]=bytes((1,1,1))
    elif scenario=='near-bell':e[0x302]=2;e[0x304]=5;e[0x305]=9;e[0x306]=e[0x307]=0;e[0x311]=13;e[0x30B:0x30F]=bytes((3,44,6,10))
    elif scenario=='exhausted':
        e[0x321:0x325]=bytes(4);e[0xbc]=0;e[0x50]=0x82;e[0x328]=32;e[0x36]=4
    elif scenario!='fresh':raise ValueError(scenario)
    return bytes(e)

def inputs(profile,seed,frames):
    rng=random.Random(seed);out=bytearray()
    def add(button,n):out.extend(bytes((button,))*n)
    if profile=='idle':return bytes(frames)
    if profile=='hold-guard':return bytes((4,))*frames
    if profile=='pressure':return stream(seed,frames)
    while len(out)<frames:
        if profile=='defense':
            # Sustained guards, double-Down ducks, one-poll taps, and direction
            # changes without release exercise different native input gates.
            pattern=rng.choice((((4,40),(0,3)),((4,3),(0,2),(4,3),(0,24)),
                ((1,14),(0,2)),((2,14),(0,2)),((1,1),(2,2),(0,1)),((4,1),(0,1),(4,2),(0,3))))
            for b,n in pattern:add(b,n)
        elif profile=='uppercuts':
            add(16,rng.choice((1,2,3,4,8)));add(0,rng.choice((1,2,8,40,85,100)))
        elif profile=='get-up':
            # Let an opponent connect before sustained alternating get-up taps.
            if not out:add(0,rng.choice((384,512,768,1024)))
            for _ in range(16):add(rng.choice((64,128)),2);add(0,2)
            add(0,80)
        elif profile=='counters':
            add(rng.choice((1,2,4)),rng.choice((2,3,7,13,14)))
            add(0,rng.choice((1,2,3,5)))
            add(rng.choice((64,128,72,136)),rng.choice((1,2,3,8,20)))
            add(0,rng.choice((0,1,2,8,20)))
        elif profile=='mixed':
            add(rng.choice((0,1,2,4,8,16,64,128,72,136,192,200)),rng.choice((1,2,3,4,8,12,14,20,30,60)))
            add(0,rng.choice((0,1,2,3,5,8,16,30)))
        else:raise ValueError(profile)
    return bytes(out[:frames])

def states(row,previous):
    code=row[0x50]&127;seen=set()
    if code in (7,8):seen.add('guard')
    if row[0x98]==1:seen.add('blocked_contact')
    if code==14:seen.add('duck')
    if code in (3,5):seen.add('dodge')
    if code==13:seen.add('uppercut')
    if code==16 or (previous and row[0x391]<previous[0x391]):seen.add('hit_reaction')
    if not row[0x391] or row[5]==2:seen.add('mac_down')
    if previous and not previous[0x391] and row[0x391]:seen.add('mac_getup')
    if row[5]==1 or not row[0x398]:seen.add('opponent_down')
    if previous and not previous[0x398] and row[0x398]:seen.add('opponent_getup')
    if not row[0xbc] and not row[0x323] and not row[0x324]:seen.add('exhausted')
    if previous and row[6]!=previous[6]:seen.add('round_transition')
    return seen

def run_case(match,scenario,profile,god,seed,frames,entry=None,buttons=None,prefix=''):
    built=json.loads((O/'build-state.json').read_text())
    assert built['source_sha256']==source_digest(),'Sources changed during campaign; rebuild before replaying'
    tag=f'{prefix}m{match:02}-{scenario}-{profile}-{"god" if god else "mortal"}-{seed:08x}'
    entry=entry if entry is not None else entry_for(match,scenario)
    buttons=buttons if buttons is not None else inputs(profile,seed,frames)
    path=O/f'{tag}.entry';path.write_bytes(entry)
    (O/f'{tag}.inputs').write_bytes(buttons)
    exe=O/('invincible.exe' if god else 'mortal.exe')
    actual=subprocess.check_output([str(exe),str(match),str(path)],input=buttons)
    assert len(actual)==len(buttons)*2048
    nes=NesFight(match,entry,invincible=god);history=deque(maxlen=32)
    seen_n=set();seen_p=set();verified=set();prev_n=entry;prev_p=None;first=None;events=Counter();completed=0;inconclusive=None
    handoff=None
    for tick,button in enumerate(buttons,1):
        if 'engine_state' in PRIMARY and prev_n[0] in (0x40,0xFD,0xFE):
            if prev_p is not None and prev_p[0]==prev_n[0]:
                handoff=dict(update=tick-1,engine_state=prev_n[0],verified=True)
            else:
                first=dict(update=tick-1,fields=dict(engine_state=dict(nes=[prev_n[0]],port=[prev_p[0] if prev_p else None])))
            break
        try:n=nes.frame(button)
        except RuntimeError as error:
            inconclusive=str(error)
            if 'No completed fight update' not in str(error):
                (O/f'{tag}.reference-error.ram').write_bytes(nes.m[:2048])
            break
        a=actual[(tick-1)*2048:tick*2048];completed=tick
        seen_n|=states(n,prev_n);seen_p|=states(a,prev_p)
        if n[0x398]<prev_n[0x398]:events['punch_hits']+=1
        if n[0x391]<prev_n[0x391]:events['mac_damage']+=1
        if n[0x342]>prev_n[0x342]:events['star_awards']+=1
        diff={name:{'nes':value(name,n,aa),'port':value(name,a,aa)} for name,aa in PRIMARY.items() if value(name,n,aa)!=value(name,a,aa)}
        history.append(dict(update=tick,input=button,nes={f'{x:03x}':n[x] for x in WATCH},port={f'{x:03x}':a[x] for x in WATCH}))
        if god:assert n[0x391]==a[0x391]==entry[0x391],('invincibility failed',tag,tick)
        if diff:first=dict(update=tick,fields=diff);break
        verified|=states(n,prev_n)&states(a,prev_p)
        prev_n=n;prev_p=a
    result=dict(case=tag,match=match,scenario=scenario,profile=profile,invincible=god,seed=seed,
        requested_updates=len(buttons),compared_updates=completed,matching_updates=completed-int(first is not None),
        first_difference=first,reference_unavailable=inconclusive,reference_handoff=handoff,
        nes_states=sorted(seen_n),port_states=sorted(seen_p),matching_prefix_states=sorted(verified),
        reference_events=dict(events),incoming_hits_suppressed=nes.incoming_suppressed,
        source_sha256=built['source_sha256'],entry_file=path.name,input_file=f'{tag}.inputs')
    # Keep every replay, including passes, so later fixes can be regression checked.
    (O/result['input_file']).write_bytes(buttons)
    result['input_sha256']=hashlib.sha256(buttons).hexdigest();result['entry_sha256']=hashlib.sha256(entry).hexdigest()
    (O/f'{tag}.json').write_text(json.dumps(dict(**result,recent_updates=list(history)),indent=2)+'\n')
    return result

def worker_output(path):
    global O
    O=Path(path)

def saved_case(task):
    match,scenario,profile,god,seed,frames=task
    tag=f'm{match:02}-{scenario}-{profile}-{"god" if god else "mortal"}-{seed:08x}'
    path=O/f'{tag}.json'
    if not path.exists():return None
    try:r=json.loads(path.read_text())
    except json.JSONDecodeError:return None
    if r.get('source_sha256')!=source_digest() or r.get('requested_updates')!=frames:return None
    e=entry_for(match,scenario);b=inputs(profile,seed,frames)
    if r.get('entry_sha256')!=hashlib.sha256(e).hexdigest() or r.get('input_sha256')!=hashlib.sha256(b).hexdigest():return None
    if (O/r['entry_file']).read_bytes()!=e or (O/r['input_file']).read_bytes()!=b:return None
    return {k:v for k,v in r.items() if k!='recent_updates'}

def main():
    global O
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--seeds',type=int,default=2)
    p.add_argument('--frames',type=int,default=768);p.add_argument('--seed',type=lambda s:int(s,0),default=0x53544100)
    p.add_argument('--no-build',action='store_true');p.add_argument('--replay',type=Path)
    p.add_argument('--profiles',nargs='+');p.add_argument('--scenarios',nargs='+')
    p.add_argument('--output',type=Path,help='Separate output directory for a preserved campaign')
    p.add_argument('--workers',type=int,default=1,help='Independent CPU replay processes')
    p.add_argument('--resume',action='store_true',help='Reuse matching saved inputs, entries, and source version')
    args=p.parse_args()
    if args.output:O=args.output.resolve()
    elif args.replay:O=args.replay.resolve().parent
    old_build=json.loads((O/'build-state.json').read_text()) if (O/'build-state.json').exists() else None
    if not args.no_build:build()
    else:
        state=json.loads((O/'build-state.json').read_text())
        assert state['source_sha256']==source_digest()
        assert state['tool_sha256']==hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'Rebuild changed harness'
    validate_reference()
    if args.resume and old_build:
        assert old_build['harness_sha256']==json.loads((O/'build-state.json').read_text())['harness_sha256'],'Cannot reuse cases from a changed replay driver'
    if args.replay:
        old=json.loads(args.replay.read_text());saved=args.replay.resolve().parent
        e=(saved/old['entry_file']).read_bytes();b=(saved/old['input_file']).read_bytes()
        assert hashlib.sha256(e).hexdigest()==old['entry_sha256'] and hashlib.sha256(b).hexdigest()==old['input_sha256']
        result=run_case(old['match'],old['scenario'],old['profile'],old['invincible'],old['seed'],len(b),e,b,'replay-')
        if old['source_sha256']==source_digest():assert result['first_difference']==old['first_difference'],'Nondeterministic replay'
        print(json.dumps(result,indent=2));return
    start=time.monotonic();tasks=[];completed={};resumed=0
    for i in range(args.seeds):
        for match in args.matches:
            for scenario,profile,god in PLAN:
                if args.profiles and profile not in args.profiles:continue
                if args.scenarios and scenario not in args.scenarios:continue
                tasks.append((match,scenario,profile,god,args.seed+i,args.frames))
    def record(index,result):
        completed[index]=result
        print(json.dumps({k:result[k] for k in ('case','compared_updates','first_difference','nes_states','port_states')}),flush=True)
        (O/'progress.json').write_text(json.dumps(dict(cases=[completed[i] for i in sorted(completed)],
            source_sha256=source_digest(),resumed_cases=resumed),indent=2)+'\n')
    pending=[]
    for index,task in enumerate(tasks):
        previous=saved_case(task) if args.resume else None
        if previous:completed[index]=previous;resumed+=1
        else:pending.append((index,task))
    print(json.dumps(dict(planned_cases=len(tasks),resumed_cases=resumed,workers=args.workers)),flush=True)
    if args.workers==1:
        for index,task in pending:record(index,run_case(*task))
    else:
        assert 1<args.workers<=8
        with ProcessPoolExecutor(max_workers=args.workers,initializer=worker_output,initargs=(str(O),)) as pool:
            futures={pool.submit(run_case,*task):index for index,task in pending}
            for future in as_completed(futures):record(futures[future],future.result())
    cases=[completed[i] for i in range(len(tasks))]
    assert json.loads((O/'build-state.json').read_text())['source_sha256']==source_digest(),'Sources changed during campaign'
    coverage={target:dict(nes_cases=sum(target in r['nes_states'] for r in cases),port_cases=sum(target in r['port_states'] for r in cases),
        matching_prefix_cases=sum(target in r['matching_prefix_states'] for r in cases)) for target in TARGETS}
    report=dict(passed=all(not r['first_difference'] and not r['reference_unavailable'] for r in cases),
        case_count=len(cases),divergent_cases=sum(bool(r['first_difference']) for r in cases),
        inconclusive_cases=sum(bool(r['reference_unavailable']) for r in cases),
        compared_updates=sum(r['compared_updates'] for r in cases),matching_updates=sum(r['matching_updates'] for r in cases),
        seconds=round(time.monotonic()-start,2),coverage=coverage,cases=cases,resumed_cases=resumed,workers=args.workers,
        source_sha256=source_digest(),rom_sha256=hashlib.sha256((R/'assets/punchout.nes').read_bytes()).hexdigest(),
        scope='Original-ROM gameplay versus host core; logical updates, not cycle-exact AVR or visual/audio comparison.',
        entry_alignment='Same controlled setup applied once to both starting states; no mid-fight state transplantation or resynchronization.',
        coverage_scope='States observed only through the first mismatch, including that diagnostic row. Later states are not claimed verified.')
    (O/'campaign.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))

if __name__=='__main__':main()
