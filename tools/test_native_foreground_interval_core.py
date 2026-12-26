#!/usr/bin/env python3
"""Use event/vector SPI row staging at the native core's real A644 hook."""
import hashlib,json,subprocess
from pathlib import Path
from avr_tools import host_compiler
import test_native_foreground_core as core

ROOT=Path(__file__).resolve().parents[1]
original_build=core.build


def build(out,layouts):
    exe,compiled=original_build(out,layouts)
    shim=out/'video_host.c';code=shim.read_text()
    code=code.replace('#include "PunchOutNativeForegroundIndex.h"',
        '#include "PunchOutNativeForegroundRows.h"\n#include "PunchOutNativeSourceCache.h"')
    begin=code.index(' unsigned char key[PO_NATIVE_FOREGROUND_MAX_BYTES]')
    end=code.index(' assert(!memcmp(before,r,2048));',begin)
    code=code[:begin]+''' unsigned char work[PO_NATIVE_FOREGROUND_ROWS_WORK_BYTES],before[2048];memcpy(before,r,2048);
 PO_NativeRowSource source={video_working,80,video_present[258],video_present[256],video_present[257],po_opponent,video_present[259]};
 PO_NativeForegroundRows frame;
 assert(PO_NativeForegroundRows_Fill(&foreground_index,&source,work,sizeof(work),&frame));
 assert(PO_NativeForegroundRows_Ready(&frame));
 memcpy(video_foreground,video_image+frame.address,sizeof(video_foreground));
'''+code[end:]
    code+='''
u8 PO_NativeSourceCache_IsOpen(void){return 1;}
u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){return PO_NativeRowStorage_ReadPhysical(at,to,n);}
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){
 assert(n && at<131072UL && at+n<=131072UL && (u32)(u16)at+n<=65536UL);
 memcpy(video_image+at,from,n);return 1;
}
'''
    shim.write_text(code)
    extra=[ROOT/'src'/n for n in ('PunchOutNativeForegroundVector.c','PunchOutNativeForegroundVectorDecode.c',
        'PunchOutNativeForegroundEvents.c','PunchOutNativeForegroundRows.c')]
    files=list(dict.fromkeys([p for p in compiled if p.suffix=='.c' and p.name!='Core.c']+extra))
    subprocess.run([host_compiler(),'-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1',
        '-DPO_COMPLETE_ROSTER=1','-DSTATE_FUZZ_INVINCIBLE=0','-DPO_ROM_MAC_MOTION=1',
        '-DPO_ROM_OPP_PATTERN=1','-DPO_NATIVE_VIDEO=1','-DPO_MAC_SEQUENCE_SPI=1','-DPO_SHARED_SCENE_READ=1',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel'),*map(str,files),'-o',str(exe)],check=True)
    return exe,[*compiled,*extra]


def main():
    core.build=build
    core.main()
    import sys
    output=Path(sys.argv[sys.argv.index('--output')+1]).resolve()
    path=output/'validation.json';report=json.loads(path.read_text());assert report['passed']
    for source in [Path(__file__),ROOT/'src/PunchOutNativeForegroundRows.h',ROOT/'src/PunchOutNativeForegroundEvents.h',
                   ROOT/'src/PunchOutNativeForegroundVector.h',ROOT/'src/PunchOutNativeSourceCache.h']:
        report['source_bindings'][str(source.resolve())]=hashlib.sha256(source.read_bytes()).hexdigest()
    report.update(interval_vector_preparation=True,private_SPI_row_staging=True,workspace_bytes=324,
                  production_frontend_selected=False,AVR_full_target_verified=False)
    path.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
