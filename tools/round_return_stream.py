"""Read the patch stream used by buffered round returns."""
import struct

from compact_bout_intros import packed_length
from resident_lz import unpack


def commands(raw):
 resident=raw[260:264] in (b'DBR3',b'DBR4')
 if resident:
  start=struct.unpack_from('<H',raw,256)[0];size=struct.unpack_from('<H',raw,270)[0]*256
  stream=unpack(raw[start:start+packed_length(raw[start:],size)],size);at=0
 else:stream=raw;at=131072
 while True:
  due=struct.unpack_from('<H',stream,at)[0];at+=2;previous=0
  while True:
   if resident:
    n=stream[at];at+=1
    if n in (0,255):dst=65531 if n==0 else 65534;p=None
    else:
     dst=(previous+struct.unpack_from('<H',stream,at)[0])&65535;at+=2
     p=stream[at:at+n];at+=n;previous=(dst+n)&65535
   else:
    dst=struct.unpack_from('<H',stream,at)[0];at+=2;p=None
    if dst not in (65531,65534):
     n,src=struct.unpack_from('<BH',stream,at);at+=3;p=raw[65536+src:65536+src+n]
   yield due,dst,p
   if dst==65534:return
   if dst==65531:break
