#!/usr/bin/env python3
"""Execute every resident NR52 payload and FG64 vector after collection.

Compare complete canonical root/exception domains to the pre-collection
images and every selected row through the actual C storage/predictor decoder.
This covers all stored programs, including ones absent from the ROM captures.
It is not proof that the stored catalog covers every possible game state.
"""
import argparse,ctypes as C,hashlib,json,struct
from pathlib import Path
from native_referee_palette import resident
from native_source_graph import resident_graph,metadata_graph,pixels
from native_row_predict import decode
ROOT=Path(__file__).resolve().parents[1]


def wire(row):
    flags=(8 if row['ko'] else 0);normal=tired=a=b=ax=bx=sx=0
    if row['spi'] is not None:
        normal,tired,sx,follows=row['spi'];flags|=1|(16 if follows else 0)
    if row['draws']:
        a,ax=row['draws'][0];flags|=2
        if len(row['draws'])==2:b,bx=row['draws'][1];flags|=4
    return struct.pack('<IIHHBBBB',normal,tired,a,b,ax,bx,sx,flags)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host',type=Path,default=ROOT/'build/native-collected-fight-rows-host-v75')
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-referee-ready-allocated-v75')
    p.add_argument('--original',type=Path,default=ROOT/'build/native-compressed-seed-allocated-v75')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    for folder in (a.host,a.layouts,a.original):
        v=json.loads(bind(folder/'validation.json'));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
    bind(a.host/'fight.so');lib=C.CDLL(str(a.host/'fight.so'));ptr=C.POINTER(C.c_ubyte)
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
    lib.decode_payload.argtypes=[C.c_uint16,C.c_ubyte,C.c_ubyte,C.c_ubyte,ptr];lib.decode_payload.restype=C.c_ubyte
    lib.decode_foreground.argtypes=[C.c_ubyte,ptr,ptr,ptr];lib.decode_foreground.restype=C.c_ubyte
    cases=[];total_rows=total_fg=total_roots=total_pixels=0
    for match in range(14):
        for folder in (a.layouts,a.original):
            for ext in ('bin','json'):bind(folder/f'fight-{match:02}.{ext}')
        old=resident(a.original,match);new=resident(a.layouts,match)
        mapping=json.loads(bind(a.layouts/f'collection-{match:02}.json'))['mapping']
        graphs=[resident_graph(d['image'],d['layout']) for d in (old,new)]
        assert {int(rid) for rid in mapping}==graphs[0]['ids']
        assert set(mapping.values())==set(range(len(mapping)))
        for rid,nid in mapping.items():
            assert new['records'][nid]==old['records'][int(rid)]
            for mode in ('normal','tired'):
                assert pixels(new['records'][nid],new[mode],new['blue'])==pixels(old['records'][int(rid)],old[mode],old['blue'])
                total_pixels+=64
        canonical=[metadata_graph(g['stream'],lambda rid,d=d:(pixels(d['records'][rid],d['normal'],d['blue']),pixels(d['records'][rid],d['tired'],d['blue'])))
                   for d,g in zip((old,new),graphs)]
        for k in ('header','widths','glyphs','roots'):assert canonical[0][k]==canonical[1][k],(match,k)
        total_roots+=len(canonical[0]['roots'])
        for d,g in zip((old,new),graphs):
            assert lib.start(array(d['image']),match,array(bytes(211)))
            for at,size,count in g['metadata']['programs']:
                raw=g['stream'][20+at:20+at+size];rows=decode(raw,count)
                for index,row in enumerate(rows):
                    out=array(b'\xa5'*18)
                    assert lib.decode_payload(at,size,count,index,C.cast(C.byref(out,1),ptr)),(match,at,index)
                    assert out[0]==out[-1]==165 and bytes(out[1:-1])==wire(row),(match,at,index,'C predictor mismatch')
                    total_rows+=1
        # All foreground lookup/matching bytes and all origins remain exact;
        # only count/bit width and active source IDs can differ.
        before,after=graphs[0]['index'],graphs[1]['index'];expected=bytearray(before)
        expected[5]=after[5];expected[18:20]=after[18:20]
        count=0
        assert lib.start(array(new['image']),match,array(bytes(211)))
        for at in range(graphs[0]['vector_start'],len(before),25):
            raw=after[at:at+25]
            for y in range(8):
                if not before[at]>>y&1:continue
                off=at+1+y*3;rid=struct.unpack_from('<H',before,off)[0]
                struct.pack_into('<H',expected,off,mapping[str(rid)])
            for x in (9,16,128,239):
                for fine in range(8):
                    key=array(bytes((x,fine)));out=array(b'\xa5'*26);saved=bytes(raw);mask=0;selections=[(65535,0)]*8
                    for y in range(8):
                        if not raw[0]>>y&1:continue
                        rid,dx=struct.unpack_from('<Hb',raw,1+y*3)
                        sx=88 if rid==graphs[1]['zero'] else x+8+dx
                        if not 16<=sx<=143:continue
                        index=(y-fine)&7;mask|=1<<index;selections[index]=(rid,sx)
                    actual=lib.decode_foreground(match,key,array(raw),C.cast(C.byref(out,1),ptr))
                    assert actual==mask and out[0]==out[-1]==165
                    if mask:assert bytes(out[1:-1])==b''.join(struct.pack('<HB',*v) for v in selections)
                    else:assert bytes(out)==b'\xa5'*26
                    assert bytes(key)==bytes((x,fine)) and raw==saved
                    total_fg+=1;count+=1
        assert expected==after,(match,'FG64 domains or origins changed')
        item=dict(match=match,rooted_records=len(mapping),complete_roots=len(canonical[0]['roots']),
                  old_programs=len(graphs[0]['metadata']['programs']),new_programs=len(graphs[1]['metadata']['programs']),foreground_C_decodes=count)
        cases.append(item);print('PASS full source consumer graph',item,flush=True)
    for name in ('test_native_collected_source_graph.py','native_source_graph.py','native_referee_palette.py','native_row_predict.py'):bind(ROOT/'tools'/name)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        profiles=14,complete_NR52_roots=total_roots,actual_C_predictor_selected_rows=total_rows,
        actual_C_foreground_vector_decodes=total_fg,normal_tired_source_pixels_checked=total_pixels,
        all_stored_domains_priorities_and_origins_preserved=True,all_reachable_source_pixels_exact=True,
        every_possible_game_state_coverage_proven=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,
        cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(v,indent=2)+'\n')


if __name__=='__main__':main()
