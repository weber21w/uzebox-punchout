"""Small LZ codec for a single pose descriptor block (maximum 453 bytes)."""
def pack(b):
 out=bytearray();lit=bytearray();i=0
 def flush():
  if lit:out.append(len(lit));out.extend(lit);lit.clear()
 while i<len(b):
  best=0;dist=0
  for d in range(1,min(i,255)+1):
   n=0
   while n<130 and i+n<len(b) and b[i+n]==b[i+n-d]:n+=1
   if n>best:best=n;dist=d
  if best>=3:flush();out.extend((128+best-3,dist));i+=best
  else:
   lit.append(b[i]);i+=1
   if len(lit)==127:flush()
 flush();return bytes(out)
