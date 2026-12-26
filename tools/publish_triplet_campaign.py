"""Validate and distribute exactly one padded, self-contained PUNCHOUT.UZE."""
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign-recovery-music-feet')
    p.add_argument('--evidence-base',type=Path,default=ROOT/'build/triplet-campaign-recovery-music-feet')
    p.add_argument('--repro',type=Path,default=ROOT/'build/triplet-campaign-native-defense-repro')
    p.add_argument('--out',type=Path,default=ROOT/'dist/128k/PUNCHOUT.UZE')
    p.add_argument('--check-only',action='store_true');args=p.parse_args()
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/validate_triplet_campaign_release.py'),
        '--base',str(args.base),'--evidence-base',str(args.evidence_base),'--repro',str(args.repro)],cwd=ROOT,check=True)
    report=json.loads((args.base/'release-validation.json').read_text());assert report['passed']
    if args.check_only:return
    out=args.out.resolve();assert out.name=='PUNCHOUT.UZE','The cartridge locates itself by this filename'
    out.parent.mkdir(parents=True,exist_ok=True);temporary=out.with_suffix('.UZE.tmp')
    shutil.copyfile(args.base/'PUNCHOUT.UZE',temporary)
    assert hashlib.sha256(temporary.read_bytes()).hexdigest()==report['cartridge_sha256']
    temporary.replace(out);print('Published',str(out),'SHA256',report['cartridge_sha256'])

if __name__=='__main__':main()
