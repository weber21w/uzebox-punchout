"""Package the gallery, declaring two 64 KiB SPI RAM banks."""
from pathlib import Path
import struct
import zlib
out=Path(__file__).resolve().parents[1]/'default/gallery'
data=(out/'PunchOutGallery.bin').read_bytes()
assert 0<len(data)<=61440
header=bytearray(512);header[:6]=b'UZEBOX';header[6]=1
struct.pack_into('<IH',header,8,len(data),2026)
title=b'PunchOut Animation Test';header[14:14+len(title)]=title
description=b'Start: pause. Left/Right: boxer. Select: restart.'
assert len(title)<=32 and len(description)<=64
header[339:339+len(description)]=description
header[403]=0  # Default peripherals: standard controller.
header[404]=0  # JAMMA disabled: no rotation or flips.
header[409]=2
struct.pack_into('<I',header,334,zlib.crc32(data))
target=out.parent/'PUNCHOUT-GALLERY.UZE'
target.write_bytes(header+data)
# Keep the runtime SD files next to the default target for virtual-SD emulators.
import shutil
for asset in (out.parent/'resident').glob('PO[0-9][0-9].DAT'):
    shutil.copyfile(asset, out.parent/asset.name)
print(target)
