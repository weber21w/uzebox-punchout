"""Execute the tested C command builder before an isolated raster call.

The foreground/key/erase fixture remains host work. This adapter only supplies
exact operands to the physical-stack AVR command-building and skew functions.
"""
import hashlib,json,struct
from pathlib import Path
from pose_avr_test_cpu import load,run


class CommandCPU:
    def __init__(self,folder):
        folder=Path(folder);path=folder/'validation.json';report=json.loads(path.read_text())
        assert report['passed'] and report['physical_AVR_stack'] and report['prefetch_one_row_skew_verified']
        self.bindings=dict(report['source_bindings'])
        self.bindings[str(path.resolve())]=hashlib.sha256(path.read_bytes()).hexdigest()
        for name,digest in self.bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
        self.program,self.symbols=load(folder/'command.elf');self.flash=(folder/'command.bin').read_bytes().ljust(65536,b'\0')
        self.bindings[str((folder/'command.bin').resolve())]=hashlib.sha256((folder/'command.bin').read_bytes()).hexdigest()
        self.memory=bytearray(65536);self.memory[0x5d]=255;self.memory[0x5e]=16
        self.builds=self.records=self.clocks=self.maximum=0

    def call(self,name,registers):
        value,clocks,_,_,_=run(self.program,self.symbols[name],self.memory,0,0,0,0,
            registers=registers,flash=self.flash,hardware_stack=True,max_steps=100000)
        assert self.memory[0x5d]|self.memory[0x5e]<<8==0x10ff
        self.clocks+=clocks;self.maximum=max(self.maximum,clocks)
        return value

    def build(self,program,blank,origin,scroll,tired,fallback):
        wire=program+struct.pack('<H3B',blank,origin,scroll,tired)+fallback
        assert len(wire)==24
        self.memory[0x700:0x718]=wire;self.memory[0x7ff:0x80a]=b'\xa5'*11
        ok=self.call('test_command',{24:0,25:7,22:0,23:8})
        assert self.memory[0x700:0x718]==wire and self.memory[0x7ff]==self.memory[0x809]==165
        self.builds+=1
        return bytes(self.memory[0x800:0x809]) if ok else None

    def record(self,current,previous):
        assert len(current)==len(previous)==9
        self.memory[0x900:0x912]=current+previous;self.memory[0x7ff:0x80a]=b'\xa5'*11
        assert self.call('PO_NativeRowCommand_Record',{24:0,25:9,22:9,23:9,20:0,21:8})
        assert self.memory[0x900:0x912]==current+previous and self.memory[0x7ff]==self.memory[0x809]==165
        self.records+=1;return bytes(self.memory[0x800:0x809])
