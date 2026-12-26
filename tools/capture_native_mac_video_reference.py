#!/usr/bin/env python3
"""Replay a saved Joe entry/input stream in the unmodified original FCEUX ROM.

Uses one controlled entry setup after the natural intro, never later repairs.
Captures completed-NMI RAM and real PPU screenshots around requested updates.
"""
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
from extract_palette_profiles import NES_RGB

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--updates',type=int,nargs='+',default=[43,48]);a=p.parse_args()
    case=json.loads(a.case.read_text());assert case['match']==0 and not case['invincible']
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    entry=(a.case.parent/case['entry_file']).read_bytes();buttons=(a.case.parent/case['input_file']).read_bytes()
    assert hashlib.sha256(entry).hexdigest()==case['entry_sha256']
    assert hashlib.sha256(buttons).hexdigest()==case['input_sha256']
    (out/'entry.bin').write_bytes(entry);(out/'inputs.bin').write_bytes(buttons)
    (out/'palette.pal').write_bytes(bytes(v for rgb in NES_RGB[:64] for v in rgb))
    limit=max(a.updates)+3
    script=r'''
local out=OUTPUT
local function read(name)local f=assert(io.open(out..name,'rb'));local s=f:read('*a');f:close();return s end
local entry=read('entry.bin');local inputs=read('inputs.bin')
local ram=assert(io.open(out..'ram.bin','wb'));local ticks=assert(io.open(out..'updates.txt','w'))
local seeded=false;local update=0;local frame=0
memory.registerexec(0xA6D4,function()
 if seeded then update=update+1;ram:write(memory.readbyterange(0,2048));ticks:write(frame,' ',update,'\n') end
end)
emu.speedmode('maximum')
for i=1,5000 do
 frame=i
 local pad={}
 if seeded then
  local b=inputs:byte(update+1) or 0
  local names={'right','left','down','up','start','select','B','A'}
  for bit=0,7 do if math.floor(b/2^bit)%2==1 then pad[names[bit+1]]=true end end
 elseif i%300>=180 and i%300<184 then pad.start=true end
 joypad.set(1,pad);emu.frameadvance()
 if not seeded and memory.readbyte(0x300)==1 and memory.readbyte(0x50)==129 and
  memory.readbyte(0x90)==129 and memory.readbyte(0x51)==128 and memory.readbyte(0x91)==0 then
  local natural=assert(io.open(out..'natural-entry.bin','wb'))
  natural:write(memory.readbyterange(0,2048));natural:close()
  local nmi_enabled=memory.readbyte(0x10)>=128
  for address=0,2047 do
   if address<0x100 or address>=0x200 then memory.writebyte(address,entry:byte(address+1)) end
  end
  -- The offline runner invokes NMI itself, so its PPUCTRL shadow has bit7
  -- clear. Keep real hardware NMI generation enabled in the full emulator.
  memory.writebyte(0x10,entry:byte(17)%128+(nmi_enabled and 128 or 0))
  seeded=true
 end
 if seeded and update>=1 then
  local wanted=REQUESTED
  for _,n in ipairs(wanted) do
   if math.abs(update-n)<=2 then gui.savescreenshotas(out..'update-'..update..'.png') end
  end
 end
 if seeded and update>=LIMIT then break end
end
ram:close();ticks:close()
local done=assert(io.open(out..'done.txt','w'));done:write(update);done:close()
seeded=false
'''
    script=script.replace('OUTPUT',json.dumps(str(out)+'/')).replace('REQUESTED','{'+','.join(map(str,a.updates))+'}').replace('LIMIT',str(limit))
    lua=out/'capture.lua';lua.write_text(script)
    (out/'done.txt').unlink(missing_ok=True)
    exe=shutil.which('fceux') or '/usr/games/fceux'
    env=dict(os.environ,QT_QPA_PLATFORM='offscreen',SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy')
    # The installed 2021 FCEUX passes a sub-PATH_MAX buffer to realpath's
    # fortified wrapper. Modern glibc rejects even short paths. Resolve into
    # libc-owned storage, then bounds-check the ACTUAL path before copying.
    # This preserves bounds checking and changes neither emulator nor ROM.
    shim=out/'realpath_compat.c'
    shim.write_text('''#define _GNU_SOURCE
#include <stdlib.h>
#include <string.h>
#include <errno.h>
char *__realpath_chk(const char *path,char *to,size_t size){
 if(!to)return realpath(path,0);
 char *p=realpath(path,0);if(!p)return 0;
 size_t n=strlen(p)+1;if(n>size){free(p);errno=ERANGE;return 0;}
 memcpy(to,p,n);free(p);return to;
}
''')
    library=out/'realpath_compat.so'
    subprocess.run([shutil.which('cc') or 'gcc','-shared','-fPIC','-O2',str(shim),'-o',str(library)],check=True)
    env['LD_PRELOAD']=str(library)+(':'+env['LD_PRELOAD'] if env.get('LD_PRELOAD') else '')
    with (out/'fceux.log').open('w') as log:
        command=[exe,'--no-config','1','--sound','0','--pal','0','--newppu','1',
            '--palette',str(out/'palette.pal'),'--loadstate','99','--savestate','99',
            '--loadlua',str(lua),str(ROOT/'assets/punchout.nes')]
        process=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT)
        end=time.monotonic()+90
        try:
            while process.poll() is None and not (out/'done.txt').exists() and time.monotonic()<end:
                time.sleep(.05)
            assert (out/'done.txt').exists(),('FCEUX did not complete',process.poll())
        finally:
            if process.poll() is None:process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait()
    assert int((out/'done.txt').read_text())>=limit
    report=dict(completed=True,case=case['case'],entry_sha256=case['entry_sha256'],input_sha256=case['input_sha256'],
        rom_sha256=hashlib.sha256((ROOT/'assets/punchout.nes').read_bytes()).hexdigest(),
        executable=exe,updates=limit,post_entry_repairs=False,screenshot_updates=a.updates)
    report['emulator_exit_code']=process.returncode
    report['executable_sha256']=hashlib.sha256(Path(exe).read_bytes()).hexdigest()
    report['lua_sha256']=hashlib.sha256(lua.read_bytes()).hexdigest()
    report['entry_adapter']=dict(preserved_processor_stack=True,preserved_physical_nmi_enable=True)
    report['realpath_compat_sha256']=hashlib.sha256(shim.read_bytes()).hexdigest()
    (out/'capture.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
