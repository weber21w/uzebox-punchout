"""Offline APU model adapted from ../Zelda3/tools/extract_audio.py."""
LENGTHS = [10,254,20,2,40,4,80,6,160,8,60,10,14,12,26,14,
           12,16,24,18,48,20,96,22,192,24,72,26,16,28,32,30]

NOISE_RELOAD = [1,1,1,1,1,1,1,1,2,2,3,4,7,9,18,36]

class Apu:
    """Field-rate length/envelope/linear counters feeding the supplied DDS.

    Pulse sweeps are required by the original sound effects. Music normally
    disables them with $7F. DMC sample conversion is handled separately.
    """
    def __init__(self):
        self.reg = [0]*24
        self.reg[0x15] = 15
        self.length = [0]*4
        self.env = [0]*4
        self.div = [0]*4
        self.start = [False]*4
        self.linear = 0
        self.linear_reload = False
        self.sweep_div=[0,0];self.sweep_reload=[False,False]

    def quarter(self):
        for ch, off in ((0,0),(1,4),(3,12)):
            if self.start[ch]:
                self.env[ch]=15; self.div[ch]=self.reg[off]&15
                self.start[ch]=False
            elif self.div[ch]: self.div[ch]-=1
            else:
                self.div[ch]=self.reg[off]&15
                if self.env[ch]: self.env[ch]-=1
                elif self.reg[off]&32: self.env[ch]=15
        if self.linear_reload: self.linear=self.reg[8]&127
        elif self.linear: self.linear-=1
        if not self.reg[8]&128: self.linear_reload=False

    def half(self):
        for ch in range(2):
            off=ch*4;control=self.reg[off+1];timer=self.reg[off+2]|((self.reg[off+3]&7)<<8)
            delta=timer>>(control&7)
            target=timer-delta-(ch==0) if control&8 else timer+delta
            if not self.sweep_div[ch] and control&128 and control&7 and timer>=8 and 0<=target<=2047:
                self.reg[off+2]=target&255;self.reg[off+3]=(self.reg[off+3]&248)|(target>>8)
            if not self.sweep_div[ch] or self.sweep_reload[ch]:
                self.sweep_div[ch]=(control>>4)&7;self.sweep_reload[ch]=False
            else:self.sweep_div[ch]-=1
        for ch,off in enumerate((0,4,8,12)):
            halt=self.reg[off]&(128 if ch==2 else 32)
            if self.length[ch] and not halt: self.length[ch]-=1

    def write(self, addr, value):
        i=addr-0x4000
        self.reg[i]=value
        if i in (1,5):self.sweep_reload[i//4]=True
        if i==0x17:
            if value&128: self.quarter(); self.half()
        elif i==0x15:
            for ch in range(4):
                if not value&(1<<ch): self.length[ch]=0
        elif i in (3,7,11,15):
            ch=i//4
            if self.reg[0x15]&(1<<ch): self.length[ch]=LENGTHS[value>>3]
            self.start[ch]=True
            if ch==2: self.linear_reload=True

    def state(self):
        result=[]
        for ch,off in ((0,0),(1,4)):
            timer=self.reg[off+2]|((self.reg[off+3]&7)<<8)
            step=min(65535,round(465928/(timer+1))) if timer>=8 else 0
            volume=(self.reg[off]&15) if self.reg[off]&16 else self.env[ch]
            result += [step&255,step>>8,volume*2 if self.length[ch] and step else 0,
                       (32,64,128,192)[self.reg[off]>>6]]
        timer=self.reg[10]|((self.reg[11]&7)<<8)
        step=min(65535,round(232964/(timer+1))) if timer>=2 else 0
        result += [step&255,step>>8,int(bool(self.length[2] and self.linear and step))]
        volume=(self.reg[12]&15) if self.reg[12]&16 else self.env[3]
        result += [NOISE_RELOAD[self.reg[14]&15],self.reg[14]>>7,
                   volume if self.length[3] else 0]
        return bytes(result)

    def finish_field(self):
        # $4017=$FF already clocks one quarter+half in the ROM driver.
        self.quarter(); self.quarter(); self.half(); self.quarter()

