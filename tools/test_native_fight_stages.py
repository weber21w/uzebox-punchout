"""Native scheduler-stage parity and linked multi-frame component trajectories.

Opponent windows in trajectories are explicit stimuli, not an NES AI emulator.
The original ROM executes every tested stage, including contact callbacks.
"""
from collections import Counter
import argparse
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

def main():
    p=argparse.ArgumentParser();p.add_argument('--cc',default='gcc');args=p.parse_args()
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'tools'))
    from mini6502 import CPU
    from test_live_fight_graphics_bridge import write_stubs
    rom=(root/'assets/punchout.nes').read_bytes();prg=rom[16:131088]
    class Bus(bytearray):
        def __init__(self,r):
            super().__init__(65536);self[:2048]=r;self[0xA000:]=prg[13*8192:];self.bank(7)
        def bank(self,n):self[0x8000:0xA000]=prg[n*8192:(n+1)*8192]
        def __setitem__(self,a,v):
            if a==0xAFFF:self.bank(v&15)
            else:super().__setitem__(a,v)
    visited=set(); contacts=Counter()
    def call(m,pc):
        cpu=CPU(m);cpu.pc=pc;cpu.depth=1;cpu.push(0x6F);cpu.push(0xFF)
        for _ in range(20000):
            if cpu.pc==0x7000:return
            visited.add(cpu.pc);assert cpu.step()
        raise AssertionError(f'ROM loop at {cpu.pc:04X}')
    rng=random.Random(0xA66D);inputs=bytearray();expected=bytearray();labels=[];counts=[0]*6
    def state():
        r=bytearray(rng.randbytes(2048));r[2]=0;r[4]=255;r[5]=0;r[6]=1
        r[0x3E1:0x3EE]=bytes(rng.randrange(10) for _ in range(13))
        return r
    def begin(m,buttons):
        m.bank(7)
        for pc in (0x8759,0x86D0,0x881E,0x890D,0x8974):call(m,pc)
        m[0xD0]=buttons;call(m,0xAFC4)
    def add(mode,r,label,buttons=0):
        inputs.extend(bytes((mode,buttons))+r);m=Bus(r)
        if mode==0:call(m,0x8759)
        elif mode==1:call(m,0xB549)
        elif mode==2:m.bank(11);call(m,0x8280)
        elif mode==3:begin(m,buttons)
        elif mode==4:call(m,0xAA87)
        else:
            begin(m,buttons);call(m,0xAA87)
            pending=bool((m[0x58]|m[0x98])&0x80)
            call(m,0xAA3C);call(m,0x805D)
            if pending:contacts[(m[0x58],m[0x98])]+=1
            call(m,0xAA48);call(m,0xB549)
        expected.extend(m[:2048]);expected.append(0);labels.append(label);counts[mode]+=1
        return bytearray(m[:2048])
    for mode in (0,1,3):
        for trial in range(4096):add(mode,state(),f'random/{mode}/{trial}',rng.randrange(256))
    for pose in (*range(98),*range(128,175)):
        for request in (0,1,0x80,0x81,255):
            r=state();r[0x60]=request;r[0x61]=pose;add(2,r,f'pose/{pose}/{request}')
    for opp in (0,1,0x80,0x81,0x82,0x83,255):
        for mac in range(256):
            for kd in (0,1,2):
                r=state();r[0x301]=0;r[0x90]=1;r[0x343]=0;r[0x91]=opp;r[0x51]=mac;r[5]=kd
                add(1,r,f'gate/{opp}/{mac}/{kd}')
    for code in (*range(1,15),*range(16,22),0x40,0x41,0x42):
        r=bytearray(2048);r[4]=255;r[0x50]=code|0x80;r[0xBC]=1
        for tick in range(64):
            r[0x60]=0
            add(4,r,f'mac/{code}/{tick}')
            r=bytearray(expected[-2049:-1])
    # Exact 2:59 rollover, renderer-delayed clock flash and complete flash.
    r=bytearray(2048);r[0x300]=1;r[0x302]=2;r[0x303]=0x2B;r[0x304]=5;r[0x305]=9
    r[0x306]=99;r[0x307]=255;r[0x309]=1
    for tick in range(160):
        if tick>=4:r[0x30A]=0
        r=add(0,r,f'clock-end/{tick}')
    # Multiple native stages share one state; no fresh reset between frames.
    # Stimuli exercise actual input debouncing, action streams, renderer waits,
    # incoming/outgoing contact, exhaustion, star requests and completion gates.
    trajectories=0
    for scenario in range(8):
        r=bytearray(2048);r[4]=255;r[6]=1;r[0x50]=0x81;r[0x90]=1;r[0xBC]=1
        r[0x320]=r[0x340]=r[0x390]=r[0x3E7]=1;r[0x324]=5;r[0x323]=2
        r[0x391]=r[0x392]=r[0x398]=r[0x399]=96;r[0x342]=3
        r[0x5A0:0x5A5]=bytes((255,255,255,255,32));r[0x32D:0x331]=bytes((2,5,1,0))
        r[0x5B1]=4;r[0x347]=4;r[0x5B3]=10;r[0x5D3]=16
        r[0x4E:0x50]=b'\x00\x06';r[0x5C2:0x5C4]=b'\x20\x06'
        r[0x600:0x605]=bytes((128,128,253,254,254));r[0x620:0x622]=bytes((255,2))
        r[0x5D0:0x5D2]=r[0x5D5:0x5D7]=b'\x40\x06';r[0x640:0x700]=bytes((0x24,))*192
        opponent_wait=0
        for tick in range(512):
            # Explicit stand-in for renderer completion and opponent stage.
            if tick%4!=scenario%4:r[0x60]=0
            for a in (0x394,0x39B,0x325,0x349,0x3F0,0x30A):r[a]=0
            if r[0x90]&0x80:
                r[0x90]&=0x7F
                opponent_wait=0 if r[0x90]==1 else 8
                r[0x91]=0x81 if opponent_wait else 0
            if opponent_wait:
                opponent_wait-=1
                if not opponent_wait:r[0x91]=0x83
            r[0xB4]=tick&1;r[0xB5]=8 if scenario>=2 and tick%47==0 else 0
            r[0x98]=0x80 if r[0xB5] else 0
            r[0xB6:0xBA]=bytes((8 if scenario==1 else 0,))*4
            r[0x344]=80;r[0x345]=100
            buttons=(0,0x80,0x40,0x88,0x48,1,2,4,0x10)[(tick//6+scenario)%9]
            if scenario<2:buttons=(0x80 if (tick//32)%2 else 0x40) if tick%32<8 else 0
            r=add(5,r,f'linked/{scenario}/{tick}',buttons);trajectories+=1
    harness=r'''#include <stdio.h>
#include "PunchOutNativeFight.h"
#include "PunchOutNativeContact.h"
static unsigned char prg[131072];
static u8 read_rom(void *ctx,u8 bank,u16 address) {
 (void)ctx;
 if(address>=0xA000)return prg[13*8192+address-0xA000];
 return prg[(bank&15)*8192+address-0x8000];
}
int main(int argc,char **argv) {
 unsigned char row[2050],result;
 if(argc!=4)return 2;
 FILE *in=fopen(argv[1],"rb"),*out=fopen(argv[2],"wb"),*rom=fopen(argv[3],"rb");
 if(!in||!out||!rom)return 3;
 fseek(rom,16,SEEK_SET);if(fread(prg,1,sizeof(prg),rom)!=sizeof(prg))return 4;
 while(fread(row,1,sizeof(row),in)==sizeof(row)) {
  u8 *r=row+2;result=0;
  switch(row[0]) {
   case 0:PO_NativeFight_Clock(r,2048);break;
   case 1:PO_NativeFight_ActiveGate(r,2048);break;
   case 2:result=PO_NativeFight_MacPose(r,2048);break;
   case 3:PO_NativeFight_BeginFrame(r,2048,row[1]);break;
   case 4:result=PO_NativeFight_MacFrame(r,2048);break;
   case 5:
    PO_NativeFight_BeginFrame(r,2048,row[1]);result=PO_NativeFight_MacFrame(r,2048);
    if(!result) { r[0x0D]=7;result=PO_NativeContact_Frame(r,2048,0,read_rom); }
    r[0x0D]=r[2];PO_NativeFight_ActiveGate(r,2048);break;
  }
  if(fwrite(r,1,2048,out)!=2048||fwrite(&result,1,1,out)!=1)return 5;
 }
 /* Invalid requests leave the supplied state untouched. */
 for(unsigned i=0;i<sizeof(row);++i)row[i]=0xA5;
 if(PO_NativeFight_MacFrame(row,2047)!=1)return 6;
 if(PO_NativeFight_MacFrame(row,2048)!=PO_NATIVE_FIGHT_ATTRACT_UNSUPPORTED)return 7;
 PO_NativeFight_BeginFrame(row,2047,255);
 for(unsigned i=0;i<sizeof(row);++i)if(row[i]!=0xA5)return 8;
 row[0x60]=0x80;row[0x61]=0xFF;
 if(PO_NativeFight_MacPose(row,2048)!=2||row[0x60]!=0x80)return 9;
 return fclose(out)!=0;
}
'''
    with tempfile.TemporaryDirectory(prefix='po-native-fight-') as name:
        tmp=Path(name);write_stubs(tmp/'include');(tmp/'test.c').write_text(harness);(tmp/'in.bin').write_bytes(inputs)
        exe=tmp/'test.exe'
        subprocess.run([args.cc,'-std=gnu99','-O2','-Wall','-Wextra','-Werror','-I'+str(tmp/'include'),'-I'+str(root/'src'),
            *(str(root/'src'/('PunchOut'+name+'.c')) for name in ('NativeFight','NativeContact','NativeRewards','Input','MacSequence')),
            str(tmp/'test.c'),'-o',str(exe)],check=True)
        subprocess.run([str(exe),str(tmp/'in.bin'),str(tmp/'out.bin'),str(root/'assets/punchout.nes')],check=True)
        actual=(tmp/'out.bin').read_bytes()
    assert len(actual)==len(expected)
    for i,label in enumerate(labels):
        offset=i*2049
        for a in (*range(256),*range(512,2049)):
            if actual[offset+a]!=expected[offset+a]:raise AssertionError(f'{label} ${a:04X}: C={actual[offset+a]:02X} ROM={expected[offset+a]:02X}')
    assert contacts[(3,0)]>=10 and contacts[(1,0)]>=10, f"Linked stimuli did not exercise sustained hits and blocks: {contacts}"
    report=dict(passed=True,cases=len(labels),modes=dict(zip(('clock','active_gate','pose','begin_frame','mac_frame','linked_stages'),counts)),
        linked_trajectory_frames=trajectories,defined_mac_poses=145,
        linked_contact_outcomes={f"mac_{m:02X}_opp_{o:02X}":n for (m,o),n in sorted(contacts.items())},
        scope='Native stage RAM parity and linked component trajectories. Opponent/renderer stimuli are scripted; not full Glass Joe AI, full bouts, cycle timing or live ROM integration.')
    out=root/'default/native-fight';out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
