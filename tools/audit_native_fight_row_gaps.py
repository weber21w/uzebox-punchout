#!/usr/bin/env python3
"""Explain rejected live rows without substituting unsafe empty-FG plans."""
import ctypes as C
import hashlib
import json
from collections import Counter
from pathlib import Path

from build_native_glyph_templates import shape
from extract_chr_graphics import read_ines
from pose_avr_test_cpu import load
from test_native_mac_composite_rows import program_for

ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-fight-row-gaps-v70';output.mkdir(exist_ok=True,parents=True);bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or expected==h,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    folder=ROOT/'build/native-fight-rows-host-v70';host=json.loads(bind(folder/'validation.json'))
    assert host['passed'] and host['coverage_audit'] and not host['all_sampled_rows_resolved']
    for path,h in host['source_bindings'].items():bind(Path(path),h)
    lib=C.CDLL(str(folder/'fight.so'));ptr=C.POINTER(C.c_ubyte)
    lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
    lib.resolve.argtypes=[ptr,ptr,C.c_uint16,ptr];lib.resolve.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    counts=Counter();memo={};classes=set()
    for failure in host['failures']:
        key=bytes.fromhex(failure['independent_key']);fg=bytes.fromhex(failure['foreground'])
        assert key[2:4]==b'\0\0' and key==bytes.fromhex(failure['producer_key'])
        assert not failure['independent_lookup_represented'] and not failure['reader_error']
        assert all(fg[at]&32 for at in range(5,len(fg),5))
        classes.add(int.from_bytes(key[:2],'little'));query=(failure['match'],key)
        if query not in memo:
            image=bind(ROOT/f'build/native-foreground-cache-allocated-v67/fight-{query[0]:02}.bin')
            assert lib.start(array(image),query[0],array(bytes(211)))
            raw=(C.c_ubyte*16)();ok=lib.resolve(array(key),array(b''),0,raw);memo[query]=(ok,bytes(raw))
        ok,raw=memo[query]
        if ok:
            assert raw[-1]==17  # SPI override plus scroll; not an overlay draw.
            counts['unsafe_source_replacement_if_foreground_omitted']+=1
        else:counts['still_unrepresented_with_empty_foreground']+=1
    keys=json.loads(bind(ROOT/'build/native-glyph-extended-allocated-v54/keys.json'))
    legacy=json.loads(bind(ROOT/'build/native-mac-spi-176-rows-v36/functions.json'))
    elf=ROOT/'build/native-components-avr-v42/Playable.elf';bind(elf);_,symbols=load(elf)
    reused={shape(row['points'])[0] for i,row in enumerate(legacy) if f'native_single_row_{i}' in symbols}
    extension=json.loads(bind(ROOT/'build/native-glyph-templates-v54/rows.json'))
    reused.update(shape(row['points'])[0] for row in extension)
    rom=ROOT/'assets/punchout.nes';bind(rom);chr_rom=read_ines(rom).chr_rom
    templates=[];new_shapes=set();gap_new_shapes=set();pure_classes=set();max_clocks=0;max_gap_points=0
    for gid,hx in enumerate(keys,1):
        key=bytes.fromhex(hx);flags,bank,width=key[:3]
        if flags not in (0x8c,0x8e):continue
        pure_classes.add(gid)
        for fine in range(8):
            points=[];high=flags>>1&1
            for column,tile in enumerate(key[3:]):
                at=(bank if high else 0)*4096+tile*16+fine;lo,hi=chr_rom[at],chr_rom[at+8]
                for x in range(8):
                    bit=7-x;value=(lo>>bit&1)|((hi>>bit&1)<<1)
                    if value:points.append((column*8+x,{1:114,2:0,3:183}[value],False))
                if tile in (253,254):high=tile-253
            normalized,left=shape(points);_,_,clocks=program_for(normalized);assert clocks<=77
            max_clocks=max(max_clocks,clocks)
            if gid in classes:max_gap_points=max(max_gap_points,len(points))
            if normalized not in reused:
                new_shapes.add(normalized)
                if gid in classes:gap_new_shapes.add(normalized)
            templates.append(dict(class_id=gid,fine=fine,width=width*8,left=left,points=points,
                reusable_calibrated_shape=normalized in reused,minimum_drawing_clocks=clocks))
    assert classes<=pure_classes
    templates_file=output/'pure-Mac-templates.json';templates_file.write_text(json.dumps(templates)+'\n');bind(templates_file)
    for path in (Path(__file__),ROOT/'tools/build_native_glyph_templates.py',ROOT/'tools/test_native_mac_composite_rows.py',
                 ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,audit_only=True,runtime_integrated=False,ship_eligible=False,
        rejected_sample_rows=len(host['failures']),affected_classes=sorted(classes),all_rejections_solo_Mac=True,
        all_rejections_with_behind_background_sprites=True,classification_and_mapper_keys_exact=True,
        empty_foreground_substitution_counts=dict(counts),empty_foreground_substitution_not_safe=True,
        pure_Mac_classes=len(pure_classes),pure_Mac_fine_templates=len(templates),
        all_pure_Mac_templates_individually_fit77_clocks=True,maximum_unpadded_drawing_clocks=max_clocks,
        maximum_rejected_class_points=max_gap_points,new_unique_shapes=len(new_shapes),
        new_unique_shapes_for_all_fines_of_rejected_classes=len(gap_new_shapes),
        generic_fallback_font_assembled=False,generic_fallback_allocated=False,
        foreground_composition_or_full_target_fit_proven=False,source_bindings=bindings)
    (output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS row-gap audit',dict(counts),'classes',len(classes),'pure templates',len(templates),
        'new shapes',len(new_shapes),'new gap shapes',len(gap_new_shapes),flush=True)


if __name__=='__main__':main()
