"""Check packed resident files, sequence preservation and UZE header bounds."""
import hashlib,json,struct,zlib
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=root/'default/resident'
m=json.loads((out/'manifest.json').read_text());source=json.loads((root/'default/gallery/manifest.json').read_text())
steps=0
for p,old in zip(m['profiles'],source['profiles']):
    b=(out/p['file']).read_bytes();assert b[:4]==b'POR3'
    assert len(b)==struct.unpack_from('<I',b,4)[0]==p['bytes']
    assert len(b)%512==0 and len(b)+0x9000<=131072
    assert hashlib.sha256(b).hexdigest()==p['sha256']
    ns,nf,nt=struct.unpack_from('<HHH',b,24);nm=b[30]
    assert ns==len(old['poses'])==p['sequence_steps'] and nf==p['frames'] and nt==p['tiles']
    a,bm,em,mm,sq=struct.unpack_from('<5I',b,40)
    er=b[32:36];mr=b[36:40];ec=er[2]*er[3];mc=mr[2]*mr[3]
    assert a==512 and bm==a+nt*32 and em==bm+567*2 and mm==em+nf*ec*2 and sq==mm+nm*mc*2 and sq+ns*4<=len(b)
    assert ec<=240 and mc<=64
    for r in (er,mr):assert r[0]+r[2]<=21 and r[1]+r[3]<=27
    for offset,count in ((bm,567),(em,nf*ec),(mm,nm*mc)):
        assert all(v<nt for v in struct.unpack_from('<'+'H'*count,b,offset))
    for i,pose in enumerate(old['poses']):
        frame,ticks,reserved=struct.unpack_from('<HBB',b,sq+i*4)
        assert frame<nf and ticks==pose['duration_ticks'] and 0<ticks<=60 and reserved==0
    assert (root/'default'/p['file']).read_bytes()==b
    left=struct.unpack_from('<I',b,96)[0];count=b[100]
    assert sq+ns*4==left and 0<count<=10 and left+count*96<=len(b)
    assert all(v<count for v in b[101:128])
    steps+=ns
uze=(root/'default/PUNCHOUT.UZE').read_bytes()
assert uze[:6]==b'UZEBOX' and uze[403:405]==bytes(2) and uze[409]==2
assert struct.unpack_from('<I',uze,8)[0]==len(uze)-512
assert struct.unpack_from('<I',uze,334)[0]==zlib.crc32(uze[512:])
report={'opponents':len(m['profiles']),'sequence_entries':steps,'max_SPI_bytes':m['max_spi_used'],'total_SD_asset_bytes':m['total_asset_bytes'],'UZE_header_and_CRC':True}
(out/'asset-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
