#!/usr/bin/env python3
"""Pack semantic row selection into opponent-specific, independently coded blocks.

Uses existing calibrated drawing entry points and allocated pixel records.
No new drawing or colors are introduced. Position normalization includes the
right clip extent; KO cases retain their absolute anchor. Exact foreground
exceptions retain both their original anchor and complete semantic sprite key.
This does not provide a live OAM frontend or a complete frame budget.
"""
import argparse,hashlib,json,struct
from collections import defaultdict
from pathlib import Path
from pose_avr_test_cpu import load
from pose_codec import pack

ROOT=Path(__file__).resolve().parents[1]


def trim(row,blue):
    start=next((i for i,v in enumerate(row) if v!=blue),64)
    end=next((i+1 for i in range(63,-1,-1) if row[i]!=blue),start)
    return row[start:end],start


def uncompress(raw,size):
    out=bytearray();i=0
    while len(out)<size:
        token=raw[i];i+=1
        if token<128:
            assert token and len(out)+token<=size;out+=raw[i:i+token];i+=token
        else:
            n=token-128+3;distance=raw[i];i+=1
            assert 0<distance<=len(out) and len(out)+n<=size
            for _ in range(n):out.append(out[-distance])
    return bytes(out)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dispatch',type=Path,required=True);p.add_argument('--catalog',type=Path,required=True)
    p.add_argument('--compiled',type=Path,required=True);p.add_argument('--layouts',type=Path,required=True)
    p.add_argument('--elf',type=Path,required=True);p.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    p.add_argument('--chunk-shift',type=int,default=7,choices=(6,7,8,9,10))
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    report=json.loads(bind(a.dispatch/'validation.json'));assert report['passed']
    groups=json.loads(bind(a.dispatch/'groups.json'));plans=json.loads(bind(a.dispatch/'plans.json'))
    keys=[bytes.fromhex(v) for v in json.loads(bind(a.catalog/'keys.json'))];classes=len(keys);assert classes<=512
    functions=json.loads(bind(a.compiled/'functions.json'));layouts=json.loads(bind(a.layouts/'validation.json'));assert layouts['passed']
    bind(a.elf);_,symbols=load(a.elf);blank=symbols['po_mac_row_0']//2
    widths=bytes([0,*[k[2] for k in keys]])
    unpacked=[];absolute=set()
    def base_key(m,r,mo,ro):
        anchor=mo if m else ro;relative=ro-mo if m and r else 0
        extent=max(widths[m] if m else 0,relative+widths[r] if r else 0)
        right=(28-anchor)*8;clip=right if right<extent*8 else 255
        return (m,r,relative,clip),anchor
    for g in groups:
        m,r,f,mo,ro=struct.unpack('<HHBBB',bytes.fromhex(g['key']));base,anchor=base_key(m,r,mo,ro)
        pids=[g['default'],*[q['plan'] for q in g['guards']]]
        if any(pid is not None and plans[pid]['direct_ko'] for pid in pids):absolute.add(base)
        unpacked.append((base,anchor,f,g))
    roles=[0]*(classes+1)
    for (m,r,_,_),_,_,_ in unpacked:
        if m:roles[m]|=64
        if r:roles[r]|=128
    tagged_widths=bytes(w|role for w,role in zip(widths,roles))
    cases=[]
    for match in a.matches:
        image=bind(a.layouts/f'fight-{match:02}.bin');case=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(image).hexdigest()==case['sha256']
        records=json.loads(bind(a.layouts/f'rows-{match:02}.json'));blue=image[32768+48]
        by_shape=defaultdict(list)
        for r in records:
            shape,start=trim(bytes.fromhex(r['semantic_pixels']),blue);by_shape[shape].append((r,start))
        compiled_programs={};source_programs={}
        def encode(pid,anchor,anchors=None,scroll=176):
            anchors=tuple(sorted(anchors)) if anchors is not None else (anchor,)
            k=(pid,anchor,anchors,scroll)
            if k in compiled_programs:return compiled_programs[k]
            plan=plans[pid];draws=plan['draws'];dual=plan['b_entry'] is not None
            active=dual or bool(functions[draws[0][0]]['points'])
            ap=symbols[plan['a_entry']]//2 if active else 0
            bp=symbols[plan['b_entry']]//2 if dual else 0
            assert ap<0x4000 and bp<0x8000,(ap,bp)
            ax=(draws[0][1]-anchor*8)&255 if active else 0
            bx=(draws[1][1]-anchor*8)&255 if dual else 0
            spi=plan['spi'];encoded=bytearray(b'\x01\0' if plan['direct_ko'] else b'')
            if spi is None:
                encoded+=struct.pack('<H',ap|(0x4000 if dual else 0))
                if active:encoded.append(ax)
                if dual:encoded+=struct.pack('<HB',bp,bx)
            else:
                assert spi['match'] in (-1,match),('Cross-opponent foreground plan',match,pid)
                pixels=bytes(v-256 if v>=256 else blue if not v else (1,114,255,183,23)[v-1] for v in spi['pixels'])
                shape,start=trim(pixels,blue);choices=[]
                for r,left in by_shape.get(shape,[]):
                    phase=r['phase']+left-start
                    delta=176-scroll if plan['spi_follows_scroll'] else 0
                    if all(24<=spi['x']-phase+(a-anchor)*8+delta<=151 for a in anchors):choices.append((abs(phase),phase,r))
                if not choices:return None
                _,phase,r=min(choices,key=lambda v:(v[0],v[1],v[2]['normal']))
                normal,tired=r['normal'],r['tired'];flags=(normal>>15)&3
                flags|=8 if normal!=tired else 0;flags|=16 if active else 0;flags|=32 if dual else 0
                flags|=64 if plan['spi_follows_scroll'] else 0
                encoded+=struct.pack('<HBB',0x8000|(normal&32767),flags,(spi['x']-phase-anchor*8)&255)
                if normal!=tired:encoded+=tired.to_bytes(3,'little')
                if active:encoded+=struct.pack('<HB',ap,ax)
                if dual:encoded+=struct.pack('<HB',bp,bx)
            compiled_programs[k]=bytes(encoded);source_programs[k]=plan
            return bytes(encoded)
        def signature(pid,anchor,fine):
            plan=plans[pid];points={}
            if plan['spi'] is not None:
                spi=plan['spi']
                for x,v in enumerate(spi['pixels']):
                    if v:points[spi['x']-8+x-anchor*8]=v
            for fid,left in plan['draws']:
                for x,c,lookup in functions[fid]['points']:
                    points[left+x-anchor*8]=256+c if lookup else (0,114,255,183,23).index(c)+1
            if plan['direct_ko']:
                mask=0x87 if fine in (1,7) else 0x33
                for bit in range(8):points[200+bit-anchor*8]=2 if mask>>bit&1 else 1
            return tuple(sorted(points.items()))
        bands=defaultdict(lambda:dict(rows=defaultdict(list),exceptions=defaultdict(dict),anchors=set(),permissions={}))
        filtered=0
        for base,anchor,fine,g in unpacked:
            guards=[q for q in g['guards'] if not q['key'] or bytes.fromhex(q['key'])[0]==match]
            if g['default'] is None and not guards:continue
            key=(*base,anchor if base in absolute else 255);band=bands[key];band['anchors'].add(anchor)
            primary=g['default'];empty=False
            if primary is None:
                primary=next((q['plan'] for q in guards if not q['key']),None);empty=primary is not None
            band['permissions'][fine,anchor]=0 if primary is None else 1 if empty else 2
            if primary is not None:band['rows'][fine].append((primary,anchor,empty))
            for q in guards:
                if not q['key']:continue
                fg=bytes.fromhex(q['key'])[1:];ek=(anchor,fg)
                assert fine not in band['exceptions'][ek] or band['exceptions'][ek][fine]==(q['plan'],anchor)
                band['exceptions'][ek][fine]=(q['plan'],anchor);filtered+=1
        # Shared primitives are accepted only when their actual normalized
        # painted pixels match; distinct right-edge clips never alias.
        for key,band in list(bands.items()):
            if key[-1]!=255:continue
            possible=all(any(encode(pid,anchor,band['anchors']) is not None for pid,anchor,e in choices)
                for choices in band['rows'].values())
            permissions={tuple(sorted((fine,value) for (fine,a),value in band['permissions'].items() if a==anchor))
                for anchor in band['anchors']}
            possible=possible and len(permissions)==1
            if possible:continue
            # A visually equal normalized row can still require a different
            # physical 64px window near a raster edge. Retain the origin when
            # no allocated phase works for every origin in this group.
            del bands[key]
            for anchor in sorted(band['anchors']):
                rows={fine:[v for v in choices if v[1]==anchor] for fine,choices in band['rows'].items()}
                bands[(*key[:-1],anchor)]=dict(rows={f:v for f,v in rows.items() if v},
                    exceptions={k:v for k,v in band['exceptions'].items() if k[0]==anchor},anchors={anchor})
        for key,band in bands.items():
            rows={}
            for fine,choices in band['rows'].items():
                sigs={signature(pid,anchor,fine) for pid,anchor,e in choices};assert len(sigs)==1,('Primary pixel alias',match,key,fine)
                eligible=[v for v in choices if encode(v[0],v[1],band['anchors']) is not None]
                assert eligible,('No legal primary pixel window',match,key,fine)
                ordinary=[v for v in eligible if not v[2]];candidates=ordinary or eligible
                chosen=min(candidates,key=lambda v:(len(encode(v[0],v[1],band['anchors'])),encode(v[0],v[1],band['anchors'])))
                rows[fine]=chosen
            band['rows']=rows
        fg_keys=sorted({fg for b in bands.values() for anchor,fg in b['exceptions']});assert len(fg_keys)<256
        fg_ids={v:i+1 for i,v in enumerate(fg_keys)}
        logical=bytearray(2*(classes+1));width_off=len(logical);logical+=tagged_widths
        dict_off=len(logical);logical+=bytes(2*(len(fg_keys)+1))
        for fg,idx in fg_ids.items():
            struct.pack_into('<H',logical,dict_off+idx*2,len(logical));logical+=bytes((len(fg),))+fg
        vectors={};exceptions={};roots=defaultdict(list);query_cases=[]
        for key,band in sorted(bands.items()):
            m,r,relative,clip,anchor_condition=key
            valid=sum(1<<f for f in band['rows']);empty=sum(1<<f for f,v in band['rows'].items() if v[2])
            vector=bytes((valid,empty))+b''.join(encode(*band['rows'][f][:2],anchors=band['anchors']) for f in range(8) if f in band['rows'])
            if not valid:vp=0
            elif valid==255 and not empty and vector[2:]==bytes(16):vp=32767
            else:
                if vector not in vectors:vectors[vector]=len(logical);logical+=vector
                vp=vectors[vector]
            ex=bytearray((len(band['exceptions']),));assert len(band['exceptions'])<256
            for (anchor,fg),rows in sorted(band['exceptions'].items()):
                mask=sum(1<<f for f in rows)
                programs=[encode(*rows[f],scroll=fg[0]) for f in range(8) if f in rows]
                assert all(v is not None for v in programs),('No legal exception pixel window',match,anchor,fg.hex())
                payload=b''.join(programs)
                assert len(payload)<256
                ex+=bytes((fg_ids[fg],anchor,mask,len(payload)))+payload
            if len(ex)==1:ep=0
            else:
                if bytes(ex) not in exceptions:exceptions[bytes(ex)]=len(logical);logical+=ex
                ep=exceptions[bytes(ex)]
            root=m or r;other=r if m else 0
            roots[root].append((other,relative,clip,anchor_condition,vp,ep))
        direct=0
        for root,entries in sorted(roots.items()):
            if len(entries)==1 and entries[0][:4]==(0,0,255,255) and not entries[0][5] and entries[0][4]:
                pointer=entries[0][4]|32768;direct+=1
            else:
                pointer=len(logical);assert len(entries)<256;logical.append(len(entries))
                for other,rel,clip,anchor,vp,ep in sorted(entries):
                    logical+=bytes((other,)) if other<255 else b'\xff'+struct.pack('<H',other)
                    flags=(1 if other else 0)|(2 if clip!=255 else 0)|(4 if anchor!=255 else 0)|(8 if ep else 0)
                    logical.append(flags)
                    if other:logical.append(rel&255)
                    if clip!=255:logical.append(clip&255)
                    if anchor!=255:logical.append(anchor)
                    logical+=struct.pack('<H',vp)
                    if ep:logical+=struct.pack('<H',ep)
            struct.pack_into('<H',logical,root*2,pointer)
        assert len(logical)<32767
        chunk_size=1<<a.chunk_shift;chunks=[bytes(logical[i:i+chunk_size]) for i in range(0,len(logical),chunk_size)]
        physical=bytearray(20+2*len(chunks));offsets=[];compressed=0
        for raw in chunks:
            coded=pack(raw)
            if len(coded)>=len(raw):offsets.append(len(physical)|32768);physical+=raw
            else:
                assert uncompress(coded,len(raw))==raw;offsets.append(len(physical));physical+=coded;compressed+=1
        assert len(physical)<32768
        struct.pack_into('<4sBB6HBB',physical,0,b'NR43',match,a.chunk_shift,classes,len(logical),len(chunks),20,dict_off,blank,len(fg_keys),0)
        for i,v in enumerate(offsets):struct.pack_into('<H',physical,20+i*2,v)
        path=out/f'lookup-{match:02}.bin';path.write_bytes(physical)
        (out/f'logical-{match:02}.bin').write_bytes(logical)
        cases.append(dict(match=match,logical_bytes=len(logical),packed_bytes=len(physical),free_before=case['free_bytes'],
            fits_total_free=len(physical)<=case['free_bytes'],background_templates=len(bands),unique_vectors=len(vectors),
            unique_exception_lists=len(exceptions),foreground_dictionary_keys=len(fg_keys),foreground_dictionary_bytes=sum(1+len(k) for k in fg_keys),
            filtered_foreground_guards=filtered,direct_roots=direct,blocks=len(chunks),compressed_blocks=compressed,
            sha256=hashlib.sha256(physical).hexdigest(),logical_sha256=hashlib.sha256(logical).hexdigest()))
        print('Packed native lookup',match,len(logical),'->',len(physical),'free',case['free_bytes'],flush=True)
    for path in (Path(__file__),ROOT/'tools/pose_codec.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,allocated=False,
        lookup_decoder_verified=False,live_OAM_provider_implemented=False,chunk_shift=a.chunk_shift,
        independently_decodable_blocks=True,source_frame_context_ids_in_keys=False,
        existing_drawing_entries_and_pixel_records_only=True,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
