from pathlib import Path
import struct,zlib,shutil,json,hashlib
root=Path(__file__).resolve().parents[1];out=root/'default/realtime';data=(out/'Realtime.bin').read_bytes()
assert len(data)<=61440
h=bytearray(512);h[:6]=b'UZEBOX';h[6]=1;h[409]=2
struct.pack_into('<IH',h,8,len(data),2026)
name=b'PunchOut 240 Single-file Demo';h[14:14+len(name)]=name
desc=b'14 boxers. Keep PUNCHOUT.UZE on SD. Start pause; Select reset.';assert len(desc)<=64;h[339:339+len(desc)]=desc
struct.pack_into('<I',h,334,zlib.crc32(data))
assets=sorted(out.glob('RT[0-9][0-9].DAT'))
assert len(assets)==14
# The loader flashes only header.pmemsize bytes. Resources are read by the
# running program from this same file on SD, after the 60 KiB program area.
directory=bytearray(512);directory[:4]=b'PRB1';directory[4]=len(assets)
payload=bytearray();entries=[]
for i,path in enumerate(assets):
 resource=path.read_bytes();assert resource[:4]==b'PRT2' and len(resource)%512==0
 assert struct.unpack_from('<I',resource,4)[0]==len(resource)
 sector=122+len(payload)//512
 struct.pack_into('<HH',directory,8+4*i,sector,len(resource)//512)
 entries.append({'source':path.name,'sector':sector,'bytes':len(resource),'sha256':hashlib.sha256(resource).hexdigest()})
 payload.extend(resource)
bundle=h+data+bytes(61440-len(data))+directory+payload
(out/'Realtime.UZE').write_bytes(bundle)
shutil.copyfile(out/'Realtime.UZE',out.parent/'PUNCHOUT.UZE')
(out/'bundle.json').write_text(json.dumps({'program_bytes':len(data),'file_bytes':len(bundle),'resources':entries},indent=2)+'\n')
print('Single-file demo:',out.parent/'PUNCHOUT.UZE',len(bundle),'bytes')
