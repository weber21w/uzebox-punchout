"""Link a self-loading two-bank direct-fight development cartridge.

The original scenes/campaign/handoff are not wired yet. All fourteen raw
fight images are concatenated into this one padded dependency= cartridge.
"""
import ast,hashlib,json,re,struct,subprocess,sys,tempfile
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'default/training-runtime'
BASE=ROOT/'build/triplet-bout-static';OUT=ROOT/'build/triplet-loader'


def main():
    OUT.mkdir(exist_ok=True)
    (OUT/'build.json').write_text(json.dumps(dict(status='building',passed=False))+'\n')
    text=(BASE/'Playable.c').read_text()
    text=text[:text.index('extern volatile uint8_t po_driver_request')]
    body=(BASE/'Playable.c').read_text()
    body=body[body.index('                PO_AudioService();\n                uint8_t action'):]
    body=body[:body.index('            }\n            prepare();')]
    body=body.replace('po_driver_request==5?buttons(ReadJoypad(0)):po_driver_input','input')
    text=text.replace('static sdc_struct_t fs;','#define fs (*(sdc_struct_t *)(po_lines))')
    text=text.replace('if(memcmp(sector,"PFB1",4))','if(dword(sector)!=0x31424650UL)')
    text=text.replace('volatile uint16_t po_ticks,po_age,po_sd_reads;',
        'volatile uint16_t po_ticks,po_age;extern volatile uint16_t po_sd_reads;')
    text=text.replace('static uint8_t po_spi_banks,po_fast_ready;',
        'volatile uint8_t po_spi_banks;static uint8_t po_fast_ready;')
    text+='static void triplet_update(uint8_t input) __attribute__((noinline));\n'
    text+='static void triplet_update(uint8_t input){\n'+body+'\nprepare();\n}\n#include "TripletLoader.inc"\n'
    (OUT/'Playable.c').write_text(text)
    (OUT/'TripletCrowd.inc').write_bytes((BASE/'TripletCrowd.inc').read_bytes())
    (OUT/'scratch.ld').write_text((BASE/'scratch.ld').read_text().replace(
        ' po_driver_limit = ABSOLUTE(0x80058a);',' po_driver_limit = ABSOLUTE(0x80058a);\n po_sd_reads = ABSOLUTE(0x80058a);'))
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text())
    assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=OUT,K=ROOT/'kernel',sys=sys))
    flags[-1]=str(SOURCE/'PlayableStorage.h');flags.insert(-2,'-I'+str(SOURCE));flags.insert(-2,'-I'+str(ROOT/'src'))
    flags.insert(1,'-fno-tree-switch-conversion')
    subprocess.run([tool('avr-gcc'),*flags,'-c',str(OUT/'Playable.c'),'-o',str(OUT/'Playable.o')],check=True)
    paths=re.findall(r'^LOAD ([^\n]+\.o)$',(BASE/'Playable.map').read_text(),re.M)
    objects=[Path(p) for p in paths if Path(p).is_file() and Path(p).parent in (SOURCE,BASE)]
    assert len(objects)>30
    objects=[OUT/'Playable.o' if p.name=='Playable.o' else p for p in objects]
    subprocess.run([tool('avr-gcc'),*flags,'-Wl,-T,'+str(ROOT/'src/triplet_layout.ld'),
        '-Wl,-T,'+str(OUT/'scratch.ld'),'-Wl,-Tdata=0x800590,--gc-sections,-Map='+str(OUT/'Playable.map'),
        *map(str,objects),'-o',str(OUT/'Playable.elf')],check=True)
    for fmt,suffix in (('binary','bin'),('ihex','hex')):
        subprocess.run([tool('avr-objcopy'),'-O',fmt,'-R','.eeprom',str(OUT/'Playable.elf'),str(OUT/('Playable.'+suffix))],check=True)
    program=(OUT/'Playable.bin').read_bytes();assert len(program)<=61440
    (OUT/'symbols.txt').write_text(subprocess.check_output([tool('avr-nm'),'-n','-S',str(OUT/'Playable.elf')],text=True))
    _,symbols=load(OUT/'Playable.elf')
    meta=json.loads((SOURCE/'mac-animation.json').read_text())['poses']
    rows=json.loads((SOURCE/'mac-descriptors.json').read_text());first=len(meta)*4
    original=(ROOT/'default/PUNCHOUT.UZE').read_bytes();payload=bytearray(original[61952:])
    assert payload[:4]==b'PFB1' and len(original)%512==0
    images=[];image_dir=OUT/'images';image_dir.mkdir(exist_ok=True)
    for match in range(14):
        source=ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin';raw=source.read_bytes();image=bytearray(raw)
        for i,(row,_) in enumerate(rows):
            pointer=symbols['po_mac_row_'+str(row)]//2
            image[first+i]=pointer&255;image[first+len(rows)+i]=pointer>>8
        sector=(61952+len(payload))//512;assert sector+256<=65535
        struct.pack_into('<HH',payload,8+match*4,sector,256);payload+=image
        path=image_dir/f'fight-{match:02}.bin';path.write_bytes(image)
        images.append(dict(match=match,sector=sector,bytes=len(image),sha256=hashlib.sha256(image).hexdigest(),
            source_sha256=hashlib.sha256(raw).hexdigest()))
    with tempfile.TemporaryDirectory(dir=OUT) as temporary:
        staging=Path(temporary);(staging/'assets.dat').write_bytes(payload)
        (staging/'gameinfo.properties').write_text('name=PunchOut 128K development\nyear=2026\nspiram=2\ndependency=assets.dat\n')
        subprocess.run([str(ROOT.parents[1]/'bin/packrom'),str(OUT/'Playable.hex'),'PUNCHOUT.UZE','gameinfo.properties'],cwd=staging,check=True,stdout=subprocess.DEVNULL)
        (staging/'PUNCHOUT.UZE').replace(OUT/'PUNCHOUT.UZE')
    cartridge=(OUT/'PUNCHOUT.UZE').read_bytes();assert cartridge[0x199]==2 and cartridge[61952:]==payload
    for image in images:assert hashlib.sha256(resource(cartridge,image['match'])).hexdigest()==image['sha256']
    report=dict(passed=True,development_only=True,complete_game=False,runtime_verified=False,
        raw_loader=True,ram_injection_required=False,physical_controls=True,flash=len(program),flash_free=61440-len(program),
        capacity=131072,single_padded_uze=True,packrom_dependency=True,images=images,
        cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'src/TripletLoader.inc',ROOT/'src/TripletPrepare.inc',ROOT/'src/TripletAssets.h',
             ROOT/'src/TripletCrowdSlots.inc',ROOT/'src/TripletCrowdSeeds.inc',ROOT/'tools/build_playable.py',
             SOURCE/'assets.h',SOURCE/'PlayableStorage.h',SOURCE/'PunchOutCore.h',SOURCE/'ring_assets.h',
             BASE/'Playable.c',OUT/'Playable.c',OUT/'TripletCrowd.inc',OUT/'scratch.ld')},
        object_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in objects})
    (OUT/'build.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('images','source_sha256')},indent=2))


if __name__=='__main__':main()
