#!/usr/bin/env python3
"""Run the existing ROM sequencer differential without replacing older proofs."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/mac-sequence-ROM-v115';output.mkdir(parents=True,exist_ok=True)
    (output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    paths=[Path(__file__),ROOT/'tools/test_mac_sequence_rom.py',ROOT/'tools/mini6502.py',ROOT/'tools/test_live_fight_graphics_bridge.py',ROOT/'assets/punchout.nes']
    paths += [ROOT/'src'/n for n in ('PunchOutMacSequence.c','PunchOutMacSequence.h','PunchOutMacSequenceData.h','PunchOutInput.c','PunchOutInput.h','PunchOutCore.h')]
    bindings={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    path=ROOT/'tools/test_mac_sequence_rom.py';source=path.read_text();start=source.index('    out=root/(');end=source.index("    (out/'validation.json')",start)
    source=source[:start]+"    out=root/'build/mac-sequence-ROM-v115';out.mkdir(parents=True,exist_ok=True)\n"+source[end:]
    assert '--spi-sequence' in sys.argv and '--no-dispatch-trace' not in sys.argv,'Verify SPI reads with all dispatch bytes compared'
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
    result=json.loads((output/'validation.json').read_text());assert result['passed'] and result['sequence_read_callback'] and result['dispatch_trace'] and not result['excluded_dispatch_bytes']
    for name,h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h,name
    result.update(component_only=True,ship_eligible=False,actual_original_ROM_executed=True,host_C_only=True,complete_Mac_mechanics_verified=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
