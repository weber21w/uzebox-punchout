"""Semantic native row inputs. No capture, frame, or context IDs enter a key."""
import struct


def glyph_key(mac,referee,fine,mac_origin,referee_origin):
    assert 0<=mac<=512 and 0<=referee<=512 and 0<=fine<8
    return struct.pack('<HHBBB',mac,referee,fine,mac_origin if mac else 0,referee_origin if referee else 0)


def foreground_key(oam,height,low_fe,high_fe,y):
    """All port foreground sprite rows, in ownership order, with exact fields.

    Does not apply the NES eight-sprite limit: the existing port preserves all
    opponent sprites. Tile half is resolved; row phase plus vertical flip and
    the glyph key's fineY select the pattern row. This shares exact keys across
    neighboring scanlines. Hidden/offscreen entries have no effect.
    This key does not interpret patterns, approximate colors, or hash pixels.
    """
    assert len(oam)==256 and height in (8,16)
    result=bytearray()
    for index in range(3,64):
        sy,tile,attr,x=oam[index*4:index*4+4];top=sy+1
        if not top<=y<top+height or x>=240 or x+8<=16:continue
        row=y-top
        if attr&128:row=height-1-row
        bank=high_fe if height==16 and tile&1 else low_fe
        number=(tile&254)+row//8 if height==16 else tile
        phase=((row&7)+(y&7) if attr&128 else (row&7)-(y&7))&7
        result+=bytes((bank,number,phase,attr&0xE3,x))
    return bytes(result)


def plan_key(recipe,fragments,blank_fid):
    """Deduplicate drawing/SPI content, never an originating recipe number."""
    if recipe is None:return ((blank_fid,88),),None,False,False
    spi=recipe['spi']
    if spi:
        fragment,x=spi
        # Keep semantic pixel content and profile tag, not the source index.
        fragment=fragments[fragment]
        spi=(fragment['match'],tuple(fragment['pixels']),x)
    return (tuple(tuple(v) for v in recipe['entries']),spi,
            bool(recipe.get('spi_follows_scroll')),bool(recipe['direct_ko']))
