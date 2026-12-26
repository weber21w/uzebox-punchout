#!/usr/bin/env python3
"""Pack new memo code around unchanged calibrated graphics; retain real checks."""
import hashlib,json,re,subprocess
from pathlib import Path
from build_native_row_memo_avr import variant as previous,FONT,EDGE,REFEREE
from audit_native_row_memo_fit import elf_sections
ROOT=Path(__file__).resolve().parents[1]

def split_begin(source):
    start=source.index('.macro mb_address offset\n');end=source.index('.endm',start)+len('.endm')
    source=source[:start]+''' .macro mb_address offset
 ldi r18,lo8(\\offset)
 ldi r19,hi8(\\offset)
 call .Lmb_address
.endm'''+source[end:]
    start=source.index('.macro mb_call target\n');end=source.index('.endm',start)+len('.endm')
    source=source[:start]+'''.macro mb_call target
 call \\target
.endm'''+source[end:]
    source=source.replace('.Lmb_io_format:\n ldi r24,1\n rjmp .Lmb_fail','.Lmb_io_format:\n ldi r24,1\n rjmp .Lmb_io_fail')
    source=source.replace('.Lmb_io_error:\n ldi r24,2\n rjmp .Lmb_fail','.Lmb_io_error:\n ldi r24,2\n rjmp .Lmb_io_fail')
    source=source.replace('.Lmb_io_window:\n ldi r24,3\n.Lmb_fail:', '''.Lmb_io_window:
 ldi r24,3
.Lmb_io_fail:
 call .Lmb_fail
 /* Discard the private IO call return, then unwind the original frame.
  * Inner window/provider calls have already returned. No ABI caller return
  * or saved register is removed here. */
 pop r0
 pop r0
 jmp .Lmb_return
.Lmb_fail:''')
    source+='''
.Lmb_address:
 movw r30,r2
 ld r22,Z
 ldd r23,Z+1
 ldd r24,Z+2
 ldd r25,Z+3
 add r22,r18
 adc r23,r19
 adc r24,r1
 adc r25,r1
 ret
'''
    source=source.replace('.section .text.PO_NativeRowMemo_Begin,','.section .native_memo_begin,')
    source=re.sub(r'^\.size PO_NativeRowMemo(?:Reference)?_Begin,.*\n','',source,flags=re.M)
    # Every cross-section edge is an absolute jump/call; relaxation may
    # shorten it only after final placement. No fallthrough crosses a gap.
    source=re.sub(r'(?m)^(\s*)rjmp ',r'\1jmp ',source)
    source=re.sub(r'(?m)^(\s*)rcall ',r'\1call ',source)
    for label in ('.Lmb_new_shadow','.Lmb_store_shadow'):
        source=source.replace(' breq '+label,' mb_require brne,'+label)
    old=' mb_address 0\n mb_local r20,1'
    assert source.count(old)==1
    source=source.replace(old,' jmp .Lmb_header\n.section .native_memo_header,"ax",@progbits\n.Lmb_header:\n'+old)
    old=' mb_local r24,6\n ldi r22,9'
    assert source.count(old)==1
    source=source.replace(old,' jmp .Lmb_sums\n.section .native_memo_sums,"ax",@progbits\n.Lmb_sums:\n'+old)
    for label,name,fallthrough in (('.Lmb_new_oam','oam',True),('.Lmb_new_shadow','new_shadow',True),('.Lmb_store_shadow','store_shadow',True),('.Lmb_sum','io',False)):
        old=label+':\n';assert source.count(old)==1
        source=source.replace(old,(' jmp '+label+'\n' if fallthrough else '')+'.section .native_memo_'+name+',"ax",@progbits\n'+old)
    return source

def split_load(source):
    source=source.replace('.text.PO_NativeRowMemo_Load','.native_memo_Load')
    source=re.sub(r'^\.size PO_NativeRowMemo(?:Reference)?_Load,.*\n','',source,flags=re.M)
    source=re.sub(r'(?m)^(\s*)rjmp ',r'\1jmp ',source)
    old=' mov r18,r12\n ldi r19,167'
    assert source.count(old)==1
    return source.replace(old,' jmp .Lml_decode\n.section .native_memo_decode,"ax",@progbits\n.Lml_decode:\n'+old)

def map_sections(path):
    result=[]
    for m in re.finditer(r'^(\.[a-zA-Z0-9_.]+)\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)(?:\s+load address 0x([0-9a-f]+))?\s*$',path.read_text(),re.M):
        name,at,n,lma=m.groups();at=int(at,16);n=int(n,16)
        if n and (name in ('.text','.data') or name.startswith('.native_')):
            result.append(dict(name=name,address=at,bytes=n,load_address=int(lma,16) if lma else at))
    return result

def place(fixed,chunks):
    spans=sorted((c['load_address'],c['load_address']+c['bytes']) for c in fixed)
    assert all(0<=lo<hi<=65536 for lo,hi in spans)
    assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),spans
    holes=[];at=0
    for lo,hi in spans:
        if at<lo:holes.append((at,lo))
        at=hi
    if at<65536:holes.append((at,65536))
    groups=sorted(chunks,key=lambda c:(-c['bytes'],c['name']))
    def search(index,holes,answer):
        if index==len(groups):return answer
        c=groups[index];options=[]
        for i,(lo,hi) in enumerate(holes):
            start=(lo+1)&~1
            if start+c['bytes']<=hi:options.append((hi-start-c['bytes'],i,start))
        for _,i,start in sorted(options):
            lo,hi=holes[i];next_holes=holes[:i]+holes[i+1:]
            if lo<start:next_holes.append((lo,start))
            if start+c['bytes']<hi:next_holes.append((start+c['bytes'],hi))
            result=search(index+1,sorted(next_holes),dict(answer,**{c['name']:start}))
            if result is not None:return result
        return None
    answer=search(0,holes,{})
    assert answer is not None,('No checked placement',holes,[(c['name'],c['bytes']) for c in groups])
    return answer

def packed_link(command,out,bind):
    probe=out/'packing-probe.map';probe_command=[c.replace(str(out/'rows.map'),str(probe)) for c in command]
    probe_command[-1]=str(out/'packing-probe.elf')
    attempted=[];last=subprocess.run(probe_command,capture_output=True,text=True)
    (out/'packing-probe.log').write_text(last.stdout+last.stderr)
    current=map_sections(probe)
    sizes={c['name']:c['bytes'] for c in current if c['name'].startswith('.native_memo_')}
    assert len(sizes)==13,len(sizes)
    for iteration in range(12):
        fixed=[dict(c) for c in current if not c['name'].startswith('.native_memo_')]
        # The standard AVR script puts initialized data immediately after text.
        text=next(c for c in fixed if c['name']=='.text')
        for c in fixed:
            if c['name']=='.data':c['load_address']=text['bytes']
        chunks=[dict(name=n,bytes=v) for n,v in sizes.items()]
        placements=place(fixed,chunks)
        args=command[:1]+['-Wl,--section-start='+n+'='+hex(at) for n,at in placements.items()]+command[1:]
        result=subprocess.run(args,capture_output=True,text=True)
        (out/f'packing-{iteration}.log').write_text(result.stdout+result.stderr)
        current=map_sections(out/'rows.map')
        attempted.append(dict(iteration=iteration,link_returncode=result.returncode,placements=placements,sections=current))
        for c in current:
            if c['name'] in sizes:sizes[c['name']]=max(sizes[c['name']],c['bytes'])
        if not result.returncode:break
    else:raise AssertionError('No valid target link after bounded relaxation/placement iterations')
    ranges=sorted((c['load_address'],c['load_address']+c['bytes'],c['name']) for c in current)
    assert all(0<=lo<hi<=65536 for lo,hi,name in ranges)
    assert all(a[1]<=b[0] for a,b in zip(ranges,ranges[1:])),ranges
    cc='gcc16' if '16.1' in subprocess.check_output([command[0],'--version'],text=True).splitlines()[0] else 'avr'
    reference=elf_sections(bind(ROOT/f'build/native-table-byte-{cc}-v102/rows.elf'))
    linked=elf_sections(bind(out/'rows.elf'))
    names=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
    for name in names:assert linked[name]==reference[name],name
    path=out/'packing.json';path.write_text(json.dumps(dict(passed=True,build_only=True,runtime_verified=False,ship_eligible=False,
        all_eight_calibrated_graphics_sections_exact=True,all_flash_ranges_nonoverlapping=True,allocated_flash_bytes=sum(c['bytes'] for c in current),attempts=attempted),indent=2)+'\n');bind(path)
    for p in out.glob('packing-*.log'):bind(p)
    bind(out/'rows.map');bind(probe)
    if (out/'packing-probe.elf').exists():(out/'packing-probe.elf').unlink()
    print('PACKED checked memo component',cc,'allocated',sum(c['bytes'] for c in current),'iterations',len(attempted),flush=True)

def variant(source):
    source=previous(source,call_prologues=True)
    old='    compiler=subprocess.check_output';assert source.count(old)==1
    source=source.replace(old,'''    from build_native_row_memo_packed import split_begin,split_load,packed_link
    begin=out/'NativeRowMemoBeginPacked.s';begin.write_text(split_begin(bind(ROOT/'src/NativeRowMemoBegin.s').decode()))
    load_source=out/'NativeRowMemoLoadPacked.s';load_source.write_text(split_load(bind(ROOT/'src/NativeRowMemoLoad.s').decode()))
    dirty=out/'NativeRowMemoDirtyPacked.s';dirty.write_text(bind(ROOT/'src/NativeRowMemoDirty.s').decode().replace('.text.PO_NativeRowMemo_','.native_memo_'))
    sources=[begin if p.name=='NativeRowMemoBegin.s' else load_source if p.name=='NativeRowMemoLoad.s' else dirty if p.name=='NativeRowMemoDirty.s' else p for p in sources]
    bind(ROOT/'tools/build_native_row_memo_packed.py');bind(ROOT/'tools/audit_native_row_memo_fit.py')
    compiler=subprocess.check_output''')
    start=source.index("    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-flto','-nostdlib'")
    end=source.index("    subprocess.run([tool('avr-objcopy')",start)
    call=source[start:end].strip();assert call.startswith('subprocess.run(') and call.endswith(',check=True)')
    command=call[len('subprocess.run('):-len(',check=True)')]
    source=source[:start]+'    link_command='+command+'\n    packed_link(link_command,out,bind)\n'+source[end:]
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE,REFEREE=REFEREE))
