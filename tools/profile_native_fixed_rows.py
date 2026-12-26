#!/usr/bin/env python3
"""Attribute actual AVR FG64 preparation clocks to linked function ranges."""
import argparse,bisect,collections,hashlib,json,struct,subprocess
from pathlib import Path
from avr_tools import tool
from capture_native_display import unpack,metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('executable','layouts','captures','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--match',type=int,default=11);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    elf=a.executable/'rows.elf';program,symbols=load(elf);bind(elf);flash=bind(a.executable/'rows.bin').ljust(65536,b'\0')
    ranges={}
    for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines():
        fields=line.split()
        if len(fields)==4 and fields[2] in ('t','T'):
            at,n=int(fields[0],16),int(fields[1],16)
            if n:ranges[at]=(at+n,fields[3])
    exports=[]
    for line in subprocess.check_output([tool('avr-nm'),'-n',str(elf)],text=True).splitlines():
        parts=line.split()
        if len(parts)==3 and parts[1]=='T':exports.append((int(parts[0],16),parts[2]))
    exported_starts=[at for at,name in exports]
    starts=sorted(ranges)
    def function(pc):
        i=bisect.bisect_right(starts,pc)-1
        if i<0:return '<unclassified>'
        at=starts[i];end,name=ranges[at]
        if pc<end:return name
        j=bisect.bisect_right(exported_starts,pc)-1
        return exports[j][1] if j>=0 and j+1<len(exports) and pc<exports[j+1][0] else '<unclassified>'
    capture=json.loads(bind(a.captures/'validation.json'))
    case=next(c for c in capture['cases'] if c['match']==a.match and c['profile']=='pressure')
    snapshot=unpack(a.captures/case['snapshot_file'])[0];bind(a.captures/case['snapshot_file']);m=metadata(snapshot)
    mem=bytearray(65536);mem[0x22]=0xb5;bus=CacheSPI(bytearray(bind(a.layouts/f'fight-{a.match:02}.bin')),mem)
    state,source,frame,oam,work=0x640,0x680,0x700,0x800,0x900
    mem[symbols['po_epoch']&65535]=77;mem[symbols['po_native_prepare_open']&65535]=1
    def call(name,args,profile=False):
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little');bins=collections.Counter();previous=None
        def hook(pc,c,r,m):
            nonlocal previous
            if previous is not None:bins[previous[1]]+=c-previous[0]
            previous=(c,function(pc))
        value,c,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=args,flash=flash,hardware_stack=True,
            io_read=bus.read,io_write=bus.write,instruction_hook=hook if profile else None,max_steps=1000000)
        if previous is not None:bins[previous[1]]+=c-previous[0]
        return value,c,bins
    assert call('PO_NativeForegroundFixed_Init',{24:state&255,25:state>>8,22:a.match})[0]
    mem[oam:oam+256]=snapshot[2048:2304]
    mem[source:source+8]=struct.pack('<H6B',oam,80,16 if m['control']&32 else 8,m['low_fe'],m['high_fe'],a.match,m['bottom_scroll'])
    value,c,bins=call('PO_NativeForegroundRows_Fill',{24:state&255,25:state>>8,22:source&255,23:source>>8,20:work&255,21:work>>8,18:324&255,19:324>>8,16:frame&255,17:frame>>8},True)
    assert value and sum(bins.values())==c and mem[frame+5]==1
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    rows=[dict(function=n,clocks=v,percent=100*v/c) for n,v in bins.most_common()]
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,match=a.match,snapshot=0,
        clocks=c,exclusive_function_clocks=rows,minimum_SPI_read_gap=bus.minimum_read_gap,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(rows,indent=2))

if __name__=='__main__':main()
