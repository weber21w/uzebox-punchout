"""Capture native BK2 post-bout frames without overriding movie input."""
from pathlib import Path
import argparse,subprocess,json,hashlib
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--emulator',type=Path,required=True);args=p.parse_args()
out=R/'build/fidelity-reference/postbout';out.mkdir(parents=True,exist_ok=True)
movie=R/'assets/mchazardv2-miketysonspunchout.bk2';rom=R/'assets/punchout.nes'
lua='''local out="OUTPUT/"
assert(movie.isloaded() and movie.mode()=="PLAY" and emu.framecount()==0)
movie.setreadonly(true);client.speedmode(6399);client.unpause()
local f=assert(io.open(out.."ram.bin","wb"))
while emu.framecount()<4400 do
 emu.frameadvance();local n=emu.framecount()
 if n>=3940 then
  local b={};for a=0,2047 do b[a+1]=string.char(mainmemory.read_u8(a)) end;f:write(table.concat(b))
  if n%10==0 then client.screenshot(out.."frame-"..n..".png") end
 end
end
f:close();client.exit()
'''
(out/'capture.lua').write_text(lua.replace('OUTPUT',out.as_posix()))
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
subprocess.run([str(args.emulator.resolve()),str(rom),'--movie='+str(movie),'--lua='+str(out/'capture.lua')],cwd=args.emulator.resolve().parent,startupinfo=startup,check=True,timeout=300)
assert (out/'ram.bin').stat().st_size==461*2048
(out/'manifest.json').write_text(json.dumps(dict(first_frame=3940,last_frame=4400,sampling='after emu.frameadvance',read_only=True,movie_sha256=hashlib.sha256(movie.read_bytes()).hexdigest(),rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(),emulator='BizHawk 2.3.1 / NesHawk'),indent=2))
