"""Retain the complete contiguous frame-script region, including shared calls.
The first action-set table in each bank marks the end of frame-script storage.
Unlike the historical 96-byte windows, this does not truncate long branches.
"""
from pathlib import Path
import re
from extract_live_fight_graphics_states import read_headers,le16
R=Path(__file__).resolve().parents[1]
prg=(R/'assets/punchout.nes').read_bytes()[16:131088]
headers=read_headers(prg)
for bank,start in enumerate((0x8B5F,0x8755,0x8A3D,0x8DD2,0x8EE0,0x8D5D)):
 end=min(le16(prg,bank*8192+h.matchup+6) for h in headers if h.body_bank==bank)
 data=prg[bank*8192+start-0x8000:bank*8192+end-0x8000]
 p=R/f'src/PunchOutBank{bank}FrameCommands.c';s=p.read_text()
 block='static const u8 kFrameScriptBank[] PROGMEM = {\n'+''.join(' '+','.join(f'0x{x:02X}' for x in data[i:i+24])+',\n' for i in range(0,len(data),24))+'};'
 s=re.sub(r'static const u8 kFrameScriptBank\[\] PROGMEM\s*=\s*\{.*?\};',lambda _:block,s,flags=re.S)
 a=s.index('{',s.index('static u8 ResolveStream('));z=s.index('\n}',a)+2
 s=s[:a]+f"""{{
    if(addr < 0x{start:04X} || addr >= 0x{end:04X}) return 0;
    *data = kFrameScriptBank + (addr - 0x{start:04X});
    *len = addr <= 0x{end-255:04X} ? 255 : (u8)(0x{end:04X} - addr);
    return 1;
}}"""+s[z:]
 p.write_text(s)
 print(f'Bank {bank}: ${start:04X}-${end-1:04X}, {len(data)} script bytes')
