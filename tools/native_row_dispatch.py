"""Host bridge from native C semantic inputs to strict compiled row plans.

Used to execute the selector's output on the actual raster. The lookup program
is not yet allocated/decoded on AVR. No capture index is accepted by this API.
"""
import ctypes as C,hashlib,json
from pathlib import Path
from build_native_tile_storage import shadow_addresses


class RowSource(C.Structure):
    _fields_=[('oam',C.POINTER(C.c_ubyte)),*[(name,C.c_ubyte) for name in ('y','height','low','high','match','scroll')]]


class Dispatch:
    def __init__(self,folder,catalog):
        folder=Path(folder);report=json.loads((folder/'validation.json').read_text());assert report['passed']
        for name,digest in report['output_sha256'].items():
            assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest,('Stale dispatch output',name)
        for path,digest in report['source_bindings'].items():
            assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,('Stale dispatch input',path)
        self.groups={bytes.fromhex(g['key']):(g['default'],{bytes.fromhex(v['key']):v['plan'] for v in g['guards']})
            for g in json.loads((folder/'groups.json').read_text())}
        self.plans=json.loads((folder/'plans.json').read_text());self.positions=shadow_addresses()
        self.lib=C.CDLL(str((folder/'state.so').resolve()));ptr=C.POINTER(C.c_ubyte)
        self.classify=self.lib.test_state;self.classify.argtypes=[ptr,ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_ubyte,ptr];self.classify.restype=C.c_uint16
        self.key=self.lib.PO_NativeRow_Key;self.key.argtypes=[ptr,C.c_uint16,C.c_uint16,C.c_ubyte,C.c_ubyte,C.c_ubyte];self.key.restype=C.c_ubyte
        self.foreground=self.lib.PO_NativeRow_Foreground;self.foreground.argtypes=[C.POINTER(RowSource),ptr,C.c_uint16];self.foreground.restype=C.c_uint16
        data=(Path(catalog)/'glyphs.bin').read_bytes();self.catalog=(C.c_ubyte*len(data)).from_buffer_copy(data)
        self.shadow=(C.c_ubyte*211)();self.oam=(C.c_ubyte*256)();self.result=(C.c_ubyte*39)()
        self.row_key=(C.c_ubyte*7)();self.fg_key=(C.c_ubyte*307)()

    def frame(self,ppu,oam,height,low,bank,match,top_scroll,scroll):
        assert height==8,'Current dispatch geometry is verified only for8px Joe/Kaiser'
        assert len(ppu)==2048 and len(oam)==256
        self.shadow[:]=bytes(ppu[address-0x2000] for address in self.positions);self.oam[:]=oam
        source=RowSource(self.oam,80,height,low,bank,match,scroll);glyphs={};rows={}
        for y in range(80,224):
            band=y//8;g=[]
            for actor in (0,1):
                valid=11<=band<=27 if not actor else 17<=band<=22 or band==24
                if not valid:g.append((0,0));continue
                if (actor,band) not in glyphs:
                    viewport=top_scroll if band==11 else scroll
                    gid=self.classify(self.shadow,self.catalog,actor,band,bank,viewport,255,self.result)
                    assert gid<65534,('Unknown native glyph',actor,band,gid)
                    glyphs[actor,band]=(gid,self.result[2])
                g.append(glyphs[actor,band])
            assert self.key(self.row_key,g[0][0],g[1][0],y,g[0][1],g[1][1])==7
            source.y=y;length=self.foreground(C.byref(source),self.fg_key,307);assert length!=65535
            key=bytes(self.row_key);fg=bytes(self.fg_key[:length]);assert key in self.groups,('Unknown native row key',y,key.hex())
            default,guards=self.groups[key];pid=guards.get(fg,default)
            assert pid is not None,('Unknown native foreground row',y,key.hex(),fg.hex())
            rows[y]=dict(self.plans[pid],native_key=key.hex())
        return rows
