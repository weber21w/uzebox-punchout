"""Use the existing clock/RGB raster harness for original first entrances.

The adapter changes only the native reference resource and decoder. It runs
in its own process; the later-round harness and its frozen proofs stay intact.
"""
import hashlib,json,struct,sys
from pathlib import Path
import test_triplet_movie_raster as harness
from probe_128k_round_buffers import ROOT,resource
from triplet_first_movie import original_frames


def first_resource(cart,index):
    # The shared harness's round-one index expression is 67 + match.
    match=index-67;assert 0<=match<14
    raw=resource(cart,82+match);assert struct.unpack_from('<H',raw,288)[0]==0
    return raw


def main():
    assert '--rounds' not in sys.argv,'This adapter always verifies round one'
    sys.argv+=['--rounds','1']
    if '--matches' not in sys.argv:sys.argv+=['--matches',*map(str,range(14))]
    if '--resources' not in sys.argv:sys.argv+=['--resources',str(ROOT/'build/triplet-first-movies')]
    if '--report' not in sys.argv:sys.argv+=['--report','first-roster-validation.json']
    name=sys.argv[sys.argv.index('--report')+1]
    harness.resource=first_resource;harness.original_frames=original_frames;harness.main()
    path=harness.OUT/name;report=json.loads(path.read_text());report['original_first_round_frames']=True
    report['first_source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (Path(__file__),ROOT/'tools/triplet_first_movie.py')}
    path.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
