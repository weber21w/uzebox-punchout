"""ROM parity for native profile, selector and pattern stages."""
import argparse,json,random,subprocess,sys,tempfile
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--cc',default='gcc');args=p.parse_args()
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'tools'))
    from mini6502 import CPU
    from test_live_fight_graphics_bridge import write_stubs
    prg=(root/'assets/punchout.nes').read_bytes()[16:131088]
    rng=random.Random(0xB069);inputs=bytearray();expected=bytearray();labels=[];counts=[0]*5;visited=set()
    def state():
        r=bytearray(rng.randbytes(2048));r[2]=0;r[0x30]=r[0x38]=r[0x39]=r[0x90]=1
        r[0x31:0x33]=b'\x00\x06';r[0x33:0x35]=b'\x20\x06';r[0x3B:0x3D]=b'\x00\x06';r[0x3A]=0
        r[0x620:0x622]=b'\x40\x06';r[0xE1:0xF2]=bytes((5,))*17
        return r
    def add(mode,r,label):
        m=bytearray(65536);m[:2048]=r;m[0x8000:0xA000]=prg[r[2]*8192:(r[2]+1)*8192];m[0xA000:]=prg[13*8192:]
        for pc in ((0xB069,0xB10A,0xC291,0xB196) if mode==4 else ((0xB069,0xB10A,0xB196,0xC291)[mode],)):
            c=CPU(m);c.pc=pc;c.depth=1;c.push(0x6F);c.push(0xFF)
            for _ in range(20000):
                if c.pc==0x7000:break
                visited.add(c.pc);assert c.step()
            else:raise AssertionError('ROM loop '+label)
        inputs.extend(bytes((mode,))+r);expected.extend(m[:2048]);expected.append(0);labels.append(label);counts[mode]+=1
        return bytearray(m[:2048])
    for flags in range(256):
        for request in range(256):
            r=state();r[0x36]=flags;r[0x37]=request
            add(1,r,f'select/{flags}/{request}')
    for state_code in range(256):
        r=state();r[0x90]=state_code;add(1,r,f'state/{state_code}')
    for op in range(0xD0,256):
        for trial in range(16):
            r=state()
            if op<0xE0 or 0xF0<=op<0xFD:stream=bytes((op,1))
            elif op==0xE0:stream=bytes((op,1))
            elif op==0xFF:stream=bytes((op,rng.randrange(256),rng.choice((0,1,16,128,255)),0,1))
            elif op==0xFE:stream=bytes((op,rng.randrange(256),rng.randrange(256),1))
            elif op==0xFD:stream=bytes((op,rng.randrange(256),rng.randrange(256),rng.randrange(256),1))
            else:stream=bytes((op,5,5))+bytes(rng.randrange(256) for _ in range(op&15))+b'\x01'
            r[0x600:0x600+len(stream)]=stream;add(0,r,f'profile/{op}/{trial}')
    # Original bank-zero profile scripts over the complete scripted second range.
    for profile in (0x9316,0x94C3,0x9523):
        r=state();r[0x31:0x35]=prg[profile-0x8000+0x48:profile-0x8000+0x4C]
        for second in range(192,-1,-1):
            r[0x311]=second;r=add(0,r,f'original-profile/{profile:04X}/{second}')
    for op in (*range(0x30),*range(0x80,0x90),*range(0x91,0xA0),*range(0xF0,0xF5)):
        seeds=range(256)
        for seed in seeds:
            r=state();r[0x18]=seed;r[0x600:0x620]=bytes((0x80,1))*16
            if op<16:stream=bytes((op,0x87))
            elif op<32:stream=bytes((op,4,0x80,1,0x80,2))
            elif op<48:stream=bytes((op,1,2,3,4,5,6,7,8))
            elif op==0x80:stream=bytes((op,9))
            elif op==0x81:stream=bytes((op,9,17))
            elif op<0x90:stream=bytes((op,))
            elif op<0xF0:stream=bytes((op,0xF8,7))+bytes(range(op&15))+bytes((0x80,1))
            elif op==0xF0:stream=bytes((op,))
            elif op==0xF1:stream=bytes((op,0x80,1))
            elif op==0xF2:stream=bytes((op,0xBC,r[0xBC] if seed&1 else r[0xBC]^1,6,0x80,1,0x80,2))
            elif op==0xF3:stream=bytes((op,2,0x80,1))
            else:r[0x3D]=seed;stream=bytes((op,4,0x80,1,0x80,2))
            r[0x600:0x600+len(stream)]=stream;add(2,r,f'pattern/{op}/{seed}')
    for seed in range(256):
        r=state();r[0x18]=seed;r[0x3A]=254
        r[0x600:0x605]=bytes((0,7,0x55,0x80,1));r[0x6FE]=0x81;r[0x6FF]=9
        add(2,r,f'random-delay-index-wrap/{seed}')
    for op in (0x10,0xF2,0xF4):
        for seed in range(256):
            r=state();r[0x18]=seed;r[0x3D]=1
            if op==0xF2:
                r[0x3A]=252;r[0x6FC:0x700]=bytes((op,64,r[64]^1,0))
            else:
                r[0x3A]=254;r[0x6FE:0x700]=bytes((op,0))
            # Failed branches wrap into indexed random selection; taken jump
            # lands on a safe wait at offset zero.
            r[0x600:0x602]=bytes((0x80,1))
            add(2,r,f'branch-index-wrap/{op}/{seed}')
    # Real Glass Joe pattern streams; action engine acknowledgments are stimuli.
    for stream in (0x9473,0x9496,0x949A,0x94B9):
        r=state();r[0x3B:0x3D]=stream.to_bytes(2,'little');r[0x500:0x580]=bytes(128)
        # Every action-set switch resolves back to the selected real stream.
        for row in range(0,128,32):r[0x500+row:0x504+row]=stream.to_bytes(2,'little')*2
        for tick in range(256):
            r[0x90]=1;r=add(2,r,f'original-pattern/{stream:04X}/{tick}')
    for trial in range(8192):
        r=state();r[0x90]=rng.choice((0,1,0x81,0x83));r[0xAC]=rng.choice((0,1,0x80))
        r[0x4FD]=rng.choice((0,0,1,2,127,128,129,255));r[0x4FE]=rng.choice((0,0,1,255))
        r[0x50]=rng.choice((1,0x81,9));r[0x99]=rng.randrange(256)
        r[0x97]=rng.choice((0,0,1));r[0x4A]=rng.choice((0,0,32));r[0x74]=rng.choice((0,1,2,3,0x80))
        r[0x3CB]=rng.choice((0,1,7,9));r[0x348]=rng.choice((0,1));
        add(3,r,f'reaction/{trial}')
    for seed in range(8):
        r=bytearray(2048);r[0x18]=seed*32;r[0x30]=r[0x38]=r[0x90]=1
        r[0x31:0x35]=prg[0x1316+0x48:0x1316+0x4C]
        for tick in range(512):
            r[0x311]=192-tick//8
            if tick%8==0:r[0x90]=1
            r[0xD2]=(tick//16)%16;r[0x50]=1
            r=add(4,r,f'glass-schedule/{seed}/{tick}')
    harness=r'''#include <stdio.h>
#include "PunchOutNativeOpponent.h"
static unsigned char prg[131072];
static u8 read_rom(void *ctx,u8 bank,u16 addr){(void)ctx;return addr>=0xA000?prg[13*8192+addr-0xA000]:prg[bank*8192+addr-0x8000];}
int main(int argc,char **argv){
 unsigned char row[2049],result;
 if(argc!=4)return 2;
 FILE *in=fopen(argv[1],"rb"),*out=fopen(argv[2],"wb"),*rom=fopen(argv[3],"rb");
 if(!in||!out||!rom)return 3;
 fseek(rom,16,SEEK_SET);if(fread(prg,1,sizeof(prg),rom)!=sizeof(prg))return 4;
 while(fread(row,1,sizeof(row),in)==sizeof(row)){
  result=0;
  if(row[0]==0)result=PO_NativeOpponent_Profile(row+1,2048,0,read_rom);
  if(row[0]==1)PO_NativeOpponent_Select(row+1,2048);
  if(row[0]==4)result=PO_NativeOpponent_Schedule(row+1,2048,0,read_rom);
  if(row[0]==3)PO_NativeOpponent_React(row+1,2048);
  if(row[0]==2)result=PO_NativeOpponent_Pattern(row+1,2048,0,read_rom);
  if(fwrite(row+1,1,2048,out)!=2048||fwrite(&result,1,1,out)!=1)return 5;
 }
 for(unsigned i=0;i<2049;++i)row[i]=0;
 row[0x30]=1;row[0x31]=0;row[0x32]=6;
 if(PO_NativeOpponent_Schedule(row,2047,0,read_rom)!=1)return 6;
 if(PO_NativeOpponent_Schedule(row,2048,0,0)!=1)return 7;
 /* Zero-delimited no-op stream loops; native guard must stop it. */
 if(PO_NativeOpponent_Profile(row,2048,0,read_rom)!=2)return 8;
 return fclose(out)!=0;
}'''
    with tempfile.TemporaryDirectory(prefix='po-opponent-') as name:
        tmp=Path(name);write_stubs(tmp/'include');(tmp/'test.c').write_text(harness);(tmp/'in.bin').write_bytes(inputs);exe=tmp/'test.exe'
        subprocess.run([args.cc,'-std=gnu99','-O2','-Wall','-Wextra','-Werror','-I'+str(tmp/'include'),'-I'+str(root/'src'),str(root/'src/PunchOutNativeOpponent.c'),str(tmp/'test.c'),'-o',str(exe)],check=True)
        subprocess.run([str(exe),str(tmp/'in.bin'),str(tmp/'out.bin'),str(root/'assets/punchout.nes')],check=True);actual=(tmp/'out.bin').read_bytes()
    assert len(actual)==len(expected)
    for i,label in enumerate(labels):
        off=i*2049
        if actual[off:off+256]==expected[off:off+256] and actual[off+512:off+2049]==expected[off+512:off+2049]:continue
        for a in (*range(256),*range(512,2049)):
            if actual[off+a]!=expected[off+a]:raise AssertionError(f'{label} ${a:04X}: C={actual[off+a]:02X} ROM={expected[off+a]:02X}')
    report=dict(passed=True,cases=len(labels),profile_cases=counts[0],selector_cases=counts[1],pattern_cases=counts[2],reaction_cases=counts[3],linked_glass_scheduler_frames=counts[4],
        scope='Original fixed-bank scheduler stages, original bank-zero profiles and Glass Joe pattern streams; action-engine completion is scripted, not a complete fight.')
    out=root/'default/native-opponent';out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
