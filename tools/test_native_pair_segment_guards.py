#!/usr/bin/env python3
"""Real-SPI paired Init: every packet segment versus all mutable regions."""
import argparse,hashlib,json,random,struct
from pathlib import Path
from pose_avr_test_cpu import load,run
from native_cache_spi import CacheSPI
ROOT=Path(__file__).resolve().parents[1]
R,S,W=0x640,0x680,0x800

def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    targets=[]
    for folder,stem in ((a.prepared,'rows'),(a.reference,'commands')):
        d=json.loads(bind(folder/'validation.json'));assert d['passed']
        for path,h in d['source_bindings'].items():bind(path,h)
        program,symbols=load(folder/(stem+'.elf'));bind(folder/(stem+'.elf'));flash=bind(folder/(stem+'.bin')).ljust(65536,b'\0');targets.append((program,symbols,flash))
    rng=random.Random(0x46910602);maximum=[0,0];digest=hashlib.sha256();counts={};packet_counts={}
    def call(target,index,memory,image,name,args):
        program,symbols,flash=target;mem=bytearray(memory);bus=CacheSPI(bytearray(image),mem);saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={}
        _,_,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=3000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        ds,de=(symbols[n]&65535 for n in ('__data_start','__bss_end'));allowed=set(range(0x20,0x60))|set(range(ds,de))|set(range(R,R+16))|set(range(S,S+42))|set(range(W,W+448))|set(range(0xf00,4352))
        assert set(writes)<=allowed and set(reads)<=allowed and not bus.stores
        use=[at for at in writes if at>=0xf00];maximum[index]=max(maximum[index],4352-min(use) if use else 0)
        assert bus.port&16 and bus.pending is None and mem[W:W+448]==memory[W:W+448]
        if name=='PO_NativeSourceCache_Init':assert mem[R:R+16]==memory[R:R+16]
        return final[24],bytes(mem[S:S+42]),tuple(bus.reads),mem
    for match in range(14):
        raw=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin');layout=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.json'));directory=31232+437;parts=raw[directory+6];packet_counts[match]=parts
        vectors=[('valid',raw,True)]
        for offset in (4,6,7):
            mutated=bytearray(raw);mutated[directory+offset]^=128;vectors.append(('directory-invalid',bytes(mutated),False))
        mutable=[r for r in layout['regions'] if r['name'] in ('native_expanded_sources','native_source_tags','native_expanded_sources_back','native_source_tags_back','command_front','command_back','native_foreground_rows')]
        # Name spelling varies in old layouts; use the independently stored
        # pair/SC57 coordinates for the complete seven mutable spans.
        pair=layout['native_source_pair'];sc=raw[31232:31262]
        spans=[(pair['pixels'][0],3168),(pair['tags'][0],288),(pair['pixels'][1],3168),(pair['tags'][1],288),(int.from_bytes(sc[17:20],'little'),1520),(int.from_bytes(sc[20:23],'little'),1520),(int.from_bytes(sc[23:26],'little'),448)]
        for part in range(parts):
            entry=directory+8+part*7;length=int.from_bytes(raw[entry+5:entry+7],'little')
            for lo,n in spans:
                for at in (lo,lo+n-1,max(0,lo-length+1)):
                    mutated=bytearray(raw);mutated[entry+2:entry+5]=at.to_bytes(3,'little');vectors.append(('mutable-alias',bytes(mutated),False))
            for what in ('bad-begin','zero-size','bank-cross','logical-overrun'):
                mutated=bytearray(raw)
                if what=='bad-begin':mutated[entry]^=1
                elif what=='zero-size':mutated[entry+5:entry+7]=bytes(2)
                elif what=='bank-cross':mutated[entry+2:entry+5]=(65535).to_bytes(3,'little')
                else:mutated[entry+5:entry+7]=(65535).to_bytes(2,'little')
                vectors.append((what,bytes(mutated),False))
            if part:
                mutated=bytearray(raw);mutated[entry+2:entry+5]=raw[directory+10:directory+13];vectors.append(('packet-physical-overlap',bytes(mutated),False))
        for owner in (0,1):
            templates=[]
            for index,target in enumerate(targets):
                program,symbols,flash=target;memory=bytearray(65536);memory[0x5d:0x5f]=(4351).to_bytes(2,'little');memory[0x22]=0xb5
                ds,de=(symbols[n]&65535 for n in ('__data_start','__data_end'));memory[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
                for name,value in (('po_epoch',77),('po_native_prepare_open',1),('po_native_source_front',owner)):memory[symbols[name]&65535]=value
                memory[S:S+42]=b'\xa5'*42;memory[W:W+448]=b'\xa5'*448
                result=call(target,index,memory,raw,'PO_NativeDirectRecords_Init',{24:R&255,25:R>>8,22:match});assert result[0];templates.append(bytes(result[3]))
            for label,image,expected in vectors:
                results=[]
                for index,target in enumerate(targets):
                    status,state,trace,_=call(target,index,templates[index],image,'PO_NativeSourceCache_Init',{24:S&255,25:S>>8,22:W&255,23:W>>8,20:R&255,21:R>>8})
                    assert bool(status)==expected,(match,owner,label,status)
                    if not status:assert state==b'\xa5'*42
                    results.append((status,state,trace))
                assert results[0]==results[1],(match,owner,label)
                counts[label]=counts.get(label,0)+1;digest.update(bytes((match,owner))+label.encode()+hashlib.sha256(image).digest()+bytes((results[0][0],))+results[0][1])
                digest.update(hashlib.sha256(b''.join(at.to_bytes(4,'little') for at in results[0][2])).digest())
        print('PASS packet guards',match,'segments',parts,'vectors',len(vectors)*2,flush=True)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR_kernel_SPI=True,independent_C_pair_result_and_trace_match=True,all14_both_owners=True,mutable_regions_per_segment=7,cases=sum(counts.values()),cases_by_kind=counts,packet_segments=packet_counts,maximum_stack_bytes=maximum,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS segmented pair Init',report['cases'],'cases',counts,flush=True)
if __name__=='__main__':main()
