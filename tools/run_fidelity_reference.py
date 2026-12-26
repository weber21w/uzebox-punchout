"""Capture an unmodified first bout in the supplied Windows FCEUX, then compare."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys
R=Path(__file__).resolve().parents[1]
O=R/'build/fidelity-reference';O.mkdir(exist_ok=True)
runtime=O/'runtime';runtime.mkdir(exist_ok=True)
exe=R/'assets/fceux64.exe';rom=R/'assets/punchout.nes'
shutil.copyfile(exe,runtime/exe.name)
# The prior diagnostic bundle supplies optional runtime DLLs, if present.
for p in (R/'build/diagnostic-deps/fceux').glob('*.dll'):shutil.copyfile(p,runtime/p.name)
(O/'done.txt').unlink(missing_ok=True)
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
subprocess.run([str(runtime/exe.name),'-sound','0','-pal','0','-lua',str(R/'tools/trace_fidelity_reference.lua'),str(rom)],cwd=runtime,startupinfo=startup,check=True,timeout=90)
assert (O/'done.txt').exists(),'FCEUX did not finish the Lua trace'
subprocess.run([sys.executable,'-B',str(R/'tools/trace_playable_gameplay.py'),'fidelity'],check=True,cwd=R)
core=R/'default/playable/gameplay-trace/trace.exe'
(O/'port-joe.csv').write_bytes(subprocess.check_output([str(core),'0','flow']))
manifest={'rom_sha256':hashlib.sha256(rom.read_bytes()).hexdigest(),'fceux_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'scenario':'Natural boot and Start only; no RAM edits in NES. Port trace has no inputs before its first knockdown.','frames':3600,'core_sources_sha256':hashlib.sha256(b''.join(p.read_bytes() for p in sorted((R/'src').glob('PunchOut*.[ch]')))).hexdigest()}
(O/'manifest.json').write_text(json.dumps(manifest,indent=2))
subprocess.run([sys.executable,'-B',str(R/'tools/compare_fidelity_reference.py')],check=True,cwd=R)
