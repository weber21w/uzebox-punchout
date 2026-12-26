"""Original-ROM screen setup capture, shared by presentation exporters."""
from pathlib import Path
from extract_presentation_backgrounds import PpuMemory
from extract_palette_profiles import NES_RGB, rgb_to_uzebox332
from mini6502 import CPU
R=Path(__file__).resolve().parents[1]
rom=(R/'assets/punchout.nes').read_bytes()
prg,chr_rom=rom[16:131088],rom[131088:]
class Memory(PpuMemory):
    def __init__(self):
        super().__init__()
        self.banks = [0] * 4
        self[0xA000:] = prg[13 * 8192:]
        self[0x8000:0xA000] = prg[12 * 8192:13 * 8192]
        assert self[0xAF02:0xAF06] == bytes.fromhex('a901851f')
        # Offline setup: omit only the interrupt-driven wait.
        self[0xAF02:0xAF03] = b'\x60'
        self[0xAF04:0xAF05] = b'\x60'

    def __setitem__(self, key, value):
        if not isinstance(key, slice):
            if 0xA000 <= key < 0xB000:
                bank = value & 15
                self[0x8000:0xA000] = prg[bank * 8192:(bank + 1) * 8192]
                return
            if key in (0xB000, 0xC000, 0xD000, 0xE000):
                self.banks[(key - 0xB000) // 4096] = value & 31
                return
        if key == 0x2007 and 0x2000 <= self.ppu_address < 0x3000:
            addr=self.ppu_address
            nt=(addr-0x2000)//1024
            physical=(nt//2 if self[0x12]&1 else nt%2)
            self.ppu_address=0x2000+physical*1024+(addr&1023)
            super().__setitem__(key,value)
            self.ppu_address=addr+(32 if self[0x10]&4 else 1)
            return
        super().__setitem__(key, value)

def render(m, initial_high=0, sprites_only=False, crop=True, capture_mask=False):
    palette = bytearray(m[0x480:0x4A0])
    # $AF0B uploads all 32 bytes. NES $3F10/$14/$18/$1C mirror BG entries.
    for i in range(0, 16, 4):
        palette[i] = palette[i + 16]
    banks = m.banks.copy()
    banks[1] = m[0xA9] & 31  # NMI commits the sprite expander's bank shadow.
    # Sprite bank is committed from the NMI shadow.
    assert m[0x10] & 0x38 == 0x10, 'expected 8x8 sprites, high BG table'
    # Scroll is selected explicitly by each capture.
    pixels = bytearray(256 * 240)
    sprite_mask = bytearray(256 * 240) if capture_mask else None
    high = initial_high
    low = 1
    for y in range(240):
        bg = bytearray(256)
        sx_scroll=m[0x13]+256*m[0x14]
        sy_scroll=m[0x20]+240*m[0x21]
        wy=(y+sy_scroll)%480
        for column in range(34):
            wx=((sx_scroll//8)+column)*8%512
            logical=(wy//240)*2+wx//256
            physical=logical//2 if m[0x12]&1 else logical%2
            base=0x2000+physical*1024
            tx=(wx%256)//8;ty=(wy%240)//8
            tile=m.ppu[base+ty*32+tx]
            attr=m.ppu[base+960+(ty//4)*8+tx//4]
            pal=(attr>>(((ty&2)<<1)|(tx&2)))&3
            off=banks[2+high]*4096+tile*16+wy%8
            for dx in range(8):
                x=column*8+dx-(sx_scroll&7)
                if not 0<=x<256:continue
                bit=7-dx
                value=((chr_rom[off]>>bit)&1)|(((chr_rom[off+8]>>bit)&1)<<1)
                bg[x]=pal*4+value if value else 0
            if tile in (0xFD,0xFE):high=tile-0xFD
        if sprites_only: bg = bytearray(256)
        row = bytearray(bg)
        owned = bytearray(256)
        selected = [i for i in range(64) if 0 <= y - (m[0x200 + i * 4] + 1) < 8][:8]
        for i in selected:
            sy, tile, attr, sx = m[0x200 + i * 4:0x204 + i * 4]
            dy = y - sy - 1
            if attr & 0x80:
                dy = 7 - dy
            off = banks[low] * 4096 + tile * 16 + dy
            # MMC2 switches the low latch only on $0FD8/$0FE8 (row zero).
            # The triggering fetch still uses the old bank, as on the NES.
            if dy == 0 and tile in (0xFD, 0xFE):low = tile - 0xFD
            for dx in range(8):
                x = sx + dx
                if x >= 256:
                    break
                bit = dx if attr & 0x40 else 7 - dx
                value = ((chr_rom[off] >> bit) & 1) | (((chr_rom[off + 8] >> bit) & 1) << 1)
                if not value or owned[x]:
                    continue
                owned[x] = 1
                if not (attr & 0x20 and bg[x] & 3):
                    row[x] = 16 + (attr & 3) * 4 + value
                    if capture_mask:sprite_mask[y*256+x]=1
        pixels[y * 256:(y + 1) * 256] = bytes(palette[v] & 63 for v in row)
    if not crop:return (bytes(pixels),bytes(sprite_mask)) if capture_mask else bytes(pixels)
    # Same central 240 columns as the fight demo, with NES overscan cropped.
    result=bytes(pixels[y * 256 + x] for y in range(8, 232) for x in range(8, 248))
    if capture_mask:return result,bytes(sprite_mask[y*256+x] for y in range(8,232) for x in range(8,248))
    return result


def profile_pixels(m):
    """Inset text before cropping; portraits and the central VS stay fixed."""
    pixels=bytearray(render(m,crop=False))
    for x0,x1,y0,y1,shift in ((0,120,0,120,9),(0,120,192,240,9),
                              (152,256,0,40,-9),(152,256,128,240,-9)):
        for y in range(y0,y1):
            at=y*256;row=bytes(pixels[at+x0:at+x1])
            pixels[at+x0:at+x1]=bytes([pixels[0]])*(x1-x0)
            pixels[at+x0+shift:at+x1+shift]=row
    return bytes(pixels[y*256+x] for y in range(8,232) for x in range(8,248))
