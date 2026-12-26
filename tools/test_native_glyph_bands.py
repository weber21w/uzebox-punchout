#!/usr/bin/env python3
"""Check native band extraction against full original-ROM nametables.

Every captured physical strip and seeded arbitrary shadow mutations are checked.
The oracle reads PPU tile/attribute addresses, independently of C shadow offsets.
This verifies strip loading, not incoming latch calculation or final rendering.
"""
import argparse,ctypes as C,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import host_compiler
from build_native_tile_storage import shadow_addresses

ROOT=Path(__file__).resolve().parents[1]
BANDS=[(0,b) for b in range(11,28)]+[(1,b) for b in range(17,23)]+[(1,24)]
WRAPPER=r'''
#include "PunchOutNativeGlyph.h"
#include <string.h>
static const u8 *shadow;
static u8 error;
void PO_NativeGlyph_ShadowRead(u8 index,u8 *to,u8 count){
    if((u16)index+count>211){error=1;return;}
    memcpy(to,shadow+index,count);
}
__attribute__((visibility("default")))
u8 test_load(const u8 *source,u8 actor,u8 band,u8 *out){
    u8 storage[36];memset(storage,165,sizeof(storage));shadow=source;error=0;
    PO_NativeGlyph g={0,0,42,123,234,actor,37};
    PO_NativeGlyph before=g;
    u8 valid=PO_NativeGlyph_Load(&g,band,storage+1);
    if(error || storage[0]!=165 || storage[35]!=165 ||
       g.bank!=123 || g.high!=234 || g.actor!=actor)return 255;
    if(valid){
        if(g.tiles!=storage+1 || g.palettes!=storage+18 || g.first!=255)return 255;
    }else if(memcmp(&g,&before,sizeof(g)))return 255;
    out[0]=g.count;memcpy(out+1,storage+1,34);return valid;
}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',nargs='+',type=Path,required=True)
    p.add_argument('--prefixes',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    wrapper=out/'wrapper.c';wrapper.write_text(WRAPPER);library=out/'bands.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-fvisibility=hidden',
                    '-I'+str(out),'-I'+str(ROOT/'src'),str(wrapper),str(ROOT/'src/PunchOutNativeGlyphBand.c'),
                    '-o',str(library)],check=True)
    lib=C.CDLL(str(library));load=lib.test_load;ptr=C.POINTER(C.c_ubyte)
    load.argtypes=[ptr,C.c_ubyte,C.c_ubyte,ptr];load.restype=C.c_ubyte
    positions=shadow_addresses();buffer=(C.c_ubyte*211)();result=(C.c_ubyte*35)()
    strips=mutations=fields=0;queries={}
    def compare(ppu,shadow,collect=True):
        nonlocal strips
        buffer[:]=shadow
        for actor,band in BANDS:
            assert load(buffer,actor,band,result)==1
            nt=1 if actor and band==24 else 0
            cols=list(range(24,32)) if nt else (list(range(8,25)) if actor else list(range(1,9)) if band==27 else list(range(3,8)))
            tiles=bytes(ppu[nt*1024+band*32+x] for x in cols)
            palettes=bytes((ppu[nt*1024+960+band//4*8+x//4]>>(((band&2)<<1)|(x&2)))&3 for x in cols)
            if collect:queries.setdefault((actor,band,tiles,palettes),shadow)
            assert result[0]==len(cols) and bytes(result[1:18])==tiles+bytes([165])*(17-len(cols)),(actor,band,'tiles')
            assert bytes(result[18:35])==palettes+bytes([165])*(17-len(cols)),(actor,band,'attributes')
            strips+=1
    # Check the fixed bits against every opponent's actual executed entrance.
    initials=[]
    for match in range(14):
        initial=read(a.prefixes/f'initial-{match:02}.ppu');initials.append(initial)
        compare(initial,bytes(initial[address-0x2000] for address in positions))
    captured=0
    for folder in a.captures:
        data=json.loads(read(folder/'contexts.json'));assert data['all_fields_captured'];fields+=len(data['fields'])
        for context in data['contexts']:
            ppu=read(folder/context['ppu_file']);assert hashlib.sha256(ppu).hexdigest()==context['ppu_sha256']
            compare(ppu,bytes(ppu[address-0x2000] for address in positions));captured+=1
        print('PASS live shadow bands',folder.name,len(data['contexts']),'contexts',flush=True)
    rng=random.Random(0x211039)
    for _ in range(2048):
        ppu=bytearray(rng.choice(initials));shadow=rng.randbytes(211)
        for address,value in zip(positions,shadow):ppu[address-0x2000]=value
        compare(ppu,shadow,collect=mutations<64);mutations+=1
    invalid=0
    for actor in (0,1,2,255):
        for band in range(256):
            if (actor,band) in BANDS:continue
            assert load(buffer,actor,band,result)==0 and bytes(result[1:])==bytes([165])*34
            invalid+=1
    query_file=out/'queries.json'
    query_file.write_text(json.dumps([dict(actor=k[0],band=k[1],tiles=k[2].hex(),palettes=k[3].hex(),shadow=v.hex()) for k,v in queries.items()])+'\n');read(query_file)
    for path in (Path(__file__),ROOT/'src/PunchOutNativeGlyphBand.c',ROOT/'src/PunchOutNativeGlyph.h',ROOT/'tools/build_native_tile_storage.py'):read(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
                incoming_latch_computed=False,final_row_templates_supplied=False,
                captured_fields=fields,captured_contexts=captured,original_entrances=14,
                exact_physical_strips=strips,seed=0x211039,arbitrary_shadow_cases=mutations,
                invalid_actor_band_cases=invalid,caller_abi_and_scratch_guards=True,source_bindings=bindings)
    report['avr_query_strips']=len(queries)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))


if __name__=='__main__':main()
