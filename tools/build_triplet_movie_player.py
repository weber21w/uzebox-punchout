"""Package an SD-loaded TMI1 movie timing diagnostic as a single UZE."""
import argparse,hashlib,json
from pathlib import Path
import probe_128k_round_scanout as probe
from triplet_movie_raster import source

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-movie-player'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--match',type=int,default=11)
    parser.add_argument('--round',type=int,default=2);parser.add_argument('--row-reuse',action='store_true')
    parser.add_argument('--stable-colors',action='store_true');parser.add_argument('--dynamic-rows',action='store_true')
    parser.add_argument('--out',type=Path,default=OUT);parser.add_argument('--resource',type=Path);args=parser.parse_args()
    out=args.out.resolve();out.mkdir(exist_ok=True)
    (out/'build.json').write_text(json.dumps(dict(passed=False,status='building'))+'\n')
    probe.RELEASE=ROOT/'default/training-runtime';probe.raster_source=source
    folder='triplet-movies-dynamic' if args.dynamic_rows else 'triplet-movies-stable' if args.stable_colors else 'triplet-movies-rows' if args.row_reuse else 'triplet-movies'
    if args.round==1:folder='triplet-first-movies'
    payload_path=args.resource.resolve() if args.resource else ROOT/f'build/{folder}/m{args.match:02}-r{args.round}.bin'
    payload=payload_path.read_bytes();main_source=(ROOT/'src/TripletMoviePlayer.inc').read_text()
    resource_meta=json.loads(payload_path.with_suffix('.json').read_text())
    aliases='#define FS_Read_Sector FS_Read_Sector_Fast\n#define FS_Next_Sector FS_Next_Sector_Fast\n'
    extra_flags=[]
    if args.round==1:extra_flags+=['-DTMI_MAX_COMMITS=192']
    if payload[:4]==b'TMI7':extra_flags+=['-DTMI_STAGED_PALETTE=1']
    if payload[:4]==b'TMI8':extra_flags+=['-DTMI_SINGLE_MAP=1']
    extra_flags+=['-DTMI_PATCH_BATCH='+str(resource_meta.get('runtime_patch_batch',16))]
    probe.link_and_pack(out,main_source,payload,transform=lambda code:aliases+code,
        assembly=(ROOT/'src/TripletMovieSdCalls.s',),c_units=(ROOT/'src/TripletMovieSd.c',),
        extra_flags=extra_flags)
    report=dict(diagnostic_only=True,gameplay=False,match=args.match,round=args.round,capacity=131072,
        single_padded_uze=True,runtime_sidecars_required=False,ram_injection_required=False,
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'src/TripletMoviePlayer.inc',ROOT/'src/TripletMovieSdCalls.s',ROOT/'src/TripletMovieSd.c',ROOT/'tools/triplet_movie_raster.py')},
        resource_path=str(payload_path.relative_to(ROOT)),resource_sha256=hashlib.sha256(payload).hexdigest(),
        elf_sha256=hashlib.sha256((out/'Playable.elf').read_bytes()).hexdigest(),
        cartridge_sha256=hashlib.sha256((out/'PORASTER.UZE').read_bytes()).hexdigest())
    (out/'build.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
