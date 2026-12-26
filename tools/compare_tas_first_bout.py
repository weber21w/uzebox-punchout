"""Diagnostic TAS replay: align first Fight, never stretch gameplay to match outcomes."""
from pathlib import Path
import json,hashlib,base64,subprocess,csv,sys
R=Path(__file__).resolve().parents[1]
from test_live_fight_graphics_bridge import write_stubs
from tas_movie import read_movie
movie=R/'assets/mchazardv2-miketysonspunchout.bk2';rom=R/'assets/punchout.nes';ref=R/'build/fidelity-reference/tas-bk2'
entry_ready='--entry-ready' in sys.argv
O=R/('build/tas-bk2-entry-comparison' if entry_ready else 'build/tas-bk2-comparison');O.mkdir(parents=True,exist_ok=True)
header,inputs=read_movie(movie)
manifest=json.loads((ref/'manifest.json').read_text())
assert manifest['movie_sha256']==hashlib.sha256(movie.read_bytes()).hexdigest()
assert manifest['rom_sha256']==hashlib.sha256(rom.read_bytes()).hexdigest()
b=(ref/'ram.bin').read_bytes();assert len(b)%2048==0
rows=[b[i:i+2048] for i in range(0,len(b),2048)]
frame_ids=[int(x) for x in (ref/'frames.txt').read_text().splitlines()]
assert len(frame_ids)==len(rows)
clock_start=next(i for i,r in enumerate(rows) if r[0x300]==1)
start=next(i for i in range(clock_start,len(rows)) if rows[i][0x50]==0x81 and rows[i][0x90]==0x81 and rows[i][0x51]==0x80 and rows[i][0x91]==0) if entry_ready else clock_start
# Samples occur at $A6D4 after completed game updates; verify movie input phase.
offsets={off:sum(rows[i][0xd0]==inputs[frame_ids[i]+off][1] for i in range(start+1,min(start+1000,len(rows)))) for off in range(-3,4)}
offset=max(offsets,key=offsets.get);assert offsets[offset]==min(999,len(rows)-start-1),offsets
limit=int(sys.argv[sys.argv.index('--ticks')+1]) if '--ticks' in sys.argv else 1800
count=min(limit,len(rows)-start-1)
segment=[inputs[frame_ids[i]+offset] for i in range(start+1,start+1+count)];assert all(command==0 for command,_ in segment)
(O/'inputs.bin').write_bytes(bytes(mask for _,mask in segment))
if not (O/'avr').exists():write_stubs(O)
from capture_bout_intros import capture
entry=capture(0)['handoff_ram'] if entry_ready else None
clock_seconds=180-(entry[0x302]*60+entry[0x304]*10+entry[0x305]) if entry else 180
(O/'replay.c').write_text(r'''
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <io.h>
#include "PunchOutCore.h"
static PunchOutCore c;static PunchOutRenderState f;
int main(int argc,char **argv){
 PO_Init(&c);PO_StartMatch(&c,0);
 if(argc>1){c.fight_frame=atoi(argv[1]);PO_RamWrite8(&c,0x19,atoi(argv[2]));c.input_now=atoi(argv[3]);PO_RamWrite8(&c,0x42,atoi(argv[4]));PO_RamWrite8(&c,0x43,atoi(argv[5]));}
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
 int b;while((b=getchar())!=EOF){PO_SetInput(&c,b);PO_Frame(&c,&f);fwrite(c.ram,1,2048,stdout);}return 0;
}
''')
if entry_ready:
 p=O/'replay.c';s=p.read_text().replace('PO_Init(&c);PO_StartMatch(&c,0);',f'PO_Init(&c);PO_StartMatch(&c,0);PO_RamWrite8(&c,0x302,{clock_seconds//60});PO_RamWrite8(&c,0x304,{clock_seconds%60//10});PO_RamWrite8(&c,0x305,{clock_seconds%10});PO_RamWrite8(&c,0x306,{entry[0x306]});PO_RamWrite8(&c,0x307,{entry[0x307]});');p.write_text(s)
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress'))]
subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'replay.c'),'-o',str(O/'replay.exe')],check=True)
fields={'mac_hp':(0x391,),'opponent_hp':(0x398,),'hearts':(0x323,0x324),'stars':(0x342,),'clock':(0x302,0x304,0x305),'mac_script':(0x50,),'opponent_state':(0x90,),'opponent_pose':(0xa1,),'rng':(0x18,),'rng_input_state':(0x19,)}
def values(name,row,addresses,side):
 if name=='clock':
  seconds=row[0x302]*60+row[0x304]*10+row[0x305]
  return [180-seconds if side=='port' else seconds]
 return [row[x] for x in addresses]
results={}
for mode,args in [('default',[]),('rng_aligned',[str(rows[start][0x1e]),str(rows[start][0x19]),str(rows[start][0xd0]),str(rows[start][0x42]),str(rows[start][0x43])])]:
 out=subprocess.check_output([str(O/'replay.exe'),*args],input=(O/'inputs.bin').read_bytes());assert len(out)==count*2048;(O/f'{mode}-ram.bin').write_bytes(out)
 actual=[out[i:i+2048] for i in range(0,len(out),2048)];diffs={};events=[]
 for name,addresses in fields.items():
  for i,(a,n) in enumerate(zip(actual,rows[start+1:start+1+count])):
   av=values(name,a,addresses,'port');nv=values(name,n,addresses,'nes')
   if av!=nv:
    diffs[name]=dict(fight_tick=i+1,nes_trace_frame=frame_ids[start+1+i],movie_frame=frame_ids[start+1+i]+offset,nes=nv,port=av);break
 for side,data in [('nes',rows[start:start+count+1]),('port',[bytes(2048)]+actual)]:
  for i in range(1,len(data)):
   for name,address in [('mac_hp',0x391),('opponent_hp',0x398)]:
    if data[i][address]<data[i-1][address]:events.append(dict(side=side,tick=i,event=name,before=data[i-1][address],after=data[i][address]))
 results[mode]=dict(first_differences=diffs,matched_fields=[name for name in fields if name not in diffs],ticks_compared=count,damage_events=events[:40])
 with (O/f'{mode}.csv').open('w',newline='') as f:
  writer=csv.writer(f);writer.writerow(['fight_tick','movie_frame','input']+[side+'_'+name for name in fields for side in ('nes','port')])
  for i,a in enumerate(actual):writer.writerow([i+1,frame_ids[start+1+i]+offset,segment[i][1]]+['/'.join(map(str,values(name,r,addresses,side))) for name,addresses in fields.items() for side,r in [('nes',rows[start+i+1]),('port',a)]])
report=dict(scope=f'First {count} fight ticks, host portable core with playable atlas flags; not yet cycle-exact AVR input replay.',reference_path=str(ref),movie_path=str(movie),reference_emulator=manifest.get('emulator'),reference_ram_sha256=hashlib.sha256(b).hexdigest(),movie_rom_checksum=header.get('romChecksum',header.get('SHA1')),local_rom_checksum=hashlib.sha1(rom.read_bytes()).hexdigest() if movie.suffix.lower()=='.bk2' else base64.b64encode(hashlib.md5(rom.read_bytes()[16:]).digest()).decode(),checksum_kind='whole-file SHA1' if movie.suffix.lower()=='.bk2' else 'headerless MD5 base64',compatible_full_game_reference=False,reference_scope='Native BK2 verified through Super Macho Man; Tyson deferred. RAM captured at original game-update completion ($A6D4).',alignment=dict(entry_ready=entry_ready,entry_tail_ticks=start-clock_start,nes_clock_start_trace_frame=frame_ids[clock_start],nes_first_fight_trace_row=start,nes_first_fight_trace_frame=frame_ids[start],movie_input_offset=offset,verified_input_samples=offsets[offset],loading_policy='Align at the chosen original entry boundary (clock start or both scripts finished) and advance one TAS input per logical PO_Frame; menu/intro/loading time is excluded, no later outcome-based realignment.',rng_aligned='Diagnostic only: seed frame counter, $19, and previous buttons and crowd timer/script offset once from the NES fight-entry snapshot; no per-frame state correction.'),comparisons=results,normalization='Hearts use current values $323/$324. Clock is elapsed seconds: NES counts upward; port stores time remaining. Script/pose comparisons are diagnostic raw states. $18 is mutable RNG output consumed by combat scripts; $19 is its persistent accumulator.',core_sources_sha256=hashlib.sha256(b''.join(p.read_bytes() for p in sorted((R/'src').glob('PunchOut*.[ch]')))).hexdigest(),movie_sha256=manifest['movie_sha256'],rom_sha256=manifest['rom_sha256'])
(O/'comparison.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
