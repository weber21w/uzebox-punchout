"""Compile the new crowd worker without claiming runtime verification."""
import hashlib,json,subprocess
from pathlib import Path
from avr_tools import tool

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-crowd-worker'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    source='''#include <stdint.h>
#include <string.h>
#include <spiram.h>
extern uint8_t po_storage[],po_lines[448],po_palette[256],po_blue;
extern volatile uint8_t po_epoch,po_pose;
extern volatile int8_t po_x;
extern volatile int16_t po_y;
extern uint8_t poses,height,ybase,ymin,core[1160];
static uint16_t word(const uint8_t *p){return p[0]|((uint16_t)p[1]<<8);}
extern uint16_t PO_RingLayout(uint8_t);
#include "TripletCrowd.inc"
uint16_t test_crowd(uint8_t *profile){return crowd_prepare(profile);}
void test_init(void){crowd_load();crowd_init();crowd_cache_reset();crowd_start_match();}
void test_profile(uint8_t profile){crowd_publish_profile(profile);}
'''
    (OUT/'worker.c').write_text(source)
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-std=gnu99','-Wall','-Wextra',
        '-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-DF_CPU=28636360UL',
        '-I'+str(ROOT/'default/training-runtime'),'-I'+str(ROOT/'kernel'),'-I'+str(ROOT/'src'),
        '-c',str(OUT/'worker.c'),'-o',str(OUT/'worker.o')],check=True)
    report=dict(passed=True,compile_only=True,runtime_verified=False,
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in
            ('src/TripletCrowd.inc','src/TripletAssets.h')},
        object_sha256=hashlib.sha256((OUT/'worker.o').read_bytes()).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
