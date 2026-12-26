"""Completed-transfer SPI model for the native cache's real kernel R/W calls."""
from test_native_packet_raster import TimedSPI


class CacheSPI(TimedSPI):
    def __init__(self,image,mem):
        super().__init__(image,mem);self.opcode=0;self.pending_store=None;self.stores=[]
        self.last_payload_write=None;self.minimum_payload_write_gap=999999
    def advance(self,cycle):
        if self.pending is not None and cycle>=self.pending[0] and self.pending_store is not None:
            at,value=self.pending_store;self.image[at]=value;self.stores.append((at,value));self.pending_store=None
        super().advance(cycle)
    def write(self,at,value,cycle):
        self.advance(cycle)
        if at==0x22:
            assert (value&~16)==(self.port&~16)
            if value&16:
                assert self.pending is None,('CS raised during transfer',cycle,self.pending)
                self.phase=0
            self.port=value
        if at!=0x4e:return
        assert not self.port&16 and self.pending is None,('SPI collision/CS',cycle,self.pending,self.port)
        if self.last_write is not None:self.minimum_write_gap=min(self.minimum_write_gap,cycle-self.last_write)
        self.last_write=cycle;reply=0
        if self.phase==0:
            assert value in (2,3),('Unsupported SPI opcode',value)
            self.opcode=value;self.phase=1;self.last_payload_write=None
        elif self.phase==1:
            assert value<2;self.address=value<<16;self.phase=2
        elif self.phase==2:self.address|=value<<8;self.phase=3
        elif self.phase==3:self.address|=value;self.phase=4
        else:
            assert 0<=self.address<len(self.image)
            if self.opcode==3:reply=self.image[self.address];self.reads.append(self.address)
            else:
                if self.last_payload_write is not None:self.minimum_payload_write_gap=min(self.minimum_payload_write_gap,cycle-self.last_payload_write)
                self.last_payload_write=cycle;self.pending_store=(self.address,value)
            self.address=(self.address+1)&(len(self.image)-1)
        self.pending=(cycle+16,reply)
