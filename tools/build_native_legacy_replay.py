#!/usr/bin/env python3
"""Run the native packed core with the linked candidate's legacy SPI tables.

Uses the same linker aliases/virtual addresses as the byte-identical AVR audit.
Each legacy read is bounds checked through a compact resident directory. Native
ROM reads retain the separate proven sparse-data verifier from the harness.
This is a host integration probe, not a playable cartridge or an SPI timing test.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from avr_tools import host_compiler
from test_live_fight_graphics_bridge import write_stubs

ROOT=Path(__file__).resolve().parents[1]

READER=r'''
static u8 legacy_tables[16384];static unsigned legacy_size;
static unsigned long long legacy_reads;static u8 legacy_seen[4096];
static void legacy_load(unsigned match){
 char name[4096];snprintf(name,sizeof(name),LEGACY_TABLE_PATH,match);
 FILE *f=fopen(name,"rb");if(!f)exit(40);
 legacy_size=fread(legacy_tables,1,sizeof(legacy_tables),f);fclose(f);
 if(legacy_size<6 || legacy_size==sizeof(legacy_tables))exit(41);
}
u8 PO_TableByte(const void *pointer){
 unsigned address=(u16)(uintptr_t)pointer;
 if(address>=0x8000){fprintf(stderr,"Invalid legacy table address %04x\n",address);exit(42);}
 for(unsigned at=0;at+6<=legacy_size;at+=6){
  unsigned lo=legacy_tables[at]|((unsigned)legacy_tables[at+1]<<8);
  unsigned hi=legacy_tables[at+2]|((unsigned)legacy_tables[at+3]<<8);
  unsigned page=legacy_tables[at+4]|((unsigned)legacy_tables[at+5]<<8);
  if(!hi)break;
  if(lo<=address && address<hi){
   unsigned physical=page*8+address-lo;
   if(physical>=legacy_size)exit(43);
   ++legacy_reads;legacy_seen[address>>3]|=1<<(address&7);
   return legacy_tables[physical];
  }
 }
 fprintf(stderr,"Unmapped legacy table address %04x\n",address);exit(44);
}
u16 PO_TableWord(const void *p){uintptr_t a=(uintptr_t)p;return PO_TableByte(p)|((u16)PO_TableByte((const void *)(a+1))<<8);}
void *PO_TableCopy(void *to,const void *from,u16 size){u8 *p=to;uintptr_t a=(uintptr_t)from;while(size--)*p++=PO_TableByte((const void *)a++);return to;}
void PO_TableReset(void){}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trace',type=Path,required=True)
    p.add_argument('--tables',type=Path,required=True)
    p.add_argument('--native-harness',type=Path,required=True)
    p.add_argument('--initializers',type=Path,required=True,help='Native entry packets; the cartridge does not call the discarded PO_StartMatch initializer')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    bindings={}
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(read(a.tables/'validation.json'));assert manifest['passed'] and manifest['executable_byte_identical']
    assert manifest['source_bindings'][str((a.trace/'Playable.elf').resolve())]==hashlib.sha256(read(a.trace/'Playable.elf')).hexdigest()
    for case in manifest['cases']:
        assert hashlib.sha256(read(a.tables/f'tables-{case["match"]:02}.bin')).hexdigest()==case['sha256']
    aliases=json.loads(read(a.trace/'table-aliases.json'))
    initializers=json.loads(read(a.initializers/'validation.json'));assert initializers['passed']
    for case in initializers['cases']:
        assert hashlib.sha256(read(a.initializers/f'init-{case["match"]:02}.bin')).hexdigest()==case['sha256']
    include=out/'host-include'
    if not include.exists():write_stubs(include)
    for path in a.trace.glob('*.h'):(out/path.name).write_bytes(read(path))
    for path in a.trace.glob('*.inc'):(out/path.name).write_bytes(read(path))
    units=[]
    for path in a.trace.glob('*.c'):
        if path.name in ('Playable.c','PlayableStorage.c','NativeBudgetHooks.c','replay.c'):continue
        if path.name in ('PlayableAudio.c','TripletMovieSd.c','TripletPose.c','TripletPublish.c','uzeboxCore.c','uzeboxVideoEngine.c'):continue
        (out/path.name).write_bytes(read(path))
        if path.name!='Core.c':units.append(out/path.name)
    replay=read(a.native_harness/'replay.c').decode()
    marker='static PunchOutCore c;static PunchOutRenderState f;'
    assert replay.count(marker)==1
    replay=replay.replace(marker,'#include <stddef.h>\n#define LEGACY_TABLE_PATH '+json.dumps(str(a.tables.resolve()/'tables-%02u.bin'))+'\n'+READER+'\n'+marker)
    marker=' memset(&c,0,sizeof(c));c.rng=0x5D;PO_StartMatch(&c,atoi(argv[1]));'
    assert replay.count(marker)==1
    init_path=json.dumps(str(a.initializers.resolve()/'init-%02u.bin'))
    replay=replay.replace(marker,''' char init_name[4096];snprintf(init_name,sizeof(init_name),'''+init_path+''',(unsigned)atoi(argv[1]));
 FILE *init_file=fopen(init_name,"rb");assert(init_file);u8 init_packet[4096];
 unsigned init_size=fread(init_packet,1,sizeof(init_packet),init_file);fclose(init_file);
 unsigned avr_size=sizeof(c)-sizeof(void*)+2;
 u8 init_core[4096]={0};assert(avr_size=='''+str(initializers['core_bytes'])+''');
 for(unsigned at=0;at+3<=init_size;){
  unsigned offset=init_packet[at]|((unsigned)init_packet[at+1]<<8),count=init_packet[at+2];at+=3;
  if(offset==65535)break;
  assert(count && offset+count<=avr_size && at+count<=init_size);
  memcpy(init_core+offset,init_packet+at,count);at+=count;
 }
 unsigned pointer=offsetof(PunchOutCore,bank0_framecmd_vm)+offsetof(PO_FrameCommandVM,stream);
 assert(!init_core[pointer] && !init_core[pointer+1]);
 memset(&c,0,sizeof(c));memcpy(&c,init_core,pointer);
 memcpy((u8*)&c+pointer+sizeof(void*),init_core+pointer+2,avr_size-pointer-2);
''')
    marker=' unsigned char e[2048];';assert replay.count(marker)==1
    replay=replay.replace(marker,' legacy_load((unsigned)atoi(argv[1]));\n'+marker)
    marker='return 0;\n}'
    assert replay.count(marker)==1
    replay=replay.replace(marker,'''unsigned unique=0;for(unsigned i=0;i<sizeof(legacy_seen);++i){u8 b=legacy_seen[i];while(b){unique+=b&1;b>>=1;}}
 fprintf(stderr,"legacy_reads=%llu unique=%u\\n",legacy_reads,unique);
 '''+marker)
    (out/'replay.c').write_text(replay)
    flags=['-std=c99','-O2','-no-pie','-fno-pie','-ffunction-sections','-fdata-sections','-Wl,--gc-sections',
        '-fpack-struct=1','-fsigned-char','-Wno-pointer-to-int-cast',
        '-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1',
        '-DPO_ROM_MAC_MOTION=1','-DPO_ROM_OPP_PATTERN=1','-DPO_MAC_SEQUENCE_TRACE=0',
        '-DPO_MAC_SEQUENCE_SPI=1','-I'+str(include),'-I'+str(out)]
    for invincible in (0,1):
        executable=out/('invincible.exe' if invincible else 'mortal.exe')
        command=[host_compiler(),*flags,f'-DSTATE_FUZZ_INVINCIBLE={invincible}',
            *['-Wl,--defsym='+alias+'='+str(item['address']) for alias,item in aliases.items()],
            *map(str,units),str(out/'replay.c'),'-o',str(executable)]
        with (out/f'compile-{invincible}.log').open('w') as log:
            result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode:raise RuntimeError((out/f'compile-{invincible}.log').read_text()[-5000:])
    read(Path(__file__))
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(diagnostic_only=True,runtime_integrated=False,spi_timing_verified=False,
        packed_bytes=816,legacy_tables_relocated=True,strict_legacy_read_bounds=True,
        source_bindings=bindings,executables_sha256={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ('mortal.exe','invincible.exe')})
    (out/'build.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Built strict compact-legacy-table native replay probes')


if __name__=='__main__':main()
