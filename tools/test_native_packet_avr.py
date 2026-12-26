#!/usr/bin/env python3
"""Round-trip every TR47 record through C and real kernel SPI assembly on AVR."""
import argparse,ctypes as C,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import host_compiler,tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
from pack_native_packet_rows import restore
R=Path(__file__).resolve().parents[1]


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--packed',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--lto',action='store_true');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);out=a.output.resolve();bindings={}
 (out/'validation.json').write_text('{"passed":false}\n')
 def bind(path):
  path=Path(path);raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
 manifest=json.loads(bind(a.packed/'validation.json'));assert manifest['passed'] and manifest['format']=='TR47'
 for path,h in manifest['source_bindings'].items():assert hashlib.sha256(bind(path)).hexdigest()==h
 stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
 shim=out/'packet.c';shim.write_text('''#include <string.h>
#include "PunchOutNativePacket.h"
#ifndef __AVR__
u8 image[65536],fail_read;u16 image_size;
static u8 provider(void *context,u16 at,u8 *to,u8 n){
 (void)context;if(fail_read || at>image_size || n>image_size-at)return 0;
 memcpy(to,image+at,n);return 1;
}
#else
#include <spiram.h>
volatile u8 po_epoch;
static u8 provider(void *context,u16 at,u8 *to,u8 n){
 u16 size=*(u16 *)context;if(at>size || n>size-at)return 0;
 __asm__ __volatile__("":::"memory");u8 epoch=po_epoch;
 SpiRamReadInto(1,at,to,n);
 __asm__ __volatile__("":::"memory");return epoch==po_epoch;
}
#endif
u8 start(PO_NativePacket *to,u16 bytes){
 return PO_NativePacket_Init(to,(void *)0x720,provider,bytes);
}
u8 state_size(void){return sizeof(PO_NativePacket);}
''')
 source=R/'src/PunchOutNativePacket.c';flags=['-I'+str(out),'-I'+str(R/'src')];libpath=out/'packet.so'
 subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*flags,str(source),str(shim),'-o',str(libpath)],check=True)
 lib=C.CDLL(str(libpath));start=lib.start;start.argtypes=[C.c_void_p,C.c_uint16];start.restype=C.c_ubyte;decode=lib.PO_NativePacket_Decode;decode.argtypes=[C.c_void_p,C.c_uint16,C.c_void_p];decode.restype=C.c_ubyte
 memory=(C.c_ubyte*65536).in_dll(lib,'image');length=C.c_uint16.in_dll(lib,'image_size');fail=C.c_ubyte.in_dll(lib,'fail_read');state=(C.c_ubyte*80)();output=(C.c_ubyte*24)();state_ptr=C.byref(state,8);output_ptr=C.byref(output,1);size=lib.state_size();host_cases=host_bad=0
 fixtures=[]
 def init_host(blob):
  memory[:len(blob)]=blob;length.value=len(blob);state[:]=b'\xa5'*80
  ok=start(state_ptr,len(blob));assert bytes(state[:8])==b'\xa5'*8 and bytes(state[8+size:])==b'\xa5'*(72-size)
  if not ok:assert bytes(state)==b'\xa5'*80
  return ok
 for case in manifest['cases']:
  match=case['match'];blob=bind(a.packed/f'packets-{match:02}.bin');assert hashlib.sha256(blob).hexdigest()==case['sha256'];assert init_host(blob)
  records=[restore(blob,i) for i in range(case['records'])];fixtures.append((match,blob,records))
  for row,want in enumerate(records):
   output[:]=b'\xa5'*24;assert decode(state_ptr,row,output_ptr) and bytes(output)==b'\xa5'+want+b'\xa5';host_cases+=1
  output[:]=b'\xa5'*24;assert not decode(state_ptr,len(records),output_ptr) and bytes(output)==b'\xa5'*24
  fail.value=1;assert not decode(state_ptr,0,output_ptr) and bytes(output)==b'\xa5'*24;fail.value=0
  print('Host TR47',match,len(records),'exact records PASS',flush=True)
 valid=fixtures[11][1];malformed=[]
 for at,data in [(0,b'FAIL'),(4,b'\0\0'),(6,b'\0\0'),(8,b'\0\0'),(10,b'\0\0')]:
  blob=bytearray(valid);blob[at:at+len(data)]=data;malformed.append(bytes(blob))
 for blob in malformed:assert not init_host(blob);host_bad+=1
 # Every window code and several legal/illegal pool endings, not just assets.
 pool=struct.unpack_from('<H',valid,8)[0];tail=len(valid)-pool;entry_cases=[]
 for code in range(256):
  for offset in (0,max(0,tail-22),max(0,tail-1),tail,65535):
   blob=bytearray(valid);struct.pack_into('<HB',blob,12,offset,code);blob=bytes(blob);assert init_host(blob)
   try:want=restore(blob,0)
   except AssertionError:want=None
   output[:]=b'\xa5'*24;ok=decode(state_ptr,0,output_ptr);assert bool(ok)==(want is not None)
   assert bytes(output)==(b'\xa5'+want+b'\xa5' if want is not None else b'\xa5'*24)
   entry_cases.append((blob,want));host_bad+=1
 objects=[];avr_flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',*flags,'-I'+str(R/'kernel'),*(['-flto'] if a.lto else [])]
 compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
 extra=[]
 if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
  compat=out/'compiler_compat.h';compat.write_text('#include <stdint.h>\ntypedef __int24 int24_t;\ntypedef __uint24 uint24_t;\n');bind(compat);extra=['-include',str(compat)]
 for path in (source,shim,R/'kernel/spiram.s'):
  obj=out/(path.stem+'.o');options=['-x','assembler-with-cpp'] if path.suffix=='.s' else extra
  subprocess.run([tool('avr-gcc'),*avr_flags,*options,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj);bind(path)
 elf=out/'packet.elf';binary=out/'packet.bin'
 subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if a.lto else []),'-Wl,--gc-sections,--relax,-e,start,-u,PO_NativePacket_Decode,-u,state_size',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
 subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536);mem[0x5d]=255;mem[0x5e]=16;mem[0x22]=0xb5;rng=random.Random(0x4694700);epoch=symbols['po_epoch']&65535;armed=False;events=0;image=bytearray(131072);bus=Bus(image,mem);max_clocks=max_stack=avr_cases=0
 data_end=symbols.get('__data_end',symbols['_edata'])&65535;data_start=symbols.get('__data_start',data_end)&65535
 assert data_end==data_start and symbols['__bss_end']-symbols['__bss_start']==1,'Only the test epoch may be static'
 def io_read(at,clock):
  nonlocal armed,events
  value=bus.read(at,clock)
  if armed and at==0x4e:armed=False;events+=1;mem[epoch]=(mem[epoch]+1)&255;return value^128
  return value
 def call(name,registers):
  nonlocal max_stack,max_clocks
  saved={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved.update(registers);before={k:v for k,v in saved.items() if k not in registers};final={};bus.last=None
  value,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,io_read=io_read,io_write=bus.write,hardware_stack=True,max_steps=100000)
  assert all(final[k]==v for k,v in before.items()) and final[1]==0 and mem[0x5d]|mem[0x5e]<<8==0x10ff
  assert all(0x20<=at<0x60 or at==epoch or 0x700<=at<0x70a or 0x800<=at<0x816 or 0xf00<=at<0x1100 for at in writes)
  stack=[at for at in writes if 0xf00<=at<0x1100]
  if stack:max_stack=max(max_stack,0x1100-min(stack))
  max_clocks=max(max_clocks,clocks);return value
 assert call('state_size',{})==10
 def init_avr(blob):
  nonlocal image,bus
  image=bytearray(131072);image[65536:65536+len(blob)]=blob;bus=Bus(image,mem);mem[0x720:0x722]=len(blob).to_bytes(2,'little');mem[0x6ff:0x70b]=b'\xa5'*12
  ok=call('start',{24:0,25:7,22:len(blob)&255,23:len(blob)>>8});assert mem[0x6ff]==mem[0x70a]==165
  if not ok:assert mem[0x6ff:0x70b]==b'\xa5'*12
  return ok
 def decoded(row,want):
  nonlocal avr_cases
  mem[0x7ff:0x817]=b'\xa5'*24;ok=call('PO_NativePacket_Decode',{24:0,25:7,22:row&255,23:row>>8,20:0,21:8})
  assert bool(ok)==(want is not None)
  assert mem[0x7ff:0x817]==(b'\xa5'+want+b'\xa5' if want is not None else b'\xa5'*24);avr_cases+=1
 for match,blob,records in fixtures:
  assert init_avr(blob)
  for row,want in enumerate(records):decoded(row,want)
  decoded(len(records),None);armed=True;decoded(0,None);assert not armed;decoded(0,records[0]);armed=True;assert not init_avr(blob);armed=False;assert init_avr(blob)
  print('AVR kernel SPI TR47',match,len(records),'records PASS',flush=True)
 for blob in malformed:assert not init_avr(blob)
 for blob,want in entry_cases:
  assert init_avr(blob);decoded(0,want)
 for path in (Path(__file__),R/'src/PunchOutNativePacket.h',R/'tools/pack_native_packet_rows.py',R/'tools/pose_avr_test_cpu.py',R/'tools/test_triplet_video.py',stub,elf):bind(path)
 for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
 report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,format='TR47',compiler=compiler,LTO=a.lto,host_exact_records=host_cases,host_malformed_and_boundary_cases=host_bad,AVR_cases=avr_cases,AVR_epoch_abort_recoveries=events,physical_SPI_assembly=True,physical_AVR_stack=True,callee_saved_registers_verified=True,output_atomic_on_failure=True,maximum_call_clocks=max_clocks,maximum_stack_bytes=max_stack,linked_test_text_bytes=len(binary.read_bytes()),caller_state_bytes=10,new_static_SRAM_bytes=0,framebuffer_pacing_verified=False,source_bindings=bindings)
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))
if __name__=='__main__':main()
