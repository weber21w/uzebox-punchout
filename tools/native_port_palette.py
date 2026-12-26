"""Project original opponent colors through the port's existing fixed palette.

The released opponent atlas descends from a quantized POR3 palette. Native
movement must preserve that artwork's colors, while retaining the original
OAM masks/priority and keeping Mac/referee colors separate.
"""
from functools import lru_cache
from pathlib import Path
import hashlib,struct
from probe_128k_handoff_prep import pose_pixels
from probe_128k_round_buffers import resource
from extract_chr_graphics import read_ines
from fight_sprite_palette import fight_sprite_palette

ROOT=Path(__file__).resolve().parents[1]


def rgb(value):return ((value&7)*255//7,((value>>3)&7)*255//7,(value>>6)*85)


@lru_cache(None)
def profile(match):
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes();fight=resource(cartridge,match)
    count,height=struct.unpack_from('<HB',fight,10);colors=set();rows=[]
    for pose in range(count):
        body=pose_pixels(fight,pose)
        for y in range(height):
            row=bytes(fight[48+v] for b in body[y*32:y*32+32] for v in (b>>4,b&15))
            rows.append(row);colors.update(row)
    rom=read_ines(ROOT/'assets/punchout.nes')
    # The atlas builder uses the steady fight palette, after Flamenco's
    # entrance has replaced the rose colors in sprite palette three. The
    # entrance palette would incorrectly project its green40 onto blue160
    # for Flamenco II and erase an opaque foreground pixel.
    source=bytes(fight_sprite_palette(rom.prg,match))
    # Exactly the same squared RGB332 distance used for supplementary port
    # poses in build_playable_assets.py; exact palette colors remain exact.
    ordered=[fight[48],*sorted(colors-{fight[48]})]
    mapping={c:min(ordered,key=lambda v:(sum((a-b)**2 for a,b in zip(rgb(v),rgb(c))),v)) for c in set(source)}
    assert mapping[fight[48]]==fight[48]
    assert all(mapping[c]!=fight[48] for c in source if c!=fight[48]), 'Projection erased an opaque color'
    return dict(mapping=mapping,colors=ordered,source_palette=list(source),
        port_palette=[mapping[c] for c in source],legacy_rows=rows,
        cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),
        fight_sha256=hashlib.sha256(fight).hexdigest())


def palette(match):
    p=profile(match);return bytes(p['port_palette'])
