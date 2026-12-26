"""Read trusted, zlib-compressed capture caches without a full decoded copy."""
import io,pickle,zlib

class ZlibReader(io.RawIOBase):
    def __init__(self,source):
        super().__init__();self.source=source;self.decoder=zlib.decompressobj()
        self.pending=b'';self.finished=False
    def readable(self):return True
    def readinto(self,target):
        if not len(target):return 0
        while not self.finished:
            if not self.pending:
                self.pending=self.source.read(65536)
                if not self.pending:raise EOFError('Truncated compressed capture')
            data=self.decoder.decompress(self.pending,min(len(target),65536))
            self.pending=self.decoder.unconsumed_tail
            if self.decoder.eof:
                if self.decoder.unused_data or self.pending or self.source.read(1):
                    raise ValueError('Trailing compressed capture data')
                self.finished=True
            if data:
                target[:len(data)]=data;return len(data)
        return 0

def load(path):
    with open(path,'rb') as source,io.BufferedReader(ZlibReader(source)) as stream:
        value=pickle.load(stream)
        if stream.read(1):raise ValueError('Trailing pickle capture data')
        return value
