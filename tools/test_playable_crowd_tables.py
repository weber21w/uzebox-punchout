"""Every resident fighter must map the normal crowd RNG script and entry phase."""
from pathlib import Path
import json,struct
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
metadata=json.loads((O/'table_records.json').read_text());records=metadata['symbols'];tables=bytes(256)+(O/'tables.bin').read_bytes()
names=('PunchOutCore_crowd_pauses',)
rom=(R/'assets/punchout.nes').read_bytes()[16:];a,n=records[names[0]]
script=rom[7*8192+0xcd8:7*8192+0xd1a]
assert len(script)==66 and script[64:]==bytes((15,0))
assert all((script[i]<128)==(i%2==0) for i in range(64) if i%16 not in (14,15))
assert all(script[i]==136 for i in (14,30,46,62))
assert tables[a:a+n]==bytes(script[i] for i in (15,31,47,63))
from capture_bout_intros import capture
checks=0;match_rows=0;startup_prefixes=0;scheduler_rows=0;frame_bindings=0
schedulers=('GLASS','KAISER','HONDA1','DON1','HIPPO','TIGER','BULL1','HONDA2','SODA','BULL2','DON2','SANDMAN','MACHO','TYSON')
assert 'PO_MatchSelect_NextDebugMatch' not in (O/'symbols.txt').read_text()
for match in range(14):
 b=(O/f'PF{match:02}.DAT').read_bytes();assert b[21:23]==capture(match)['handoff_ram'][0x42:0x44];pos=struct.unpack_from('<I',b,28)[0]-32768;segments=[]
 while True:
  lo,hi,base=struct.unpack_from('<HHH',b,pos);pos+=6
  if not hi:break
  segments.append((lo,hi,base*8-32768))
 for name in names:
  a,n=records[name];found=[(lo,at) for lo,hi,at in segments if lo<=a and a+n<=hi]
  assert len(found)==1,(match,name,'missing or ambiguous SPI mapping')
  lo,at=found[0];assert b[at+a-lo:at+a-lo+n]==tables[a:a+n],(match,name,'stale table')
  checks+=1
 a,n=records['PunchOutMatchSelect_kMatchInfo']
 for row in sorted({0,match}):
  address=a+row*6
  found=[(lo,at) for lo,hi,at in segments if lo<=address and address+6<=hi]
  assert len(found)==1,(match,row,'missing match selection/fallback')
  lo,at=found[0]
  assert b[at+address-lo:at+address-lo+6]==tables[address:address+6]
  match_rows+=1
 ra,rn=records['PunchOutRomFacts_kRomOpponentHeaders']
 bank,part=tables[ra+match*12:ra+match*12+2]
 sa,sn=records[f'PunchOutBank{bank}Scheduler_k{schedulers[match]}SchedulerRows']
 found=[(lo,at) for lo,hi,at in segments if lo<=sa and sa+sn<=hi]
 assert len(found)==1 and sn==64,(match,'active scheduler missing')
 lo,at=found[0];assert b[at+sa-lo:at+sa-lo+sn]==tables[sa:sa+sn]
 scheduler_rows+=1
 required=[records[symbol] for file,name,symbol,typ in metadata['records']
     if file==f'PunchOutBank{bank}FrameCommands.c' and (name=='kFrameScriptBank' or name.startswith('k'+schedulers[match]))]
 assert len(required)>=3
 for address,size in required:
  found=[(lo,at) for lo,hi,at in segments if lo<=address and address+size<=hi]
  assert len(found)==1,(match,'active frame binding missing')
  lo,at=found[0];assert b[at+address-lo:at+address-lo+size]==tables[address:address+size]
  frame_bindings+=1
 pa,pn=records['PunchOutOpponentProfile_kOpponentProfiles']
 row=next(j for j in range(pn//8) if tables[pa+j*8+1:pa+j*8+3]==bytes((bank,part)))
 for address,size in ((ra,(match+1)*12),(pa,(row+1)*8)):
  found=[(lo,at) for lo,hi,at in segments if lo<=address and address+size<=hi]
  assert len(found)==1,(match,'startup scan prefix missing')
  lo,at=found[0]
  assert b[at+address-lo:at+address-lo+size]==tables[address:address+size]
  startup_prefixes+=1
report=dict(passed=True,matches=14,mapped_tables=checks,original_crowd_script=True,
            selected_and_fallback_match_rows=match_rows,unused_debug_selector_not_linked=True,
            complete_startup_scan_prefixes=startup_prefixes,complete_active_schedulers=scheduler_rows,
            active_frame_bindings_and_shared_streams=frame_bindings)
(O/'crowd-tables-validation.json').write_text(json.dumps(report,indent=2));print(report)
