"""Host NR44 decoder sharing NR43's bounded blocks and strict key lookup.

Directory/case/foreground structures are unchanged. Only the independently
encoded fine-row payload differs. The adapter exposes its rows to the existing
fine-row traversal, retaining a cursor at the fully validated payload end.
"""
from native_row_packed import PackedRows
from native_row_predict import decode


class PredictRows(PackedRows):
    def __init__(self, raw):
        if bytes(raw[:4]) != b'NR44':
            raise ValueError('Expected predictive row metadata')
        # Reuse the unchanged physical-directory validator, then retain the
        # actual stream. Block offsets start after the format magic.
        if raw[19] not in (0,1):
            raise ValueError('Unknown predictive row layout')
        self.layout_version=raw[19]
        super().__init__(b'NR43' + bytes(raw[4:19])+b'\0'+bytes(raw[20:]))
        self.data = bytes(raw)

    def vector_info(self, at):
        if not self.layout_version:
            return super().vector_info(at)
        tag=self.byte(at);at+=1
        mode,size=tag>>6,tag&63
        if size==63:size=self.byte(at);at+=1
        if mode<2:valid,empty=255,255 if mode else 0
        elif mode==2:valid,empty=255,self.byte(at);at+=1
        else:valid,empty=self.byte(at),self.byte(at+1);at+=2
        if not valid or empty&~valid:
            raise ValueError('Invalid predictive vector masks')
        return valid,empty,at,size

    def selected_program(self, at, mask, fine, anchor, scroll, size=None):
        if not self.layout_version:
            size, count = self.byte(at), self.byte(at+1)
            if count!=mask.bit_count():raise ValueError('Fine mask and predictive count differ')
            at+=2
        if size is None or not mask>>fine&1:
            raise ValueError('Missing predictive payload length or row')
        raw=bytes(self.byte(i) for i in range(at,at+size))
        rows=decode(raw,mask.bit_count())
        row=rows[(mask&((1<<fine)-1)).bit_count()]
        delta = 176 - scroll
        draws = [(pc, ((anchor*8+x)&255)+delta) for pc,x in row['draws']]
        spi = row['spi']
        if spi is not None:
            normal,tired,x,follows = spi
            spi = normal,tired,((anchor*8+x)&255)+(delta if follows else 0)
        return dict(ko=row['ko'],draws=draws,spi=spi)
