"""Verify full-roster RGB rows and shared crowd/body palette coexistence."""
import hashlib,json,struct
from pathlib import Path
from probe_128k_round_buffers import ROOT,resource
from probe_128k_handoff_prep import pose_pixels
from prototype_128k_fight import unpack_padded
from resident_lz import unpack
from roster_triplet_codec import build

def main():
 c=(ROOT/'default/PUNCHOUT.UZE').read_bytes();reports=[];out=ROOT/'build/128k-triplets';out.mkdir(exist_ok=True)
 for m in range(14):
  f=resource(c,m);cw=resource(c,96+m);n,h=struct.unpack_from('<HB',f,10);rows=[];origins=[]
  assert cw[8]==n and cw[9]==h
  for p in range(n):
   b=pose_pixels(f,p)
   rows.extend(bytes(f[48+v] for x in b[y*32:y*32+32] for v in (x>>4,x&15)) for y in range(h))
   origins.extend(b[h*32:])
  a=struct.unpack_from('<I',f,44)[0]-32768;common=unpack_padded(f[a:],f[20]*256)
  rows.extend(bytes(f[48+v] for x in common[19024+y*32:19056+y*32] for v in (x>>4,x&15)) for y in range(104));origins.extend([44]*104)
  ring_at=struct.unpack_from('<I',f,40)[0]-32768;size,blocks=struct.unpack_from('<HH',f,ring_at)
  ring=unpack(f[ring_at+4:ring_at+size],blocks*256);assert min(ring[:6400])>=64
  try:
   encoded,tables,r=build(f,cw,rows,align_blue=True)
   atlas=(ROOT/f'build/128k-triplet-atlas/fight-{m:02}.bin').read_bytes()
   extra=struct.unpack_from('<I',atlas,32768+36)[0]
   table_at=struct.unpack_from('<I',atlas,extra+316)[0]
   assert atlas[table_at:table_at+768]==b''.join(tables)
   base=512+n*32+3840;start=r['mutable_start']
   for profile in range(cw[10]):
    upper=cw[base+profile*896+704:base+profile*896+896]
    active=bytearray(tables[0]);active[64:]=upper;saved=active[start:start+36]
    active[start:start+36]=bytes(f[48+(i//6)] for i in range(36))
    for row,(phase,codes) in encoded.items():
     rebuilt=bytes((active,tables[1],tables[2])[k][code] for code in codes[:-1] for k in range(3))+bytes([codes[-1]^f[48]])+bytes([f[48]])*2
     canvas=bytearray([f[48]])*192;expected=bytearray(canvas)
     canvas[64-phase:128-phase]=rebuilt[:64];expected[64:128]=row
     assert canvas==expected
    active[start:start+36]=saved;assert active[64:]==upper
   for row,origin in zip(rows,origins):
    phase,codes=encoded[row];assert 0<=origin-phase<128
    rebuilt=bytes(tables[k][code] for code in codes[:-1] for k in range(3))+bytes([codes[-1]^f[48]])+bytes([f[48]])*2
    for dx in struct.unpack('bb',f[16:18]):
     expected=bytearray([f[48]])*224;actual=bytearray(expected)
     at=origin+dx+16;expected[at:at+64]=row
     at-=phase;actual[at:at+64]=rebuilt[:64]
     assert len(expected)==len(actual)==224 and actual==expected
   # Actual serialized font commands keep their fixed screen origins.
   for y,row in enumerate(rows[-104:]):
    lo,hi,flags=atlas[extra+y*3:extra+y*3+3]
    at=lo+(hi<<8)+((flags>>7)<<16);codes=atlas[at:at+22]
    rebuilt=bytes(tables[k][code] for code in codes[:-1] for k in range(3))+bytes([codes[-1]^f[48]])
    expected=bytearray([f[48]])*224;actual=bytearray(expected)
    origin=120 if y<96 else 44
    expected[origin+16:origin+80]=row
    origin=(flags&127)+16;actual[origin:origin+64]=rebuilt
    assert actual==expected
   r.update(match=m,poses=n,verified_rows=n*h+104,unique_rows=len(encoded),profiles=cw[10],storage_verified=True,scanline_timing_verified=False)
   (out/f'{m:02}-tables.bin').write_bytes(b''.join(tables))
   (out/f'{m:02}.json').write_text(json.dumps(r,indent=2)+'\n');reports.append(r)
   print(json.dumps(r),flush=True)
  except AssertionError as e:
   r=dict(match=m,storage_verified=False,error=str(e));reports.append(r);print(json.dumps(r),flush=True)
 report=dict(passed=all(r['storage_verified'] for r in reports),matches=reports,source_cartridge_sha256=hashlib.sha256(c).hexdigest(),runtime_integrated=False,scanline_timing_verified=False)
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');assert report['passed']
if __name__=='__main__':main()
