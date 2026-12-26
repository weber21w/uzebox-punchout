#!/usr/bin/env python3
"""Replay executed-ROM fields through the host FG64 interval frontend model."""
import hashlib,json,subprocess,sys
from pathlib import Path
from avr_tools import host_compiler
import test_native_foreground_interval_core as interval
ROOT=Path(__file__).resolve().parents[1]
original_build=interval.build

def build(out,layouts):
    exe,compiled=original_build(out,layouts)
    shim=out/'video_host.c';code=shim.read_text()
    code=code.replace('#include "PunchOutNativeForegroundRows.h"','#include "PunchOutNativeForegroundFixed.h"\n#include "PunchOutNativeForegroundRows.h"')
    assert code.count('PO_NativeForegroundIndex_Init(')==1
    code=code.replace('PO_NativeForegroundIndex_Init(','PO_NativeForegroundFixed_Init(');shim.write_text(code)
    extra=[ROOT/'src'/n for n in ('PunchOutNativeForegroundFixed.c','PunchOutNativeForegroundFixedReference.c',
        'PunchOutNativeForegroundFixedDecode.c','NativeForegroundVectorFindSupport.c')]
    files=list(dict.fromkeys([p for p in compiled if p.suffix=='.c' and p.name not in ('Core.c','PunchOutNativeForegroundVector.c')]+extra))
    subprocess.run([host_compiler(),'-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',
        '-DSTATE_FUZZ_INVINCIBLE=0','-DPO_ROM_MAC_MOTION=1','-DPO_ROM_OPP_PATTERN=1','-DPO_NATIVE_VIDEO=1',
        '-DPO_MAC_SEQUENCE_SPI=1','-DPO_SHARED_SCENE_READ=1','-DPO_NativeForegroundFixed_FindReference=PO_NativeForegroundVector_Find',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel'),*map(str,files),'-o',str(exe)],check=True)
    return exe,[*compiled,*extra]

def main():
    interval.build=build;interval.main()
    path=Path(sys.argv[sys.argv.index('--output')+1])/'validation.json';report=json.loads(path.read_text());assert report['passed']
    for source in (Path(__file__),ROOT/'src/PunchOutNativeForegroundFixed.h'):
        report['source_bindings'][str(source.resolve())]=hashlib.sha256(source.read_bytes()).hexdigest()
    report.update(predecoded_FG64=True,host_C_frontend_model=True,assembly_runtime_execution=False)
    path.write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
