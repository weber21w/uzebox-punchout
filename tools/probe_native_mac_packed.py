#!/usr/bin/env python3
"""Build an isolated packed-RAM host diagnostic from the native Mac sources.

No release sources or cartridge are overwritten. Missing non-gameplay RAM uses
an explicit write sink; the only new retained queue flag is $0410, aliased to
unused native byte $62. Replay comparisons must exclude that physical alias.
"""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
from avr_tools import host_compiler
from test_live_fight_graphics_bridge import write_stubs
ROOT=Path(__file__).resolve().parents[1]
NATIVE=('MacSequence','Input','NativeContact','NativeRewards','NativeFight','NativeOpponent','NativeCrowd')

def references(code,names):
    pattern=re.compile(r'(?<![\w])('+ '|'.join(re.escape(n) for n in names) +r')\[')
    def replace(text):
        out=[];at=0
        while match:=pattern.search(text,at):
            out.append(text[at:match.start()]);start=match.end();depth=1;end=start
            while depth:
                if text[end]=='[':depth+=1
                elif text[end]==']':depth-=1
                end+=1
            inside=replace(text[start:end-1])
            out.append(f'(*PO_PackedRef({match[1]},(u16)({inside})))');at=end
        out.append(text[at:]);return ''.join(out)
    return replace(code)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--harness',type=Path,default=ROOT/'build/mac-motion-native-pattern-roster-v24')
    p.add_argument('--output',type=Path,default=ROOT/'build/native-mac-packed-probe')
    p.add_argument('--native-data',type=Path,help='Read native scripts from sparse per-bout fixtures and check every byte against the ROM')
    p.add_argument('--cflag',action='append',default=[]);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);write_stubs(out)
    storage=(ROOT/'src/PlayableStorage.h').read_text()
    storage+='''
/* Constant addresses fold to direct accesses; missing RAM is never retained. */
extern u8 po_packed_discarded;
static inline u8 *PO_PackedRef(u8 *ram,u16 address){
    u16 index=PO_PackedIndex(address);
    if(index<PO_PACKED_BYTES)return ram+index;
    po_packed_discarded=0;return &po_packed_discarded;
}
'''
    (out/'PlayableStorage.h').write_text(storage)
    for h in (ROOT/'src').glob('PunchOut*.h'):
        code=h.read_text().replace('u8 ram[PO_RAM_SIZE];','u8 ram[PO_PACKED_BYTES];')
        (out/h.name).write_text(code)
    for inc in (ROOT/'src').glob('PunchOut*.inc'):
        (out/inc.name).write_text('#include "PlayableStorage.h"\n'+references(inc.read_text(),('po->ram','ram','r')))
    files=[]
    for source in (ROOT/'src').glob('PunchOut*.c'):
        native=source.stem in {'PunchOut'+v for v in NATIVE}
        if not native and any(n in source.name for n in ('Native','MacSequence','Input','RenderStub','Progress')):continue
        names=('po->ram','ram','r') if native or source.name=='PunchOutCore.c' else ('po->ram','ram')
        code=references(source.read_text(),names)
        code=code.replace('memset(po->ram, 0, PO_RAM_SIZE)','memset(po->ram, 0, PO_PACKED_BYTES)')
        target=out/('Core.c' if source.name=='PunchOutCore.c' else source.name)
        target.write_text('#include "PlayableStorage.h"\n'+code)
        if source.name!='PunchOutCore.c':files.append(target)
    replay=(a.harness/'replay.c').read_text().replace('#include "Core.c"','#include "Core.c"\nu8 po_packed_discarded;')
    assert 'PO_GameplayRam_SetClock(c.ram' in replay, 'Use a harness with native elapsed-clock initialization'
    data_binding=None
    if a.native_data:
        folder=a.native_data.resolve();manifest=json.loads((folder/'manifest.json').read_text())
        for match in manifest['matches']:
            assert hashlib.sha256((folder/f'm{match["match"]:02}.bin').read_bytes()).hexdigest()==match['sha256']
        data_binding=dict(folder=str(folder),manifest_sha256=hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest())
        start=replay.index('u8 PO_MacMotionRead(');end=replay.index('\n}',start)+2
        replay=replay[:start]+'''static unsigned char native_data[131072];static unsigned native_size;
u8 PO_MacMotionRead(void *context,u8 bank,u16 address){
 (void)context;unsigned v=address;
 if(address>=0xA000 && address<0xC000)v+=0x4000;
 else if(bank==11 && address>=0x9800 && address<0xA000)v+=0x2800;
 else if(bank==7 && address>=0x8000 && address<0xA000)v+=0x2000;
 else if(bank>=6 || address<0x8000 || address>=0xA000){fprintf(stderr,"Invalid sparse read %u:%04x\\n",bank,address);exit(20);}
 unsigned index=(v>>8)-0x80;
 unsigned page=native_data[index*2]|((unsigned)native_data[index*2+1]<<8);
 unsigned physical=page*256+(v&255);
 if(page>=512 || physical>=native_size){fprintf(stderr,"Unmapped native read %u:%04x\\n",bank,address);exit(21);}
 unsigned expected=movement_prg[address>=0xA000?13*8192+address-0xA000:(bank&15)*8192+address-0x8000];
 if(native_data[physical]!=expected){fprintf(stderr,"Sparse byte mismatch %u:%04x\\n",bank,address);exit(22);}
 return native_data[physical];
}'''+replay[end:]
        marker=' unsigned char e[2048];';assert replay.count(marker)==1
        replay=replay.replace(marker,' char native_name[4096];snprintf(native_name,sizeof(native_name),'+
            json.dumps(str(folder/'m%02d.bin'))+',atoi(argv[1]));\n'+
            ' FILE *native_file=fopen(native_name,"rb");if(!native_file)return 23;\n'+
            ' native_size=fread(native_data,1,sizeof(native_data),native_file);fclose(native_file);\n'+marker)
        # PO_Init also starts Joe. The cartridge starts the selected bout only
        # after loading that bout's resident image. Preserve its zero/RNG init
        # without attempting a Joe profile read through a different bout map.
        replay=replay.replace('PO_Init(&c);','memset(&c,0,sizeof(c));c.rng=0x5D;')
        a.cflag.append('-DPO_MAC_SEQUENCE_SPI=1')
    replay=replay.replace('fwrite(c.ram,1,2048,stdout);','u8 expanded[2048];for(u16 address=0;address<2048;++address)expanded[address]=PO_RamRead8(&c,address);fwrite(expanded,1,2048,stdout);')
    replay=replay.replace('fwrite(expanded,1,2048,stdout);',
        'fwrite(expanded,1,2048,stdout);if(argc>3){u8 display[7]={PO_NATIVE_MAC_POSE(&c),PO_NATIVE_MAC_PATCH(&c),PO_NATIVE_MAC_SCROLL(&c),c.clock_min,c.clock_sec,PO_NATIVE_MAC_GETUP(&c),PO_NATIVE_MAC_REFEREE(&c)};fwrite(display,1,argv[3][0]==\'c\'?7:argv[3][0]==\'e\'?5:3,stdout);}')
    assert 'expanded[2048]' in replay
    (out/'replay.c').write_text(replay)
    flags=['-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-DPO_ROM_MAC_MOTION=1','-I'+str(out),*a.cflag]
    # Inject suppression into CURRENT source. Copying an old harness shadow
    # silently restores its former gameplay wrapper after a source change.
    contact=(ROOT/'src/PunchOutMacContact.inc').read_text()
    marker='    u8 *r=po->ram;';assert contact.count(marker)==1
    contact=contact.replace(marker,marker+'''
#if STATE_FUZZ_INVINCIBLE
    if(r[0x98]&128){r[0x98]=r[0xBD]=2;r[0xB4]=r[0xB5]=0;}
#endif
''',1)
    (out/'PunchOutMacContact.inc').write_text('#include "PlayableStorage.h"\n'+references(contact,('po->ram','ram','r')))
    for god in (0,1):
        exe=out/('invincible.exe' if god else 'mortal.exe')
        subprocess.run([host_compiler(),*flags,f'-DSTATE_FUZZ_INVINCIBLE={god}',*map(str,files),str(out/'replay.c'),'-o',str(exe)],check=True)
    report=dict(diagnostic_only=True,runtime_integrated=False,packed_bytes=816,extra_cflags=a.cflag,
        sparse_native_data=data_binding,
        harness=str(a.harness.resolve()),
        harness_sha256=hashlib.sha256((a.harness/'replay.c').read_bytes()).hexdigest(),
        queue_alias=dict(native_address=0x410,unused_native_byte=0x62),
        sources_sha256=hashlib.sha256(b''.join(p.read_bytes() for p in sorted(out.glob('*')) if p.suffix in ('.c','.h','.inc'))).hexdigest(),
        executables_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*.exe')})
    (out/'build.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
