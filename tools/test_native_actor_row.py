#!/usr/bin/env python3
"""Compare executed C/ASM conversion with an independent coordinate oracle.

Includes the complete stored predictive-program catalog, actual Mac/referee
programs, all right-clip limits, scalar/flag/wrap boundaries, seeded fuzz and
partial program/view/output aliasing. No fresh ROM movement run is implied.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from native_row_predict import decode
from native_source_graph import metadata_graph
from pose_avr_test_cpu import load,run
from test_native_row_predict_avr import result_bytes

ROOT=Path(__file__).resolve().parents[1]
PROGRAM,VIEW,OUT=0x500,0x540,0x580


def expected(program,view,rid,fx,bridges):
    normal,tired,a,b,ax,bx,sx,flags=struct.unpack('<IIHH4B',program)
    blank,origin,scroll,is_tired=struct.unpack('<H3B',view)
    if not 0<blank<16384 or origin>32 or is_tired>1:return None
    x=fx;pa=pb=blank;px=qx=88
    if flags&32:
        if flags&~33:return None
        signed=lambda value:value-256 if value&128 else value
        if flags&1:
            left=origin*8+signed(sx)+184-scroll
            if not 16<=left<=143 or normal>=32768 or tired!=normal:return None
            rid=normal;x=left
        else:
            left=origin*8+signed(ax)+184-scroll
            if left<0 or left+bx>224 or bx>64 or not 16384<=b<32768 or fx<32 or sx>35:return None
            x=fx-16;pa=bridges[min(sx,3)];pb=b;px=left;qx=left if sx<3 else 2*(sx-3)
    else:
        if flags&224 or flags&4 and not flags&2 or flags&8 and flags&3!=3 or flags&16 and not flags&1:return None
        if not flags&1:
            if fx<32:return None
            x=fx-16
        else:
            x=(origin*8+sx)&255
            if flags&16:x+=176-scroll
            if not 24<=x<=151:return None
            rid=tired if is_tired else normal;x-=8
        if flags&2:
            px=((origin*8+ax)&255)+176-scroll
            if not 0<a<16384 or not 0<=px<=255:return None
            pa=a
        if flags&4:
            qx=((origin*8+bx)&255)+176-scroll
            if not 0<b<32768 or not 0<=qx<=255:return None
            pb=b
    if rid>=32768 or not 16<=x<=143:return None
    return struct.pack('<IHH3B',rid,pa,pb,x,px,qx)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('reference','prepared','output'):parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    rng=random.Random(0x4698101)

    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert expected is None or actual==expected,path
        assert bindings.get(str(path),actual)==actual,path
        bindings[str(path)]=actual;return raw

    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for path,h in v['source_bindings'].items():bind(path,h)
        return v

    ref_loc=json.loads(bind(ROOT/'build/native-referee-font-v76/locations.json'));bridges=ref_loc['bridge_words']
    solo_loc=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/locations.json'))

    class Target:
        def __init__(self,path,entry):
            self.report=report(path/'validation.json');self.entry=entry
            bind(path/'rows.elf');self.program,self.symbols=load(path/'rows.elf')
            self.flash=bind(path/'rows.bin').ljust(65536,b'\0');self.mem=bytearray(65536)
            self.mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
            start,end=(self.symbols[n]&65535 for n in ('__data_start','__data_end'))
            if end>start:self.mem[start:end]=self.flash[self.symbols['__data_load_start']:self.symbols['__data_load_end']]
            self.stack=self.maximum=0;self.stack_by_kind={};self.clocks_by_kind={}

        def check(self,program,view,rid,fx,want,kind,to,null):
            self.mem[0x4e0:0x5c0]=b'\xa5'*224
            self.mem[PROGRAM:PROGRAM+16]=program;self.mem[VIEW:VIEW+5]=view
            before=bytes(self.mem[0x4e0:0x5c0]);after=bytearray(before)
            if want is not None:after[to-0x4e0:to-0x4e0+11]=want
            args={24:PROGRAM&255,25:PROGRAM>>8,22:VIEW&255,23:VIEW>>8,
                18:rid&255,19:(rid>>8)&255,20:(rid>>16)&255,21:rid>>24,16:fx,14:to&255,15:to>>8}
            if null is not None:args[null]=args[null+1]=0
            registers={r:rng.randrange(256) for r in (*range(2,18),28,29)};registers.update(args);final={}
            _,clocks,_,writes,reads=run(self.program,self.symbols[self.entry],self.mem,0,0,0,0,
                registers=registers,registers_out=final,flash=self.flash,hardware_stack=True,max_steps=200000)
            ok=bool(final[24]);assert ok==(want is not None),(kind,program.hex(),view.hex(),rid,fx,self.entry,'status')
            assert bytes(self.mem[0x4e0:0x5c0])==bytes(after),(kind,program.hex(),view.hex(),rid,fx,self.entry,'bytes')
            assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29))
            assert self.mem[0x5d]|self.mem[0x5e]<<8==4351
            allowed=set(range(0x20,0x60))|set(range(0xf00,4352))|set(range(to,to+11))
            assert set(writes)<=allowed,(kind,self.entry,set(writes)-allowed)
            read_allowed=set(range(0x20,0x60))|set(range(0xf00,4352))|set(range(PROGRAM,PROGRAM+16))|set(range(VIEW,VIEW+5))
            assert set(reads)<=read_allowed,(kind,self.entry,set(reads)-read_allowed)
            stack=[at for at in writes if at>=0xf00];used=4352-min(stack) if stack else 0
            self.stack=max(self.stack,used);self.maximum=max(self.maximum,clocks)
            self.stack_by_kind[kind]=max(self.stack_by_kind.get(kind,0),used)
            self.clocks_by_kind[kind]=max(self.clocks_by_kind.get(kind,0),clocks)

    targets=[Target(a.reference,'PO_NativeReferee_Row'),Target(a.prepared,'PO_NativeActor_Row')]
    count=accepted=rejected=0;kinds={};flag_values=set();alias_count=0
    def check(program,origin=11,scroll=176,is_tired=0,rid=1,fx=88,blank=1,kind='case',to=OUT,null=None):
        nonlocal count,accepted,rejected
        view=struct.pack('<H3B',blank,origin,scroll,is_tired)
        want=expected(program,view,rid,fx,bridges) if null is None else None
        for t in targets:t.check(program,view,rid,fx,want,kind,to,null)
        count+=1;accepted+=want is not None;rejected+=want is None;kinds[kind]=kinds.get(kind,0)+1
        flag_values.add(program[15])
        if count%8192==0:print('PASS actor conversion',count,'cases',flush=True)

    # Walk every current NR52 payload, independent of recorded gameplay.
    programs=set();stored_rows=0
    for match in range(14):
        folder=ROOT/'build/native-referee-ready-allocated-v75'
        image=bind(folder/f'fight-{match:02}.bin');layout=json.loads(bind(folder/f'fight-{match:02}.json'))
        stream=b''.join(image[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments'])
        for at,size,n in metadata_graph(stream)['programs']:
            for row in decode(stream[20+at:20+at+size],n):
                wire=bytearray(result_bytes(row));stored_rows+=1
                if wire[15]&2:wire[12]=(wire[12]+8)&255
                if wire[15]&4:wire[13]=(wire[13]+8)&255
                programs.add(bytes(wire))
    for program in sorted(programs):
        for tired in (0,1):
            for origin,scroll in ((11,176),(32,255)):
                check(program,origin,scroll,tired,kind='all-resident-programs')
    choices=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/choices.json'))
    for c in choices:
        program=struct.pack('<IIHH4B',0,0,solo_loc['bridge_word'] if c['dual'] else c['pc'],c['pc'] if c['dual'] else 0,
            (c['x']+8)&255,(c['x']+8)&255 if c['dual'] else 0,0,6 if c['dual'] else 2)
        for tired in (0,1):check(program,is_tired=tired,kind='all-Mac-programs')
    refs=json.loads(bind(ROOT/'build/native-referee-font-v76/choices.json'))
    models={(c['class_id'],c['fine']):c for c in json.loads(bind(ROOT/'build/native-referee-representation-audit-v74/models.json'))}
    for match in range(14):
        layout=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.json'))
        sources={(c['class_id'],c['fine']):c for c in layout['referee_sources']['rows']}
        for c in refs:
            if c['spi']:
                source=sources[c['class_id'],c['fine']]
                program=struct.pack('<IIHH4B',source['record'],source['record'],0,0,0,0,source['x']&255,33);origin=16
            else:
                program=struct.pack('<IIHH4B',0,0,0,c['value'],c['x']&255,c['span'],0,32);origin=0
            for tired in (0,1):check(program,origin,is_tired=tired,kind='all-referee-match-programs')
    for c in refs:
        if c['spi']:continue
        model=models[c['class_id'],c['fine']]
        for limit in range(65):
            span=min(c['span'],limit);skipped=sum(x-model['left']>=span for x,_ in model['points'])
            program=struct.pack('<IIHH4B',0,0,0,c['value']+skipped,c['x']&255,span,skipped,32)
            check(program,origin=0,kind='all-referee-right-clips')
    # All flags, viewport endpoints, every wrapped-coordinate byte, both
    # color states, malformed scalar ranges and ignored unused fields.
    for flags in range(256):
        program=struct.pack('<IIHH4B',1,2,1,16384,0,8,80,flags)
        for origin in (0,7,16,32,33):
            for scroll in (0,176,255):
                for tired in (0,1,2):check(program,origin,scroll,tired,kind='all-flags')
    for offset in range(256):
        for origin in (0,7,16,31,32):
            for scroll in (0,176,255):
                for flags in (2,17,23):
                    program=struct.pack('<IIHH4B',0,32767,1,32767,offset,(offset+7)&255,offset,flags)
                    check(program,origin,scroll,offset&1,kind='all-coordinate-bytes')
    flags_list=(0,1,2,3,6,7,11,15,17,19,23,27,31,32,33)
    for fx in range(256):
        for flags in flags_list:
            check(struct.pack('<IIHH4B',1,1,1,16384,0,0,80,flags),origin=0,fx=fx,kind='all-fallback-X')
    for value in (0,1,16383,16384,32767,32768,65535,65536,0xffffffff):
        for flags in flags_list:
            for blank in (0,1,16383,16384,65535):
                check(struct.pack('<IIHH4B',value,value,value&65535,value&65535,0,0,80,flags),rid=value,blank=blank,kind='ID-PC-blank-boundaries')
    for trial in range(8192):
        flags=rng.choice((*flags_list,rng.randrange(256)))
        rid=rng.choice((rng.randrange(32768),rng.getrandbits(32),0,32767,32768))
        normal=rng.choice((rid,rng.getrandbits(32)));tired=rng.choice((normal,rng.randrange(32768)))
        program=struct.pack('<IIHH4B',normal,tired,rng.randrange(16385),rng.randrange(32769),rng.randrange(256),rng.randrange(256),rng.randrange(256),flags)
        check(program,rng.choice((rng.randrange(33),33,255)),rng.randrange(256),rng.randrange(3),rid,
            rng.randrange(256),rng.choice((1,rng.randrange(16384),16384)),kind='seeded-fuzz')
    directed=[bytes(16),struct.pack('<IIHH4B',1,2,1,16384,0,0,80,7),
        struct.pack('<IIHH4B',0,0,0,19200,9,16,0,32),struct.pack('<IIHH4B',1,1,0,0,0,0,0,33),
        struct.pack('<IIHH4B',0,0,0,19200,9,16,3,32),bytes([255])*16]
    for program in directed:
        for to in (*range(PROGRAM-10,PROGRAM+17),*range(VIEW-10,VIEW+6)):
            check(program,origin=0,kind='input-output-alias',to=to);alias_count+=1
        for null in (24,22,14):check(program,origin=0,kind='null-pointer',null=null)
    for path in (Path(__file__),ROOT/'tools/native_source_graph.py',ROOT/'tools/native_row_predict.py',
        ROOT/'tools/test_native_row_predict_avr.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    value=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=targets[1].report['compiler'],seed=0x4698101,cases=count,accepted=accepted,rejected=rejected,
        cases_by_kind=kinds,all_flag_values=sorted(flag_values),resident_rows_enumerated=stored_rows,
        unique_resident_programs=len(programs),input_output_alias_cases=alias_count,
        actual_C_and_ASM_AVR=True,independent_coordinate_oracle=True,ABI_input_output_and_stack_guards=True,
        failure_output_unchanged=True,no_SPI_or_static_writes=True,
        maximum_component_stack_bytes=targets[1].stack,reference_component_stack_bytes=targets[0].stack,
        maximum_call_clocks=targets[1].maximum,reference_maximum_call_clocks=targets[0].maximum,
        stack_by_kind=targets[1].stack_by_kind,clocks_by_kind=targets[1].clocks_by_kind,
        original_ROM_movement_coverage_added=False,field469_verified=False,whole_bout_pacing_verified=False,
        source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(value,indent=2)+'\n')
    print('PASS actor conversion',count,'cases',accepted,'accepted',rejected,'rejected',flush=True)


if __name__=='__main__':main()
