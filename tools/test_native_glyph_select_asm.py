#!/usr/bin/env python3
"""Execute integrated ASM glyph parsing against freshly compiled original C."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import zlib
from avr_tools import tool
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
G,WORK=0x640,0x800


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    built=json.loads(bind(a.prepared/'validation.json'));assert built['passed']
    for path,h in built['source_bindings'].items():bind(path,h)
    out=a.output/'reference';out.mkdir(exist_ok=True)
    header=out/'uzebox.h';header.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(header)
    shim=out/'fixture.c';shim.write_text('#include <uzebox.h>\nvolatile u8 po_epoch,po_error,po_opponent;\n');bind(shim)
    extend=out/'reference_extend.c';extend.write_text('#include "PunchOutNativeGlyphExtend.c"\nu16 PO_TestExtension(PO_NativeGlyph*g){return select_extension(g);}\n');bind(extend)
    sources=[ROOT/'src'/n for n in ('PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c','PlayableNativeGlyphExtend.c','PlayableStorage.c')]
    bind(ROOT/'src/PunchOutNativeGlyphExtend.c');bind(ROOT/'src/PunchOutNativeGlyphSelect.inc')
    sources += [extend,ROOT/'kernel/spiram.s',shim]
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-DPO_ROM_MAC_MOTION=1','-DPO_NATIVE_TILE_STORAGE=1',
        '-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        cp=out/'compat.h';cp.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');bind(cp);compat=['-include',str(cp)]
    objects=[]
    for path in sources:
        bind(path);obj=out/(path.stem+'.o');objects.append(obj)
        subprocess.run([tool('avr-gcc'),*flags,*(['-x','assembler-with-cpp'] if path.suffix=='.s' else compat),'-c',str(path),'-o',str(obj)],check=True)
    elf=out/'glyph.elf';binary=out/'glyph.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,--relax,-e,PO_TableReset,-u,PO_NativeGlyph_Select,-u,PO_TestExtension,-u,PO_NativeGlyph_SelectExtended,-u,PO_NativeGlyph_LineStateExtended',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    targets=[]
    for e,b in ((elf,binary),(a.prepared/'rows.elf',a.prepared/'rows.bin')):
        bind(e);program,symbols=load(e);flash=bind(b).ljust(65536,b'\0');targets.append((program,symbols,flash))
    rng=random.Random(0x4699901);digest=hashlib.sha256();counts={};accepted=unknown=blank=faults=0;stacks=[0,0];clocks=[0,0]
    template={};images={i:bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{i:02}.bin') for i in range(14)}
    def invoke(target,index,mem,image,entry,args,fault=False):
        nonlocal faults
        program,symbols,flash=target;bus=CacheSPI(bytearray(image),mem);final={};seen=False
        def read(at,clock):
            nonlocal seen
            value=bus.read(at,clock)
            if fault and not seen and at==0x4e and bus.reads:
                seen=True;mem[symbols['po_epoch']&65535]=(mem[symbols['po_epoch']&65535]+1)&255;value^=128
            return value
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args)
        _,cost,_,writes,reads=run(program,symbols[entry],mem,0,0,0,0,registers=saved,registers_out=final,
            flash=flash,hardware_stack=True,io_read=read,io_write=bus.write,max_steps=3000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),entry
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little') and bus.port&16 and bus.pending is None
        start,bss=(symbols[n]&65535 for n in ('__data_start','__bss_end'))
        allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(G,G+9))|set(range(WORK,WORK+34))|set(range(0xf00,4352))
        assert set(reads)<=allowed and set(writes)<=allowed,(entry,set(reads)-allowed,set(writes)-allowed)
        assert mem[G-1]==mem[G+9]==mem[WORK-1]==mem[WORK+34]==165
        assert not bus.stores and bytes(bus.image)==image
        if entry!='PO_TableReset':
            use=[at for at in writes if at>=0xf00];stacks[index]=max(stacks[index],4352-min(use) if use else 0);clocks[index]+=cost
        return (final[24]|final[25]<<8,bytes(mem[G:G+9]),bytes(mem[WORK:WORK+34]),mem[symbols['po_error']&65535],bus.reads,seen)
    for match,image in images.items():
        for i,t in enumerate(targets):
            program,s,flash=t;mem=bytearray(65536);start,end=(s[n]&65535 for n in ('__data_start','__data_end'))
            mem[start:end]=flash[s['__data_load_start']:s['__data_load_start']+end-start]
            mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
            for n,v in (('po_epoch',77),('po_opponent',match),('po_error',0)):mem[s[n]&65535]=v
            mem[G-1:G+10]=b'\xa5'*11;mem[WORK-1:WORK+35]=b'\xa5'*36
            invoke(t,i,mem,image,'PO_TableReset',{});template[match,i]=bytes(mem)
    def case(match,mode,glyph,raw,label,image=None,line=None,fault=False):
        nonlocal accepted,unknown,blank,faults
        image=images[match] if image is None else image;results=[]
        for i,t in enumerate(targets):
            mem=bytearray(template[match,i]);mem[G:G+9]=glyph;mem[WORK:WORK+34]=raw
            args={24:G&255,25:G>>8}
            if line is not None:
                band,scroll,high=line;args.update({22:band,20:scroll,18:WORK&255,19:WORK>>8,16:high})
                entry='PO_NativeGlyph_LineStateExtended'
            else:entry=(('PO_NativeGlyph_Select','PO_TestExtension','PO_NativeGlyph_SelectExtended') if not i else
                        ('PO_NativeGlyph_Select','PO_NativeGlyph_SelectExtensionAsm','PO_NativeGlyph_SelectExtended'))[mode]
            result=invoke(t,i,mem,image,entry,args,fault);results.append(result)
        assert results[0]==results[1],(label,match,mode,line,glyph.hex(),[(r[:4],len(r[4]),r[5]) for r in results])
        value,g,work,error,trace,seen=results[0];counts[label]=counts.get(label,0)+1
        accepted+=0<value<65535;unknown+=value==65535;blank+=value==0;faults+=seen
        digest.update(struct.pack('<BBHBB',match,mode,value,error,seen)+g+work)
        digest.update(hashlib.sha256(b''.join(at.to_bytes(4,'little') for at in trace)).digest())
    keys=json.loads(bind(ROOT/'build/native-glyph-extended-allocated-v54/keys.json'))
    queries=[]
    for k in keys:
        key=bytes.fromhex(k);flags,bank,n=key[:3];packed=0 if flags&128 else (n+3)//4
        pal=bytes([(flags>>2)&3]*n) if flags&128 else bytes((key[3+j//4]>>(2*(j&3)))&3 for j in range(n))
        queries.append((flags&1,bank,(flags>>1)&1,key[3+packed:],pal))
    def rawcase(match,mode,q,label,patch=None,image=None,fault=False):
        actor,bank,high,tiles,pal=q;n=len(tiles);raw=tiles+b'\xa5'*(17-n)+pal+b'\xa5'*(17-n)
        g=bytearray(struct.pack('<HHBBBBB',WORK,WORK+17,n,bank,high,actor,37))
        if patch:
            offset,value=patch
            # Pointer boundary cases are actual NULLs. Clearing just the
            # high byte of WORK+17 would point into AVR's register file,
            # outside the allocated-array contract of this selector.
            if offset<4:g[offset&~1:(offset&~1)+2]=bytes(2)
            else:g[offset]=value
        case(match,mode,bytes(g),raw,label,image=image,fault=fault)
    for match in range(14):
        for index,q in enumerate(queries):
            for mode in (0,1):rawcase(match,mode,q,'catalog',fault=match==11 and index%37==0)
        print('PASS shared glyph catalog',match,'cases',sum(counts.values()),flush=True)
    for _ in range(4096):
        actor,bank,high,tiles,pal=rng.choice(queries);tiles=bytearray(tiles);pal=bytearray(pal)
        if rng.randrange(2):tiles[rng.randrange(len(tiles))]=rng.randrange(256)
        else:pal[rng.randrange(len(pal))]=rng.randrange(8)
        leading=rng.randrange(0, min(4,17-len(tiles))+1);trailing=rng.randrange(0,min(4,17-len(tiles)-leading)+1)
        tiles=bytes(rng.choice((253,254,255)) for _ in range(leading))+tiles+bytes((255,))*trailing
        pal=bytes((3,))*leading+pal+bytes((3,))*trailing
        rawcase(11,rng.randrange(2),(actor,bank,high,tiles,pal),'seeded-strips')
    for offset,values in ((0,(0,)),(1,(0,)),(2,(0,)),(3,(0,)),(4,(0,18,255)),(5,(4,255)),(6,(2,255)),(7,(2,255))):
        for value in values:
            for mode in (0,1):rawcase(11,mode,queries[0],'invalid-fields',(offset,value))
    # Mutate only mapped catalog payload bytes, leaving sparse-map/header IO
    # routing intact. Include bounds, prefix/rank, flags and variant controls.
    rs=targets[0][1];map_at=int.from_bytes(template[11,0][rs['native_map']&65535:(rs['native_map']&65535)+4],'little')
    payload=[]
    for virtual in range(0xd200,0xe000,256):
        page=int.from_bytes(images[11][map_at+((virtual>>8)-0x80)*2:map_at+((virtual>>8)-0x80)*2+2],'little')
        if page<512:payload.extend(range(page*256,page*256+256))
    assert payload
    for _ in range(512):
        image=bytearray(images[11])
        for _ in range(rng.randrange(1,5)):image[rng.choice(payload)]=rng.choice((0,1,17,18,128,254,255,rng.randrange(256)))
        rawcase(11,rng.randrange(2),rng.choice(queries),'mutated-catalog',image=bytes(image))
    all_lines=json.loads(zlib.decompress(bind(ROOT/'build/native-roster-glyphs-extended-v54/queries.json.z')))
    representatives={}
    for q in all_lines:representatives.setdefault(q['expected'],q)
    selected=list(representatives.values())+rng.sample(all_lines,256)
    for i,q in enumerate(selected):
        match=i%14;image=bytearray(images[match]);image[7962:8173]=bytes.fromhex(q['shadow'])
        g=struct.pack('<HHBBBBB',0,0,42,q['bank'],255,q['actor'],37)
        case(match,2,g,bytes((165,))*34,'line-state',image=bytes(image),line=(q['band'],q['scroll'],q['incoming_high']),fault=i%31==0)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py',ROOT/'tools/avr_tools.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=built['compiler'],seed=0x4699901,
        cases=sum(counts.values()),cases_by_kind=counts,accepted=accepted,unknown=unknown,blank=blank,
        real_original_C_and_integrated_ASM=True,all_catalog_keys_all14images=True,epoch_read_retries=faults,
        mutated_catalog_cases=512,seeded_strip_cases=4096,complete_glyph_scratch_status_and_SPI_trace=True,
        actual_kernel_SPI=True,ABI_SP_r1_and_canaries=True,maximum_stack_bytes_C_ASM=stacks,
        total_clocks_C_ASM=clocks,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS shared glyph C/ASM',result['cases'],'stack',stacks,'digest',digest.hexdigest(),flush=True)

if __name__=='__main__':main()
