"""Read-only native BizHawk 2.3.1 / NesHawk reference at completed game updates."""
from pathlib import Path
import argparse,subprocess,json,hashlib
R=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--emulator',type=Path,required=True,help='Path to BizHawk 2.3.1 EmuHawk.exe');args=p.parse_args()
out=R/'build/fidelity-reference/tas-bk2';out.mkdir(parents=True,exist_ok=True)
movie=R/'assets/mchazardv2-miketysonspunchout.bk2';rom=R/'assets/punchout.nes'
lua='local out="OUTPUT/"\nlocal f=assert(io.open(out.."ram.bin","wb"));local ids=assert(io.open(out.."frames.txt","w"));local count=0\nassert(movie.isloaded() and movie.mode()=="PLAY" and emu.framecount()==0)\nmovie.setreadonly(true);client.speedmode(6399);client.unpause()\nevent.onmemoryexecute(function()\n local bytes={};for a=0,2047 do bytes[a+1]=string.char(mainmemory.read_u8(a)) end\n f:write(table.concat(bytes));ids:write(emu.framecount(),"\\n");count=count+1\nend,0xA6D4,"Completed original gameplay update","System Bus")\nwhile emu.framecount()<4000 do\n emu.frameadvance()\n if emu.framecount()%100==0 then f:flush();ids:flush();local p=io.open(out.."progress.txt","w");p:write(emu.framecount()," ",count);p:close() end\nend\nf:close();ids:close();local p=io.open(out.."done.txt","w");p:write(emu.framecount()," ",count);p:close();client.exit()\n'
(out/'capture.lua').write_text(lua.replace('OUTPUT',out.as_posix()))
# A fresh completion marker is required; never accept data from a failed launch.
if (out/'done.txt').exists():(out/'done.txt').unlink()
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
subprocess.run([str(args.emulator.resolve()),str(rom),'--movie='+str(movie),'--lua='+str(out/'capture.lua')],cwd=args.emulator.resolve().parent,startupinfo=startup,check=True,timeout=300)
assert (out/'done.txt').exists(),'No completion marker; inspect emulator startup and progress.txt'
ids=[int(x) for x in (out/'frames.txt').read_text().splitlines()]
assert len(ids)>1800 and (out/'ram.bin').stat().st_size==len(ids)*2048
manifest=dict(movie_sha256=hashlib.sha256(movie.read_bytes()).hexdigest(),rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(),emulator='BizHawk 2.3.1 / NesHawk',emulator_sha256=hashlib.sha256(args.emulator.read_bytes()).hexdigest(),rows=len(ids),capture_pc='0xA6D4',sampling='Completed game updates; frames.txt contains emulator frame IDs',read_only=True)
(out/'manifest.json').write_text(json.dumps(manifest,indent=2));print(manifest)
