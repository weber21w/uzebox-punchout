"""Link and package the original 128K campaign; runtime gates stay separate."""
import argparse,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'build/triplet-campaign')
    p.add_argument('--rebuild-mac',action='store_true');p.add_argument('--rebuild-movies',action='store_true')
    p.add_argument('--mac-source',type=Path,default=ROOT/'build/triplet-mac-victory-fixed')
    p.add_argument('--first-movies',type=Path,default=ROOT/'build/triplet-first-movies-hybrid')
    p.add_argument('--later-movies',type=Path,default=ROOT/'build/triplet-movies-return-hybrid');args=p.parse_args()
    def run(name,*options):subprocess.run([sys.executable,'-B',str(ROOT/'tools'/name),*map(str,options)],cwd=ROOT,check=True)
    if args.rebuild_mac or not (args.mac_source/'mac_rows.inc').exists():run('compact_triplet_pairs.py','--fix-victory','--out',args.mac_source)
    if args.rebuild_movies:
        run('build_triplet_first_movies.py','--expire-seeds','--single-map-matches','9','--out',args.first_movies)
        run('build_triplet_movies.py','--dynamic-rows','--preseed','--single-map-matches','12','--out',args.later_movies)
    run('measure_triplet_movie_ui.py','--pair-mac','--mac-source',args.mac_source,'--freeze-timing','--relax','--mixed-maps',
        '--cflag=-fno-tree-loop-optimize','--cflag=-fno-split-wide-types','--cflag=-fno-move-loop-invariants',
        '--cflag=-fno-tree-dominator-opts','--recompile-core','--core-cflag=-fno-split-wide-types',
        '--core-cflag=-fno-move-loop-invariants','--out',args.out)
    run('package_triplet_campaign.py','--base',args.out,'--first-movies',args.first_movies,'--later-movies',args.later_movies)


if __name__=='__main__':main()
