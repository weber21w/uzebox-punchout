"""Differential tests of bank $07 native contact/reward helper routines."""
import argparse
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

SIZE = 0x600
ENTRIES = (0x843E,0x84B9,0x8503,0x84FF,0x8525,0x852B,0x849F,0x8540,
           0x8435,0x842A,0x83EB,0x8404,0x855A,0x855E,0x8562,0x86D0,0x881E,0x890D,0x8974)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--cc',default='gcc')
    args=p.parse_args(); root=args.project_root.resolve()
    sys.path.insert(0,str(root/'tools'))
    from mini6502 import CPU
    from test_live_fight_graphics_bridge import write_stubs
    rom=(root/'assets/punchout.nes').read_bytes();base=bytearray(65536)
    base[0x8000:0xA000]=rom[16+7*8192:16+8*8192]
    base[0xA000:]=rom[16+13*8192:131088]
    header=(root/'src/PunchOutNativeRewardsData.h').read_text().split('{',1)[1]
    assert bytes(int(x,16) for x in re.findall(r'0x([0-9A-F]{2})',header)) == base[0x89FD:0x8A7D]
    rng=random.Random(0x843E);inputs=bytearray();expected=bytearray();labels=[]
    counts=[0]*len(ENTRIES)
    def state():
        return bytearray(rng.randbytes(SIZE))
    def add(mode,arg,r,label):
        inputs.extend(bytes((mode,arg))+r)
        m=bytearray(base);m[:SIZE]=r
        cpu=CPU(m);cpu.a=arg;cpu.call(ENTRIES[mode])
        expected.extend(m[:SIZE]);expected.append(cpu.a if mode in (2,3) else 0)
        labels.append(label);counts[mode]+=1
    for hearts in range(100):
        for loss in (0,1,2,3,9,10,15,99,128,255):
            r=state();r[0x323]=hearts//10;r[0x324]=hearts%10
            add(0,loss,r,f'hearts/{hearts}/{loss}')
    for meter in range(256):
        for adjustment in (0,1,4,32,127,128,224,252,255):
            r=state();r[0x328]=meter;r[0x329]=rng.randrange(2)
            add(1,adjustment,r,f'recovery/{meter}/{adjustment}')
    for kind in range(256):
        r=state();r[0x328]=0;r[0x329]=kind
        add(1,0,r,f'recovery-carry/{kind}')
    for victim in (0,1):
        for health in range(256):
            for damage in (0,1,2,5,10,15,31,63,96,127,128,129,254,255):
                for status in (0,0x81):
                    r=state();r[0x399 if victim else 0x392]=health;r[0x3D2]=status
                    add(2+victim,damage,r,f'damage/{victim}/{health}/{damage}/{status}')
        for health in range(256):
            r=state();r[0x399 if victim else 0x392]=health
            add(4+victim,0,r,f'boost/{victim}/{health}')
    for mode in range(6,15):
        for value in range(256):
            r=state();r[0x347]=r[0x5A]=r[0x74]=value
            add(mode,value,r,f'helper/{mode}/{value}')
    for mode in range(6):
        for trial in range(256):
            add(mode,rng.randrange(256),state(),f'random/{mode}/{trial}')
    for total,award in ((0,0),(0,1),(9,1),(99,1),(999,1),(9999,1),(99999,1),
                        (999999,1),(999999,999999),(0,500),(500,1000)):
        r=state();r[0x3E7]=1;r[0x3E0]=0x80
        r[0x3E8:0x3EE]=bytes(map(int,f'{total:06d}'))
        r[0x3E1:0x3E7]=bytes(map(int,f'{award:06d}'))
        add(15,0,r,f'score-carry/{total}/{award}')
    for trial in range(2048):
        r=state();r[0x3E7]=rng.choice((0,1,0x7F,0x80,0x81,0xFF))
        r[0x3E0]=rng.choice((0,1,0x80))
        r[0x3E8:0x3EE]=bytes(rng.randrange(10) for _ in range(6))
        r[0x3E1:0x3E7]=bytes(rng.randrange(10) for _ in range(6))
        add(15,0,r,f'score/{trial}')
    for mode in (16,17,18):
        for trial in range(4096):
            r=state()
            add(mode,0,r,f'commit/{mode}/{trial}')
    # Actual frame chains: queued star waits for score completion, hearts
    # replenish on exhaustion recovery, and health bars wait for draw ack.
    for mode in (16,17,18):
        for initial in (0x80,0x81,1):
            r=bytearray(SIZE)
            r[(0x390,0x320,0x340)[mode-16]]=initial
            for tick in range(64):
                if mode==16:
                    r[0x394]=r[0x39B]=0
                    if tick==4:r[0x391]=37;r[0x398]=0
                if mode==17 and tick==4:r[0x321]=2;r[0x322]=5
                if mode==18:
                    r[0x5B3]=10
                    if tick==4:r[0x343]=0x80;r[0x344]=80;r[0x345]=100
                    r[0x3E0]=1 if 20<=tick<30 else 0
                before=len(expected)
                add(mode,0,r,f'chain/{mode}/{initial}/{tick}')
                r=bytearray(expected[before:before+SIZE])
    harness='''#include <stdio.h>
#include "PunchOutNativeRewards.h"
int main(int argc,char **argv) {
 unsigned char row[1538],result;
 if(argc!=3) return 2;
 FILE *in=fopen(argv[1],"rb"), *out=fopen(argv[2],"wb");
 if(!in||!out) return 3;
 while(fread(row,1,sizeof(row),in)==sizeof(row)) {
  unsigned char *r=row+2;result=0;
  switch(row[0]) {
   case 0: PO_NativeRewards_LoseHearts(r,1536,row[1]);break;
   case 1: PO_NativeRewards_RecoverHearts(r,1536,row[1]);break;
   case 2: case 3: result=PO_NativeRewards_Damage(r,1536,row[1],row[0]-2);break;
   case 4: case 5: PO_NativeRewards_Boost(r,1536,row[0]-4);break;
   case 6: PO_NativeRewards_MacHitReaction(r,1536);break;
   case 7: PO_NativeRewards_ClearWindows(r,1536);break;
   case 8: PO_NativeRewards_ClearCombo(r,1536);break;
   case 9: PO_NativeRewards_StarCountdown(r,1536);break;
   case 10: case 11: PO_NativeRewards_Knockdown(r,1536,row[0]-10);break;
   case 12: case 13: case 14: PO_NativeRewards_OpponentState(r,1536,row[1],row[0]-11);break;
   case 15: PO_NativeRewards_ScoreFrame(r,1536);break;
   case 16: PO_NativeRewards_HealthFrame(r,1536);break;
   case 17: PO_NativeRewards_HeartsFrame(r,1536);break;
   case 18: PO_NativeRewards_StarsFrame(r,1536);break;
  }
  if(fwrite(r,1,1536,out)!=1536 || fwrite(&result,1,1,out)!=1) return 4;
 }
 return fclose(out)!=0;
}
'''
    with tempfile.TemporaryDirectory(prefix='po-rewards-') as name:
        tmp=Path(name);write_stubs(tmp/'include');(tmp/'test.c').write_text(harness)
        (tmp/'in.bin').write_bytes(inputs);exe=tmp/'test.exe'
        subprocess.run([args.cc,'-std=c99','-O2','-Wall','-Wextra','-Werror',
                        '-I'+str(tmp/'include'),'-I'+str(root/'src'),str(root/'src/PunchOutNativeRewards.c'),
                        str(tmp/'test.c'),'-o',str(exe)],check=True)
        subprocess.run([str(exe),str(tmp/'in.bin'),str(tmp/'out.bin')],check=True)
        actual=(tmp/'out.bin').read_bytes()
    assert len(actual)==len(expected)
    for i,label in enumerate(labels):
        offset=i*(SIZE+1)
        for address in (*range(256),*range(512,SIZE+1)):
            if actual[offset+address]!=expected[offset+address]:
                raise AssertionError(f'{label}: ${address:04X} C={actual[offset+address]:02X} ROM={expected[offset+address]:02X}')
    report=dict(passed=True,cases=len(labels),entry_points={f'{pc:04X}':n for pc,n in zip(ENTRIES,counts)},
                scope='Native helper RAM effects and damage-return values; excludes hardware stack, full contact arbitration and actual renderer acknowledgments. Score inputs use valid decimal digits.')
    out=root/'default/native-rewards';out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
