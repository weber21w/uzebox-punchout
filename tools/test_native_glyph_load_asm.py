#!/usr/bin/env python3
"""Differential raw shadow loads, palette extraction, NULLs and owned aliases."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace('-u,PO_NativeGlyph_SelectExtended,-u,PO_NativeGlyph_LineStateExtended',
            '-u,PO_NativeGlyph_SelectExtended,-u,PO_NativeGlyph_LineStateExtended,-u,PO_NativeGlyph_Load')
    replace('        if entry!=\'PO_TableReset\':',"        if entry=='PO_NativeGlyph_Load':final[25]=0\n        if entry!='PO_TableReset':")
    replace('def case(match,mode,glyph,raw,label,image=None,line=None,fault=False):',
            'def case(match,mode,glyph,raw,label,image=None,line=None,fault=False,load=None,alias=None):')
    replace('            if line is not None:', '''            if load is not None:
                entry='PO_NativeGlyph_Load';args.update({22:load,20:WORK&255,21:WORK>>8})
                if alias is not None:
                    at=WORK+alias;mem[at:at+9]=glyph;args.update({24:at&255,25:at>>8})
                if label=='null-glyph':args.update({24:0,25:0})
                if label=='null-scratch':args.update({20:0,21:0})
            elif line is not None:''')
    begin=source.index('    keys=json.loads(')
    end=source.index('    for path in (Path(__file__),',begin)
    source=source[:begin]+'''    def glyph(actor):
        return struct.pack('<HHBBBBB',rng.randrange(65536),rng.randrange(65536),rng.randrange(256),rng.randrange(256),rng.randrange(256),actor,rng.randrange(256))
    raw=bytes((165,))*34
    for match in range(14):
        for actor in (0,1):
            for band in range(256):
                case(match,0,glyph(actor),raw,'all-bands',load=band,fault=match==11 and band in (17,18,24,27))
        print('PASS raw glyph load image',match,flush=True)
    for _ in range(4096):
        match=rng.randrange(14);image=bytearray(images[match]);image[7962:8173]=bytes(rng.randrange(256) for _ in range(211))
        actor=rng.randrange(2);band=rng.choice(list(range(11,28))+[24,0,255])
        case(match,0,glyph(actor),bytes(rng.randrange(256) for _ in range(34)),'seeded-shadow',load=band,image=bytes(image),fault=_%257==0)
    for actor in (2,255):
        for band in range(256):case(11,0,glyph(actor),raw,'invalid-actor',load=band)
    for actor in (0,1):
        for band in (0,11,17,18,19,22,24,27,28,255):
            for label in ('null-glyph','null-scratch'):case(11,0,glyph(actor),raw,label,load=band)
    for actor,bands in ((0,(17,18,19,24,27)),(1,(17,18,19,24))):
        for band in bands:
            for alias in range(26):case(11,0,glyph(actor),raw,'glyph-scratch-alias',load=band,alias=alias)
    bind(ROOT/'tools/test_native_glyph_load_asm.py')
'''+source[end:]
    replace('all_catalog_keys_all14images=True,','all_catalog_keys_all14images=False,all256bands_all14images_both_actors=True,owned_glyph_scratch_aliases=True,')
    replace('mutated_catalog_cases=512,seeded_strip_cases=4096,','mutated_catalog_cases=0,seeded_strip_cases=0,seeded_shadow_cases=4096,')
    replace("'PASS shared glyph C/ASM'","'PASS raw glyph load C/ASM'")
    return source

if __name__=='__main__':
    base=ROOT/'tools/test_native_glyph_select_asm.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
