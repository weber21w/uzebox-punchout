#!/usr/bin/env python3
"""Link grouped physical selection around the unchanged live producer."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    base=ROOT/'tools/build_native_immutable_renderer.py';source=base.read_text()
    before='    version=subprocess.check_output';assert source.count(before)==1
    source=source.replace(before,"    from generate_native_grouped_renderer import generate as grouped_sources\n    sources=grouped_sources(out,sources,bind)\n    bind(ROOT/'tools/build_native_grouped_renderer.py')\n"+before)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
if __name__=='__main__':main()
