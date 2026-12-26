#!/usr/bin/env python3
"""Repeat the full display oracle with exact optional glyph extension enabled.

The host extension reader supplies the immutable allocated catalog bytes.
Actual sparse-map/SPI consumption is a separate AVR gate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import test_native_display_glyphs as base

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,required=True)
    p.add_argument('--extension',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    manifest=json.loads(bind(a.extension/'validation.json'));assert manifest['passed'] and manifest['original_class_ids_preserved']
    for path,digest in manifest['source_bindings'].items():bind(Path(path),digest)
    ext=bind(a.extension/'glyphs-extension.bin')
    base.WRAPPER=base.WRAPPER.replace('PO_NativeGlyph_LineState(', 'PO_NativeGlyph_LineStateExtended(').replace(
        'PO_NativeGlyph_State(', 'PO_NativeGlyph_StateExtended(')
    base.WRAPPER='#include "PunchOutNativeGlyphExtend.c"\n'+base.WRAPPER
    base.WRAPPER+='\nstatic const u8 ext_data[]={'+','.join(map(str,ext))+'};\n'
    base.WRAPPER+='u8 PO_NativeGlyphExtension_Read(u16 at){if(at>=sizeof(ext_data)){error=1;return 0;}return ext_data[at];}\n'
    sys.argv=[sys.argv[0],'--captures',str(a.captures),'--catalog',str(a.extension),'--output',str(a.output)]
    base.main()
    path=a.output/'validation.json';report=json.loads(path.read_text());assert report['passed']
    assert report['missing_nonblank_classes']==0 and report['all_observed_glyph_assets_represented']
    for source in ('PunchOutNativeGlyphExtend.c','PunchOutNativeGlyphExtend.h','PunchOutNativeGlyphSelect.inc'):
        bind(ROOT/'src'/source)
    bind(Path(__file__))
    report['source_bindings'].update(bindings)
    for source,digest in report['source_bindings'].items():assert hashlib.sha256(Path(source).read_bytes()).hexdigest()==digest,source
    report.update(optional_extension_enabled=True,original_class_ids_preserved=True,original_classes=manifest['original_classes'],
        extension_classes=manifest['extension_classes'],host_extension_backend='immutable allocated catalog bytes',
        new_row_templates_supplied=False,actual_AVR_sparse_map_verified_by_separate_test=True)
    path.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
