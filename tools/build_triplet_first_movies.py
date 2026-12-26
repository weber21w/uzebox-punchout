"""Convert original first-round movies to the same resident entrance format."""
import argparse,hashlib,json
from pathlib import Path
from probe_128k_round_buffers import ROOT,resource
from triplet_movie_dynamic import build
from triplet_first_movie import original_frames


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    p.add_argument('--staged-palette',action='store_true')
    p.add_argument('--expire-seeds',action='store_true')
    p.add_argument('--single-map',action='store_true')
    p.add_argument('--single-map-matches',type=int,nargs='+',default=[])
    p.add_argument('--out',type=Path)
    p.add_argument('--seed-slack',type=int,default=1536)
    p.add_argument('--geometry-window',type=int,default=1)
    args=p.parse_args();out=ROOT/('build/triplet-first-movies-expiring' if args.expire_seeds else 'build/triplet-first-movies-staged' if args.staged_palette else 'build/triplet-first-movies');out.mkdir(exist_ok=True)
    if args.seed_slack!=1536:out=out.with_name(out.name+'-'+str(args.seed_slack));out.mkdir(exist_ok=True)
    if args.geometry_window!=1:out=out.with_name(out.name+'-w'+str(args.geometry_window));out.mkdir(exist_ok=True)
    if args.single_map:out=out.with_name(out.name+'-single');out.mkdir(exist_ok=True)
    if args.out:out=args.out.resolve();out.mkdir(exist_ok=True)
    priorities=ROOT/'src/triplet_movie_seed_fields.json';seeds=json.loads(priorities.read_text())
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='building'))+'\n')
    cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes();reports=[]
    assert hashlib.sha256(cart).hexdigest()==seeds['source_cartridge_sha256']
    sources={str(v.relative_to(ROOT)):hashlib.sha256(v.read_bytes()).hexdigest() for v in
        (Path(__file__),ROOT/'tools/triplet_first_movie.py',ROOT/'tools/triplet_movie_dynamic.py',ROOT/'tools/triplet_movie.py',
        ROOT/'tools/triplet_movie_rows.py',ROOT/'tools/triplet_movie_colors.py',ROOT/'tools/triplet_palette_assign.py',ROOT/'tools/triplet_reclaim.py',priorities)}
    for match in args.matches:
        source=ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin';movie=resource(cart,82+match)
        payload,report=build(source.read_bytes(),json.loads(source.with_suffix('.json').read_text()),movie,match,1,
            preseed=True,window=args.geometry_window,fifo_bytes=2048 if match==11 else 4096,decoded_frames=original_frames(movie),
            priority_fields=seeds['round_1'].get(str(match),[]),staged_palette=args.staged_palette and match==8,expire_seeds=args.expire_seeds,seed_slack=args.seed_slack,single_map=args.single_map or match in args.single_map_matches)
        report['runtime_patch_batch']=32 if match==8 else 16
        if match==8 and not args.staged_palette:
            payload=bytearray(payload);payload[35]=payload[1024+11764+35]=32;payload=bytes(payload)
        report['resource_sha256']=hashlib.sha256(payload).hexdigest();report['image_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
        target=out/f'm{match:02}-r1.bin';target.write_bytes(payload);target.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
        reports.append(report);print(report,flush=True)
    report=dict(passed=True,storage_and_host_replay_only=True,runtime_verified=False,cases=len(reports),
        minimum_free_bytes=min(r['free_bytes'] for r in reports),source_sha256=sources,
        source_cartridge_sha256=hashlib.sha256(cart).hexdigest(),pixel_indices_checked=sum(r['pixel_indices_checked'] for r in reports))
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
