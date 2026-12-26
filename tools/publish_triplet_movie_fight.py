"""Publish only the validated, explicitly scoped entrance/fight development UZE."""
import argparse,json,shutil
from report_triplet_movie_fight import BASE,ROOT,report,sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check-only',action='store_true');args=p.parse_args()
    validation=report()
    if args.check_only:print(json.dumps(validation,indent=2));return
    out=ROOT/'build/128k-current/entrance-fight-delivery';out.mkdir(exist_ok=True)
    target=out/'PORASTER.UZE';shutil.copyfile(BASE/'PORASTER.UZE',target)
    assert sha(target)==validation['cartridge_sha256']
    (out/'validation.json').write_text(json.dumps(validation,indent=2)+'\n')
    (out/'README.txt').write_text('PunchOut 128K entrance/fight development milestone\n\n'
        'Copy only PORASTER.UZE to the SD card and keep that filename.\n'
        'It is padded and contains its complete runtime payload. No data sidecars are needed.\n\n'
        'Scope: automatic Sandman round-two entrance, original field-469 fight handoff,\n'
        'physical controls and the complete bout. All resident punch types are linked.\n'
        'The entry state is a compiled fixture; the original UI/campaign is not connected.\n'
        'This is not the completed full-game 128K release.\n')
    print(str(target))


if __name__=='__main__':main()
