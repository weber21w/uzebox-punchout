#!/usr/bin/env python3
"""Small official-opcode 6502 interpreter for deterministic ROM extraction tools.

This is intentionally limited to the official NMOS 6502 instruction set used by
the Punch-Out!! fixed-bank graphics expanders. It is not a cycle-accurate NES
emulator and does not emulate PPU/APU/MMC2 side effects.
"""

from __future__ import annotations

class CPU:
    def __init__(self, mem):
        self.m=mem; self.a=self.x=self.y=0; self.sp=0xfd; self.pc=0; self.p=0x24; self.cycles=0; self.depth=0
    C=1;Z=2;I=4;D=8;B=16;U=32;V=64;N=128
    def rd(self,a): return self.m[a&0xffff]
    def wr(self,a,v): self.m[a&0xffff]=v&255
    def fetch(self): v=self.rd(self.pc); self.pc=(self.pc+1)&0xffff; return v
    def push(self,v): self.wr(0x100+self.sp,v); self.sp=(self.sp-1)&255
    def pop(self): self.sp=(self.sp+1)&255; return self.rd(0x100+self.sp)
    def setnz(self,v):
        self.p=(self.p & ~(self.N|self.Z)) | (self.Z if (v&255)==0 else 0) | (self.N if v&0x80 else 0); return v&255
    def addr_zp(self): return self.fetch()
    def addr_zpx(self): return (self.fetch()+self.x)&255
    def addr_zpy(self): return (self.fetch()+self.y)&255
    def addr_abs(self): lo=self.fetch(); return lo|(self.fetch()<<8)
    def addr_abx(self): return (self.addr_abs()+self.x)&0xffff
    def addr_aby(self): return (self.addr_abs()+self.y)&0xffff
    def addr_inx(self): z=(self.fetch()+self.x)&255; return self.rd(z)|(self.rd((z+1)&255)<<8)
    def addr_iny(self): z=self.fetch(); return ((self.rd(z)|(self.rd((z+1)&255)<<8))+self.y)&0xffff
    def adc(self,v):
        c=1 if self.p&self.C else 0; s=self.a+v+c; r=s&255
        self.p=(self.p&~(self.C|self.V)) | (self.C if s>255 else 0) | (self.V if (~(self.a^v)&(self.a^r)&0x80) else 0)
        self.a=self.setnz(r)
    def sbc(self,v): self.adc(v^255)
    def cmp(self,r,v):
        d=(r-v)&0x1ff; self.p=(self.p&~self.C)|(self.C if r>=v else 0); self.setnz(d&255)
    def branch(self,cond):
        o=self.fetch(); o=o-256 if o&128 else o
        if cond: self.pc=(self.pc+o)&0xffff
    def asl(self,v): self.p=(self.p&~self.C)|(self.C if v&0x80 else 0); return self.setnz((v<<1)&255)
    def lsr(self,v): self.p=(self.p&~self.C)|(self.C if v&1 else 0); return self.setnz(v>>1)
    def rol(self,v): c=1 if self.p&self.C else 0; self.p=(self.p&~self.C)|(self.C if v&0x80 else 0); return self.setnz(((v<<1)|c)&255)
    def ror(self,v): c=0x80 if self.p&self.C else 0; self.p=(self.p&~self.C)|(self.C if v&1 else 0); return self.setnz((v>>1)|c)
    def step(self):
        pc0=self.pc; op=self.fetch()
        # loads
        if op==0xA9:self.a=self.setnz(self.fetch())
        elif op==0xA5:self.a=self.setnz(self.rd(self.addr_zp()))
        elif op==0xB5:self.a=self.setnz(self.rd(self.addr_zpx()))
        elif op==0xAD:self.a=self.setnz(self.rd(self.addr_abs()))
        elif op==0xBD:self.a=self.setnz(self.rd(self.addr_abx()))
        elif op==0xB9:self.a=self.setnz(self.rd(self.addr_aby()))
        elif op==0xA1:self.a=self.setnz(self.rd(self.addr_inx()))
        elif op==0xB1:self.a=self.setnz(self.rd(self.addr_iny()))
        elif op==0xA2:self.x=self.setnz(self.fetch())
        elif op==0xA6:self.x=self.setnz(self.rd(self.addr_zp()))
        elif op==0xB6:self.x=self.setnz(self.rd(self.addr_zpy()))
        elif op==0xAE:self.x=self.setnz(self.rd(self.addr_abs()))
        elif op==0xBE:self.x=self.setnz(self.rd(self.addr_aby()))
        elif op==0xA0:self.y=self.setnz(self.fetch())
        elif op==0xA4:self.y=self.setnz(self.rd(self.addr_zp()))
        elif op==0xB4:self.y=self.setnz(self.rd(self.addr_zpx()))
        elif op==0xAC:self.y=self.setnz(self.rd(self.addr_abs()))
        elif op==0xBC:self.y=self.setnz(self.rd(self.addr_abx()))
        # stores
        elif op==0x85:self.wr(self.addr_zp(),self.a)
        elif op==0x95:self.wr(self.addr_zpx(),self.a)
        elif op==0x8D:self.wr(self.addr_abs(),self.a)
        elif op==0x9D:self.wr(self.addr_abx(),self.a)
        elif op==0x99:self.wr(self.addr_aby(),self.a)
        elif op==0x81:self.wr(self.addr_inx(),self.a)
        elif op==0x91:self.wr(self.addr_iny(),self.a)
        elif op==0x86:self.wr(self.addr_zp(),self.x)
        elif op==0x96:self.wr(self.addr_zpy(),self.x)
        elif op==0x8E:self.wr(self.addr_abs(),self.x)
        elif op==0x84:self.wr(self.addr_zp(),self.y)
        elif op==0x94:self.wr(self.addr_zpx(),self.y)
        elif op==0x8C:self.wr(self.addr_abs(),self.y)
        # transfer
        elif op==0xAA:self.x=self.setnz(self.a)
        elif op==0xA8:self.y=self.setnz(self.a)
        elif op==0x8A:self.a=self.setnz(self.x)
        elif op==0x98:self.a=self.setnz(self.y)
        elif op==0xBA:self.x=self.setnz(self.sp)
        elif op==0x9A:self.sp=self.x
        # inc/dec
        elif op==0xE8:self.x=self.setnz((self.x+1)&255)
        elif op==0xC8:self.y=self.setnz((self.y+1)&255)
        elif op==0xCA:self.x=self.setnz((self.x-1)&255)
        elif op==0x88:self.y=self.setnz((self.y-1)&255)
        elif op in (0xE6,0xF6,0xEE,0xFE):
            ad={0xE6:self.addr_zp,0xF6:self.addr_zpx,0xEE:self.addr_abs,0xFE:self.addr_abx}[op](); self.wr(ad,self.setnz((self.rd(ad)+1)&255))
        elif op in (0xC6,0xD6,0xCE,0xDE):
            ad={0xC6:self.addr_zp,0xD6:self.addr_zpx,0xCE:self.addr_abs,0xDE:self.addr_abx}[op](); self.wr(ad,self.setnz((self.rd(ad)-1)&255))
        # logic
        elif op in (0x29,0x25,0x35,0x2D,0x3D,0x39,0x21,0x31):
            if op==0x29:v=self.fetch()
            else:v=self.rd({0x25:self.addr_zp,0x35:self.addr_zpx,0x2D:self.addr_abs,0x3D:self.addr_abx,0x39:self.addr_aby,0x21:self.addr_inx,0x31:self.addr_iny}[op]())
            self.a=self.setnz(self.a&v)
        elif op in (0x09,0x05,0x15,0x0D,0x1D,0x19,0x01,0x11):
            if op==0x09:v=self.fetch()
            else:v=self.rd({0x05:self.addr_zp,0x15:self.addr_zpx,0x0D:self.addr_abs,0x1D:self.addr_abx,0x19:self.addr_aby,0x01:self.addr_inx,0x11:self.addr_iny}[op]())
            self.a=self.setnz(self.a|v)
        elif op in (0x49,0x45,0x55,0x4D,0x5D,0x59,0x41,0x51):
            if op==0x49:v=self.fetch()
            else:v=self.rd({0x45:self.addr_zp,0x55:self.addr_zpx,0x4D:self.addr_abs,0x5D:self.addr_abx,0x59:self.addr_aby,0x41:self.addr_inx,0x51:self.addr_iny}[op]())
            self.a=self.setnz(self.a^v)
        # arithmetic
        elif op in (0x69,0x65,0x75,0x6D,0x7D,0x79,0x61,0x71):
            if op==0x69:v=self.fetch()
            else:v=self.rd({0x65:self.addr_zp,0x75:self.addr_zpx,0x6D:self.addr_abs,0x7D:self.addr_abx,0x79:self.addr_aby,0x61:self.addr_inx,0x71:self.addr_iny}[op]())
            self.adc(v)
        elif op in (0xE9,0xE5,0xF5,0xED,0xFD,0xF9,0xE1,0xF1):
            if op==0xE9:v=self.fetch()
            else:v=self.rd({0xE5:self.addr_zp,0xF5:self.addr_zpx,0xED:self.addr_abs,0xFD:self.addr_abx,0xF9:self.addr_aby,0xE1:self.addr_inx,0xF1:self.addr_iny}[op]())
            self.sbc(v)
        # compare
        elif op in (0xC9,0xC5,0xD5,0xCD,0xDD,0xD9,0xC1,0xD1):
            if op==0xC9:v=self.fetch()
            else:v=self.rd({0xC5:self.addr_zp,0xD5:self.addr_zpx,0xCD:self.addr_abs,0xDD:self.addr_abx,0xD9:self.addr_aby,0xC1:self.addr_inx,0xD1:self.addr_iny}[op]())
            self.cmp(self.a,v)
        elif op in (0xE0,0xE4,0xEC):
            v=self.fetch() if op==0xE0 else self.rd(self.addr_zp() if op==0xE4 else self.addr_abs()); self.cmp(self.x,v)
        elif op in (0xC0,0xC4,0xCC):
            v=self.fetch() if op==0xC0 else self.rd(self.addr_zp() if op==0xC4 else self.addr_abs()); self.cmp(self.y,v)
        # shifts accum/mem
        elif op==0x0A:self.a=self.asl(self.a)
        elif op==0x4A:self.a=self.lsr(self.a)
        elif op==0x2A:self.a=self.rol(self.a)
        elif op==0x6A:self.a=self.ror(self.a)
        elif op in (0x06,0x16,0x0E,0x1E):
            ad={0x06:self.addr_zp,0x16:self.addr_zpx,0x0E:self.addr_abs,0x1E:self.addr_abx}[op](); self.wr(ad,self.asl(self.rd(ad)))
        elif op in (0x46,0x56,0x4E,0x5E):
            ad={0x46:self.addr_zp,0x56:self.addr_zpx,0x4E:self.addr_abs,0x5E:self.addr_abx}[op](); self.wr(ad,self.lsr(self.rd(ad)))
        elif op in (0x26,0x36,0x2E,0x3E):
            ad={0x26:self.addr_zp,0x36:self.addr_zpx,0x2E:self.addr_abs,0x3E:self.addr_abx}[op](); self.wr(ad,self.rol(self.rd(ad)))
        elif op in (0x66,0x76,0x6E,0x7E):
            ad={0x66:self.addr_zp,0x76:self.addr_zpx,0x6E:self.addr_abs,0x7E:self.addr_abx}[op](); self.wr(ad,self.ror(self.rd(ad)))
        # flags
        elif op==0x18:self.p&=~self.C
        elif op==0x38:self.p|=self.C
        elif op==0x58:self.p&=~self.I
        elif op==0x78:self.p|=self.I
        elif op==0xB8:self.p&=~self.V
        elif op==0xD8:self.p&=~self.D
        elif op==0xF8:self.p|=self.D
        # branches
        elif op==0x10:self.branch(not(self.p&self.N))
        elif op==0x30:self.branch(bool(self.p&self.N))
        elif op==0x50:self.branch(not(self.p&self.V))
        elif op==0x70:self.branch(bool(self.p&self.V))
        elif op==0x90:self.branch(not(self.p&self.C))
        elif op==0xB0:self.branch(bool(self.p&self.C))
        elif op==0xD0:self.branch(not(self.p&self.Z))
        elif op==0xF0:self.branch(bool(self.p&self.Z))
        # jumps/calls
        elif op==0x4C:self.pc=self.addr_abs()
        elif op==0x6C:
            a=self.addr_abs(); self.pc=self.rd(a)|(self.rd((a&0xff00)|((a+1)&255))<<8)
        elif op==0x20:
            ad=self.addr_abs(); ret=(self.pc-1)&0xffff; self.push(ret>>8);self.push(ret&255);self.pc=ad;self.depth+=1
        elif op==0x60:
            if self.depth==0:return False
            lo=self.pop();hi=self.pop();self.pc=((lo|(hi<<8))+1)&0xffff;self.depth-=1
        elif op==0x40:
            self.p=self.pop();lo=self.pop();hi=self.pop();self.pc=lo|(hi<<8)
        elif op==0x48:self.push(self.a)
        elif op==0x68:self.a=self.setnz(self.pop())
        elif op==0x08:self.push(self.p|self.B|self.U)
        elif op==0x28:self.p=self.pop()|self.U
        elif op==0x24:
            v=self.rd(self.addr_zp()); self.p=(self.p&~(self.Z|self.N|self.V))|(self.Z if not(self.a&v) else 0)|(v&(self.N|self.V))
        elif op==0x2C:
            v=self.rd(self.addr_abs()); self.p=(self.p&~(self.Z|self.N|self.V))|(self.Z if not(self.a&v) else 0)|(v&(self.N|self.V))
        elif op==0xEA: pass
        else: raise RuntimeError(f'unsupported {op:02x} at {pc0:04x}')
        self.cycles+=1
        return True
    def call(self,pc,maxsteps=100000):
        self.pc=pc; self.depth=0
        for i in range(maxsteps):
            if not self.step(): return i+1
        raise RuntimeError('timeout')

