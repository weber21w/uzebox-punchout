"""Link the complete shipping objects around native/new raster diagnostics.

Both UZEs deliberately retain the old main's four-bank rejection. Tests
initialize a held raster while that main is idle; this is not gameplay.
The concatenated shipping payload is included through packrom dependency=.
"""
import ast,hashlib,json,re,subprocess,sys,tempfile
from pathlib import Path
from avr_tools import tool
from mac_row_compiler import trim_delay_ladders
from triplet_video import video_source,mixer_source

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'default/training-runtime'
OUT=ROOT/'build/triplet-hardware'


def main():
    original=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    tree=ast.parse((ROOT/'tools/build_playable.py').read_text())
    assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
    objects=re.findall(r'^LOAD ([^\n]+\.o)$',(SOURCE/'Playable.map').read_text(),re.M)
    objects=[Path(p) for p in objects if Path(p).is_file() and Path(p).parent==SOURCE]
    assert len(objects)>30 and all(p.parent==SOURCE for p in objects)
    reports=[]
    for variant in ('native','triplet'):
        out=OUT/variant;mode=out/'PlayableMode';mode.mkdir(parents=True,exist_ok=True)
        flags=eval(compile(ast.Expression(assignment.value),'avr flags','eval'),dict(O=out,K=ROOT/'kernel',sys=sys))
        flags[-1]=str(SOURCE/'PlayableStorage.h')
        flags.insert(-2,'-I'+str(SOURCE))
        for name in ('videoMode.h','videoMode.def.h','mac_rows.inc','packed_pixels.inc'):
            (mode/name).write_bytes((SOURCE/'PlayableMode'/name).read_bytes())
        video=(SOURCE/'PlayableMode/videoMode.s').read_text();mix=(SOURCE/'2a03_inline.s').read_text()
        if variant=='triplet':
            video,packed,plan=video_source(video);mix=mixer_source(mix)
            (mode/'packed_pixels.inc').write_text(packed)
            rows,trim=trim_delay_ladders((mode/'mac_rows.inc').read_text().splitlines())
            (mode/'mac_rows.inc').write_text('\n'.join(rows)+'\n');plan['mac_delay_trim']=trim
        else:plan={}
        marker=' clr r1\n ret\n #include "PlayableMode/mac_rows.inc"'
        assert video.count(marker)==1
        video=video.replace(marker,' clr r1\n.global hardware_raster_done\nhardware_raster_done:\n ret\n #include "PlayableMode/mac_rows.inc"')
        (mode/'videoMode.s').write_text(video);(out/'2a03_inline.s').write_text(mix)
        local={}
        for name in ('uzeboxVideoEngineCore.s','uzeboxSoundEngineCore.s'):
            obj=out/Path(name).with_suffix('.o');local[obj.name]=obj
            subprocess.run([tool('avr-gcc'),*flags[:-2],'-x','assembler-with-cpp','-c',
                str(ROOT/'kernel'/name),'-o',str(obj)],check=True)
        linked=[local.get(p.name,p) for p in objects]
        if variant=='native':
            layout=['-Wl,--defsym=po_palette=0x800100,--defsym=po_commands=0x800200,--defsym=po_window=po_lines+265,--defsym=po_crowd_front=po_storage+536',
                '-Wl,-T,'+str(ROOT/'src/crowd_layout.ld')]
        else:layout=['-Wl,-T,'+str(ROOT/'src/triplet_layout.ld')]
        subprocess.run([tool('avr-gcc'),*flags,*layout,'-Wl,-Tdata=0x800590,--gc-sections,-Map='+str(out/'Playable.map'),
            *map(str,linked),'-o',str(out/'Playable.elf')],check=True)
        for fmt,suffix in (('binary','bin'),('ihex','hex')):
            subprocess.run([tool('avr-objcopy'),'-O',fmt,'-R','.eeprom',str(out/'Playable.elf'),str(out/('Playable.'+suffix))],check=True)
        nm=subprocess.check_output([tool('avr-nm'),'-n','-S',str(out/'Playable.elf')],text=True)
        (out/'symbols.txt').write_text(nm)
        program=(out/'Playable.bin').read_bytes();assert len(program)<=61440
        with tempfile.TemporaryDirectory(dir=out) as temporary:
            staging=Path(temporary)
            (staging/'assets.dat').write_bytes(original[61952:])
            (staging/'gameinfo.properties').write_text('name=PunchOut '+variant+' raster diagnostic\nyear=2026\nspiram=2\ndependency=assets.dat\n')
            subprocess.run([str(ROOT.parents[1]/'bin/packrom'),str(out/'Playable.hex'),'PUNCHOUT.UZE','gameinfo.properties'],cwd=staging,check=True,stdout=subprocess.DEVNULL)
            (staging/'PUNCHOUT.UZE').replace(out/'PUNCHOUT.UZE')
        cartridge=(out/'PUNCHOUT.UZE').read_bytes()
        assert cartridge[0x199]==2 and cartridge[61952:]==original[61952:]
        r=dict(variant=variant,diagnostic_only=True,gameplay=False,flash=len(program),flash_free=61440-len(program),
            spi_capacity=131072,padded_single_uze=True,packrom_dependency=True,shipping_objects_retained=len(objects),
            cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),elf_sha256=hashlib.sha256((out/'Playable.elf').read_bytes()).hexdigest(),
            source_cartridge_sha256=hashlib.sha256(original).hexdigest(),plan=plan)
        (out/'build.json').write_text(json.dumps(r,indent=2)+'\n');reports.append(r)
        print(json.dumps({k:v for k,v in r.items() if k!='plan'}),flush=True)
    (OUT/'build.json').write_text(json.dumps(reports,indent=2)+'\n')


if __name__=='__main__':main()
