"""Check the linked scene fade workspace exchange preserves the entire core."""
from pathlib import Path
import os,random,json,hashlib
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1]
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
program,symbols=load(O/'Playable.elf')
vm=(symbols['core']&65535)+496;cache=symbols['po_storage']&65535;rng=random.Random(3723)
assert vm+320<=cache or cache+320<=vm
for case in range(64):
 memory=bytearray(rng.randbytes(4096));before=memory[:];expected=before[:]
 expected[vm:vm+320],expected[cache:cache+320]=before[cache:cache+320],before[vm:vm+320]
 _,cycles,_,writes,_=run(program,symbols['fade_swap'],memory,0,0,0,0)
 assert memory==expected and len(writes)==640
 assert set(writes)==set(range(vm,vm+320))|set(range(cache,cache+320))
 run(program,symbols['fade_swap'],memory,0,0,0,0)
 assert memory==before
report=dict(passed=True,cases=64,bytes_per_region=320,cycles=cycles,
 exact_write_bounds=True,round_trip_restored=True,
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
 cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'scene-fade-swap-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
