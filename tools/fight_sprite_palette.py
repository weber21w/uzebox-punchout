"""Steady fight sprite colors, after the ROM entrance palette transition."""
from extract_palette_profiles import read_fight_profiles, NES_RGB, rgb_to_uzebox332

def fight_sprite_palette(prg, match):
    palette=list(read_fight_profiles(prg)[match].masked[16:32])
    if match in (3,10):
        # Flamenco's rose/entrance palette becomes normal skin and white.
        # FCEUX live $3F1D/$3F1E: $26/$30 after the entrance.
        palette[13:15]=palette[1:3]
    return [rgb_to_uzebox332(NES_RGB[c]) for c in palette]
