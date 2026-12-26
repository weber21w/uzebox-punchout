"""Byte-oriented LZ: eight flag bits, literals, and 14-bit match distances.
Matches of length 3..5 use two bytes; 6..258 use three. No pixel quantization.
The offline fixed-DEFLATE parser supplies matches; AVR does not decode Huffman.
"""
import struct
from resident_deflate import Reader,LBASE,LEXTRA,DBASE,DEXTRA,pack as deflate

def _convert(data):
 r=Reader(data);assert r.bits(3)==3;tokens=[]
 while True:
  s=r.symbol()
  if s==256:break
  if s<256:tokens.append((0,bytes([s])))
  else:
   i=s-257;n=LBASE[i]+r.bits(LEXTRA[i]);i=r.code(5);d=DBASE[i]+r.bits(DEXTRA[i]);assert d<=16384
   b=struct.pack('<H',(d-1)|(min(n-3,3)<<14))
   if n>=6:b+=bytes([n-6])
   tokens.append((1,b))
 out=bytearray()
 for a in range(0,len(tokens),8):
  group=tokens[a:a+8];out.append(sum(t[0]<<i for i,t in enumerate(group)))
  for _,b in group:out+=b
 return bytes(out)

def _optimal(data,w,window_bytes=None):
 from collections import defaultdict,deque
 size=len(data);length=[0]*size;distance=[0]*size;chains=defaultdict(deque);window=window_bytes or (1<<min(w,14))
 for i in range(size-2):
  key=data[i:i+3];chain=chains[key]
  while chain and chain[0]<i-window:chain.popleft()
  limit=min(258,size-i);best=2;best_d=0
  for j in reversed(chain):
   if best==limit:break
   if data[j+best]!=data[i+best] or data[j:j+best+1]!=data[i:i+best+1]:continue
   lo=best+1;hi=limit
   while lo<hi:
    mid=(lo+hi+1)//2
    if data[j:j+mid]==data[i:i+mid]:lo=mid
    else:hi=mid-1
   best=lo;best_d=i-j
  chain.append(i)
  if best_d:length[i]=best;distance[i]=best_d
 cost=[0]*(size+1);steps=[1]*size
 for i in range(size-1,-1,-1):
  best=9+cost[i+1];step=1
  for n in range(3,length[i]+1):
   v=(17 if n<6 else 25)+cost[i+n]
   if v<=best:best=v;step=n
  cost[i]=best;steps[i]=step
 tokens=[];i=0
 while i<size:
  n=steps[i]
  if n==1:tokens.append((0,data[i:i+1]))
  else:
   payload=struct.pack('<H',distance[i]-1|(min(n-3,3)<<14))
   if n>=6:payload+=bytes((n-6,))
   tokens.append((1,payload))
  i+=n
 out=bytearray()
 for i in range(0,len(tokens),8):
  group=tokens[i:i+8];out.append(sum(t[0]<<j for j,t in enumerate(group)))
  for _,payload in group:out+=payload
 return bytes(out)

def pack(data,w=14):
 data=bytes(data)
 baseline=_convert(deflate(data,min(w,14)))
 candidate=_optimal(data,w)
 result=min((baseline,candidate),key=len)
 assert unpack(result,len(data))==data
 return result


def unpack(data,size,source=None,destination=32768,read_ahead=0):
 out=bytearray();at=0;minimum=131072
 while len(out)<size:
  flags=data[at];at+=1
  for bit in range(8):
   if len(out)==size:break
   if flags&(1<<bit):
    token=int.from_bytes(data[at:at+2],'little');at+=2;distance=(token&16383)+1;n=(token>>14)+3
    if n==6:n+=data[at];at+=1
    assert distance<=len(out)
    values=[]
    for j in range(n):values.append(out[len(out)+j-distance] if j<distance else values[j-distance])
   else:values=[data[at]];at+=1
   for value in values:
    out.append(value)
    if source is not None and len(out)%256==0:
     unread=source+min(len(data),((at+255)//256)*256+read_ahead)
     if unread<source+len(data):assert destination+len(out)<=unread,(len(out),unread)
     minimum=min(minimum,unread-destination-len(out))
 assert len(out)==size and at==len(data),(len(out),size,at,len(data))
 return bytes(out) if source is None else (bytes(out),minimum)

def verify_inplace(data,source,destination,expected):
 out,margin=unpack(data,len(expected),source,destination,read_ahead=256);assert out==expected
 return margin
