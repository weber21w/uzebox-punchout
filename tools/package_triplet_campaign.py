"""Build one padded 128K campaign cartridge, without claiming runtime proof."""
import argparse,hashlib,json,re,struct,subprocess,tempfile
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource,DIRECTORY
from build_training_runtime_assets import finalize
from repair_campaign_assets import recovery_initializer,victory_descriptors,continue_music

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'default/training-runtime'


def sha(data):return hashlib.sha256(data).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign')
    parser.add_argument('--first-movies',type=Path,default=ROOT/'build/triplet-first-movies')
    parser.add_argument('--later-movies',type=Path,default=ROOT/'build/triplet-movies-native-margins')
    args=parser.parse_args();out=args.base.resolve()
    budget=json.loads((out/'budget.json').read_text())
    assert budget['flash_fits'] and not budget['compiled_entry_fixture']
    assert budget['elf_sha256']==sha((out/'Playable.elf').read_bytes())
    _,symbols=load(out/'Playable.elf')
    original=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    payload=bytearray(original[DIRECTORY:DIRECTORY+512]);assert payload[:4]==b'PFB1'
    rows=json.loads((SOURCE/'mac-descriptors.json').read_text())
    poses=json.loads((SOURCE/'mac-animation.json').read_text())['poses']
    rows=victory_descriptors(rows,poses)
    assert len(poses)==137 and len(rows)==3738
    def relocate(raw,offset=0):
        raw=bytearray(recovery_initializer(raw,offset,41472));first=offset+len(poses)*4
        for i,(row,_) in enumerate(rows):
            pointer=symbols['po_mac_row_'+str(row)]//2
            raw[first+i]=pointer&255;raw[first+len(rows)+i]=pointer>>8
            raw[first+2*len(rows)+i]=rows[i][1]
        return bytes(raw)
    report=[];sources={ROOT/'default/PUNCHOUT.UZE',Path(__file__),ROOT/'tools/build_training_runtime_assets.py',
        SOURCE/'mac-descriptors.json',SOURCE/'mac-animation.json',ROOT/'tools/repair_campaign_assets.py'}
    for index in range(114):
        raw=resource(original,index);movie_offset=None
        if index<14:
            path=ROOT/f'build/128k-triplet-seeded/fight-{index:02}.bin';sources.add(path)
            raw=relocate(path.read_bytes());assert len(raw)==131072
        elif index in (22,23):
            path=ROOT/f'build/training-runtime-assets/SC{index-14}.DAT';sources.add(path)
            raw=bytes(finalize(path.read_bytes(),symbols))
        elif 53<=index<81 or 82<=index<96:
            if index>=82:match=index-82;round_no=1;folder='triplet-first-movies';prefix=b''
            else:
                match=(index-53)%14;round_no=2+(index>=67);folder='triplet-movies-native-margins'
                stage=struct.unpack_from('<H',raw,288)[0];assert stage and stage*512<len(raw)
                prefix=raw[:stage*512]
            path=(args.first_movies.resolve() if round_no==1 else args.later_movies.resolve())/f'm{match:02}-r{round_no}.bin';sources.add(path)
            magic=b'TMI8' if budget.get('single_row_map',False) else b'TMI6'
            movie=continue_music(path.read_bytes(),match,round_no)
            if budget.get('mixed_row_maps',False) and movie[:4]==b'TMI8':
                # Flag 7 keeps the SRAM table's SPI source fixed. Existing
                # TMI6 resources retain their two-map layout and byte stream.
                movie=bytearray(movie)
                for at in (0,1024+11764):movie[at+3]=ord('6');movie[at+35]|=128
                movie=bytes(movie)
            flags=(0,32,128,160) if budget.get('mixed_row_maps',False) else (0,32)
            assert movie[:4]==magic and movie[35] in flags
            header=movie[1024+11764:1024+11764+40]
            assert header[:4]==magic and header[35]==movie[35]
            maps=struct.unpack_from('<I',header,8)[0];fifo=struct.unpack_from('<I',header,16)[0]
            size=struct.unpack_from('<H',header,20)[0]
            assert maps<131072 and (maps&65535)+(384 if magic==b'TMI8' or movie[35]&128 else 768)<=65536
            assert fifo<131072 and size in (2048,4096) and (fifo&65535)+size<=65536
            movie_offset=len(prefix);raw=prefix+relocate(movie,1024)
            # Preserve standalone sector/cluster timing for any power-of-two
            # cluster size <=128. Pad before the composite, never inside its
            # first stage: that stage must still fit the two-bank RAM image.
            sector=(DIRECTORY+len(payload))//512
            padding=(121-sector-movie_offset//512)%128
            payload+=bytes(padding*512)
        assert len(raw)%512==0
        sector=(DIRECTORY+len(payload))//512;count=len(raw)//512
        assert sector>=122 and sector+count<=65535
        struct.pack_into('<HH',payload,8+index*4,sector,count);payload+=raw
        if movie_offset is not None:assert (sector+movie_offset//512)%128==121
        report.append(dict(index=index,sector=sector,sectors=count,bytes=len(raw),sha256=sha(raw),movie_offset=movie_offset))
    subprocess.run([tool('avr-objcopy'),'-O','ihex','-R','.eeprom',str(out/'Playable.elf'),str(out/'Playable.hex')],check=True)
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        stage=Path(temporary);(stage/'assets.dat').write_bytes(payload)
        (stage/'gameinfo.properties').write_text('name=PunchOut 128K campaign development\nyear=2026\nspiram=2\ndependency=assets.dat\n')
        subprocess.run([str(ROOT.parents[1]/'bin/packrom'),str(out/'Playable.hex'),'PUNCHOUT.UZE','gameinfo.properties'],cwd=stage,check=True)
        (stage/'PUNCHOUT.UZE').replace(out/'PUNCHOUT.UZE')
    cartridge=(out/'PUNCHOUT.UZE').read_bytes()
    assert cartridge[0x199]==2 and len(cartridge)%512==0 and cartridge[DIRECTORY:]==payload
    for entry in report:assert sha(resource(cartridge,entry['index']))==entry['sha256']
    symbols_with_sizes=subprocess.check_output([tool('avr-nm'),'-S',str(out/'Playable.elf')],text=True)
    assert not re.search(r'\b(?:ReadEeprom|WriteEeprom|eeprom_read\w*|eeprom_write\w*)$',symbols_with_sizes,re.M)
    objects=[Path(p) for p in re.findall(r'^LOAD ([^\n]+\.o)$',(out/'Playable.map').read_text(),re.M)]
    objects=[p for p in objects if p.is_file() and p.is_relative_to(ROOT)]
    sources.update(ROOT/p for p in ('tools/measure_triplet_movie_ui.py','tools/compact_triplet_pairs.py','tools/mac_row_compiler.py',
        'tools/build_triplet_campaign.py','tools/build_triplet_first_movies.py','tools/triplet_movie_dynamic.py',
        'tools/freeze_avr_timing.py','src/TripletMovieUi.inc','src/TripletMovieDecode.inc','src/TripletMovieFightLoad.inc',
        'src/TripletMovieTransfers.s','src/TripletMovieSd.c','src/TripletMovieSdCalls.s','src/TrainingRow.s',
        'src/triplet_movie_seed_fields.json'))
    sources.update((out/'Playable.c',out/'PlayableMode/videoMode.s',out/'PlayableMode/mac_rows.inc'))
    result=dict(packaged=True,runtime_verified=False,complete_game=False,compiled_entry_fixture=False,
        capacity=131072,flash=budget['flash'],flash_free=61440-budget['flash'],resources=report,
        single_padded_uze=True,packrom_dependency=True,runtime_sidecars_required=False,cartridge_bytes=len(cartridge),
        elf_sha256=budget['elf_sha256'],cartridge_sha256=sha(cartridge),
        source_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sorted(sources)},
        object_sha256={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in objects})
    (out/'package.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('resources','source_sha256','object_sha256')},indent=2))


if __name__=='__main__':main()
