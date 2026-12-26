#!/usr/bin/env python3
"""Record actual rejected target links, never bypassing overlap checks."""
import argparse,hashlib,json,os,re,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def elf_sections(raw):
    assert raw[:6]==b'\x7fELF\x01\x01'
    offset=struct.unpack_from('<I',raw,32)[0];stride,count,names=struct.unpack_from('<HHH',raw,46)
    headers=[struct.unpack_from('<10I',raw,offset+i*stride) for i in range(count)]
    ns=headers[names];strings=raw[ns[4]:ns[4]+ns[5]];result={}
    for h in headers:
        name=strings[h[0]:].split(b'\0',1)[0].decode()
        result[name]=(h[3],raw[h[4]:h[4]+h[5]])
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',choices=('avr','gcc16'),required=True);p.add_argument('--call-prologues',action='store_true');a=p.parse_args()
    stem='native-row-memo-renderer-'+('prologues-' if a.call_prologues else '')+a.compiler+'-v105';out=ROOT/'build'/stem;out.mkdir(exist_ok=True)
    audit=out/'fit-audit.json';audit.write_text('{"passed":false,"runtime_verified":false,"ship_eligible":false}\n')
    bindings={}
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert bindings.get(str(path),h)==h,path;bindings[str(path)]=h;return raw
    env=dict(os.environ);env['AVR_BIN']=str(Path.home()/('toolchains/avr-gcc-16.1.0-x64-linux/bin' if a.compiler=='gcc16' else 'toolchains/avr-gcc-7.3/bin'))
    command=[sys.executable,str(ROOT/'tools/build_native_row_memo_avr.py'),'--output',str(out)]
    if a.call_prologues:command.append('--call-prologues')
    result=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,text=True)
    log=out/'fit-link.log';log.write_text(result.stdout+result.stderr);bind(log)
    assert result.returncode!=0 and 'overlaps section .text' in result.stderr and 'collect2: error:' in result.stderr
    assert not (out/'rows.elf').exists() and not (out/'rows.bin').exists()
    sections=[];text=bind(out/'rows.map').decode()
    for m in re.finditer(r'^(\.[a-zA-Z0-9_.]+)\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)(?:\s+load address 0x([0-9a-f]+))?\s*$',text,re.M):
        name,at,n,lma=m.groups();at=int(at,16);n=int(n,16)
        if n and (at<65536 or (name=='.data' and lma)) and (name in ('.text','.data') or name.startswith('.native_')):
            sections.append(dict(name=name,address=at,bytes=n,load_address=int(lma,16) if lma else at))
    assert len(sections)==15
    original=elf_sections(bind(ROOT/f'build/native-table-byte-{a.compiler}-v102/rows.elf'))
    fonts=('.native_solo_font','.native_solo_map','.native_solo_bridge','.native_edge_font','.native_edge_map','.native_referee_font','.native_referee_map','.native_referee_bridge')
    observed={}
    for obj in sorted(out.glob('*.o')):
        object_bytes=bind(obj)
        for name,(at,raw) in elf_sections(object_bytes).items():
            if name in fonts and raw:
                # Font instruction operands have unresolved relocations in
                # objects. Compare the entire object, including relocations,
                # with the verified input object rather than linked bytes.
                assert object_bytes==bind(ROOT/f'build/native-table-byte-{a.compiler}-v102'/obj.name),obj
                assert name not in observed;observed[name]=raw
    for name in fonts:
        assert len(observed[name])==len(original[name][1]),name
        assert next(c['address'] for c in sections if c['name']==name)==original[name][0],name
    for pattern in ('*.c','*.h','*.s','*.inc'):
        for path in out.glob(pattern):bind(path)
    # All sources in the verified parent remain bound by the aggregate. The
    # new generated row/runner and shared protocol/ASM inputs are explicit.
    for name in ('NativeFightRowMemo.h','NativeRowMemoBegin.s','NativeRowMemoLoad.s','NativeRowMemoDirty.s','NativeRowMemoProtocolReference.c','NativeRowMemoProtocol.h','NativeRowMemo.h'):
        bind(ROOT/'src'/name)
    for name in ('build_native_row_memo_avr.py','generate_native_row_memo_runner.py','audit_native_row_memo_fit.py'):bind(ROOT/'tools'/name)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    loaded=sum(c['bytes'] for c in sections)
    report=dict(passed=True,audit_only=True,expected_fit_rejection_verified=True,integrated_renderer_linked=False,runtime_verified=False,ship_eligible=False,
        compiler=a.compiler,call_prologues=a.call_prologues,link_returncode=result.returncode,allocated_flash_bytes=loaded,excess_over_64KiB=max(0,loaded-65536),
        main_text_bytes=next(c['bytes'] for c in sections if c['name']=='.text'),
        all_eight_calibrated_graphics_input_objects_and_addresses_unchanged=True,sections=sections,source_bindings=bindings)
    audit.write_text(json.dumps(report,indent=2)+'\n');print('CONFIRMED rejected link',a.compiler,'call-prologues',a.call_prologues,'loaded',loaded,'excess',report['excess_over_64KiB'],flush=True)
if __name__=='__main__':main()
