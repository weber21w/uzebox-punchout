"""Compare the completed punch-reaction display with the shipping capture."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image,ImageChops


def main():
    root=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('build',type=Path)
    p.add_argument('--reference',type=Path,default=root/'build/128k-current/defensive-references/body/punch-reaction.bmp')
    args=p.parse_args();actual=args.build/'punch-reaction.bmp'
    expected=Image.open(args.reference).convert('RGB');image=Image.open(actual).convert('RGB')
    assert image.size==expected.size and ImageChops.difference(image,expected).getbbox() is None,'Punch-reaction raster differs'
    report=dict(passed=True,checkpoint_update=40,width=image.width,height=image.height,pixels_compared=image.width*image.height,
        exact_raster_match=True,reference_rgb_sha256=hashlib.sha256(expected.tobytes()).hexdigest(),
        cartridge_sha256=hashlib.sha256((args.build/'PORASTER.UZE').read_bytes()).hexdigest())
    (args.build/'punch-frame-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
