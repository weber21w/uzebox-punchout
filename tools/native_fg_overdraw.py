"""Retain hidden opponent pixels only where the compiled background restores them.

The SPI opponent row precedes the 77-clock background drawing slot. Keeping
covered pixels avoids baking Mac's moving mask into thousands of opponent rows.
Visible sprite pixels and pixels lacking a proven restoring store stay exact.
"""
from probe_native_mac_overflow import enemy_colors


def covered_foreground(rom,context,height,y,palette,background,background_colors,
                       visible,x,recipe,functions,scroll):
    stores={}
    if recipe:
        for fid,left in recipe['entries']:
            for at,color,lookup in functions[fid]['points']:
                stores[at+left+176-scroll]=color
    complete=enemy_colors(rom,context,height,y,palette,bytes(240))
    # Choose the full opponent's origin when all visible pixels still fit.
    # This keeps Mac's moving silhouette out of the row's byte alignment too.
    if complete:
        preferred=max(24,min(min(complete),151))
        visible_fits=not visible or preferred<=min(visible) and max(visible)<preferred+64
        restores_window=all(not(background[pos]&3) or stores.get(pos-8)==background_colors[background[pos]]
            for pos in range(preferred,preferred+64))
        if visible_fits and restores_window:x=preferred
    result=dict(visible);restored=left_clipped=0
    for position,color in complete.items():
        if position in visible or not x<=position<x+64:continue
        # enemy_colors has already resolved first-sprite ownership. The only
        # difference with a zero background is a behind-background pixel.
        assert background[position]&3,('Missing foreground without background priority',y,position)
        expected=background_colors[background[position]]
        if stores.get(position-8)==expected:
            result[position]=color;restored+=1
        else:left_clipped+=1
    return result,x,restored,left_clipped
