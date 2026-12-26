"""Fixed-Huffman DEFLATE blocks, normalized to one final block for AVR."""
import zlib,bisect
LBASE=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258]
LEXTRA=[0]*8+[1]*4+[2]*4+[3]*4+[4]*4+[5]*4+[0]
DBASE=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577]
DEXTRA=[0]*4+sum(([i,i] for i in range(1,14)),[])
class Reader:
 def __init__(self,b):self.b=b;self.at=0
 def bits(self,n):
  v=0
  for i in range(n):v|=((self.b[self.at//8]>>(self.at%8))&1)<<i;self.at+=1
  return v
 def code(self,n):
  v=0
  for _ in range(n):v=v*2+self.bits(1)
  return v
 def symbol(self):
  v=self.code(7)
  if v<24:return v+256
  v=v*2+self.bits(1)
  if v<192:return v-48
  if v<200:return v+88
  return v*2+self.bits(1)-256
class Writer:
 def __init__(self):self.b=bytearray();self.v=0;self.n=0
 def bits(self,v,n):
  self.v|=v<<self.n;self.n+=n
  while self.n>=8:self.b.append(self.v&255);self.v>>=8;self.n-=8
 def code(self,v,n):self.bits(int(f'{v:0{n}b}'[::-1],2),n)
 def symbol(self,v):
  if v<144:self.code(v+48,8)
  elif v<256:self.code(v+256,9)
  elif v<280:self.code(v-256,7)
  else:self.code(v-88,8)
 def finish(self):
  if self.n:self.b.append(self.v)
  return bytes(self.b)
def pack(data,w=15):
 c=zlib.compressobj(9,zlib.DEFLATED,-w,9,zlib.Z_FIXED);source=c.compress(data)+c.flush();r=Reader(source);out=Writer();out.bits(3,3)
 while True:
  final=r.bits(1);kind=r.bits(2)
  if kind==0:
   r.at=(r.at+7)&~7;n=r.bits(16);assert r.bits(16)==(n^65535)
   for _ in range(n):out.symbol(r.bits(8))
  else:
   assert kind==1
   while True:
    s=r.symbol()
    if s==256:break
    out.symbol(s)
    if s>256:
     i=s-257;out.bits(r.bits(LEXTRA[i]),LEXTRA[i]);d=r.code(5);out.code(d,5);out.bits(r.bits(DEXTRA[d]),DEXTRA[d])
  if final:break
 out.symbol(256);result=out.finish();assert zlib.decompress(result,-15)==data;return result
def verify_inplace(data,source,destination,expected):
 r=Reader(data);assert r.bits(3)==3;out=bytearray();minimum=131072
 while True:
  s=r.symbol()
  if s==256:break
  if s<256:values=[s]
  else:
   i=s-257;n=LBASE[i]+r.bits(LEXTRA[i]);i=r.code(5);d=DBASE[i]+r.bits(DEXTRA[i])
   # The source index advances as each overlapping byte is produced.
   values=[]
   for j in range(n):values.append(out[len(out)+j-d] if j<d else values[j-d])
  for v in values:
   out.append(v)
   if len(out)%256==0:
    unread=source+min(len(data),((r.at+7)//8+255)//256*256)
    if unread<source+len(data):assert destination+len(out)<=unread,(len(out),unread)
    minimum=min(minimum,unread-(destination+len(out)))
 assert out==expected
 return minimum
