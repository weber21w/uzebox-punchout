"""Original-ROM fight updates for deterministic differential experiments.

Runs the original NMI and banked gameplay code, not a reimplementation of the
rules. PPU/audio timing is outside this reference's scope; validate gameplay
samples against a real NES emulator before using a new sampling boundary.
"""
from capture_bout_intros import IntroMemory,capture,CPU,prg


class FightMemory(IntroMemory):
    def __init__(self):
        self.buttons=0;self.pad_bit=0
        super().__init__()
    def __getitem__(self,key):
        if isinstance(key,int) and key in (0x4016,0x4017):
            if key==0x4017:return 0
            order=(128,64,32,16,8,4,2,1)
            value=int(bool(self.buttons&order[self.pad_bit])) if self.pad_bit<8 else 1
            self.pad_bit+=1
            return value
        return super().__getitem__(key)
    def __setitem__(self,key,value):
        if isinstance(key,int) and key==0x4016:self.pad_bit=0
        super().__setitem__(key,value)


class NesFight:
    def __init__(self,match=0,snapshot=None,invincible=False):
        self.m=FightMemory();self.cpu=CPU(self.m);self.invincible=invincible
        self.m[0x10]=16;self.m[1]=match
        self.cpu.call(0xaae5);self.m[6]=1;self.cpu.call(0xab58,maxsteps=500000)
        # Same offline-only sprite-zero busy-wait omission as intro capture.
        self.m[0xa09a:0xa09b]=b'\x60'
        self.entry=bytes(snapshot or capture(match)['handoff_ram'])
        self.m[:2048]=self.entry
        self.m[0x1c]=self.m[0x1d]=0
        self.incoming_suppressed=0
    def frame(self,buttons):
        m=self.m;c=self.cpu;m.buttons=buttons;m.frame+=1
        c.push(0x7f);c.push(0);c.push(c.p);c.pc=0xa008;c.depth=0
        sample=None
        for _ in range(100000):
            if c.pc==0xa6d4:sample=bytes(m[:2048])
            if self.invincible and c.pc==0x805d and m[0x805d:0x8065]==prg[7*8192+0x5d:7*8192+0x65]:
                if m[0x98]&128:
                    self.incoming_suppressed+=1
                    m[0x98]=m[0xbd]=2
                    m[0xb4]=m[0xb5]=0
            c.step()
            if c.pc==0x7f00:break
        else:raise RuntimeError(('NMI did not return',hex(c.pc)))
        if sample is None:raise RuntimeError(('No completed fight update',m[4],m[0x300]))
        return sample
