"""Opt-in row retiming for a renderer that spends six clocks finishing SPI.

The existing release retains 77-clock entries. New entries take 71 clocks;
six clocks of raster work plus ICALL still use the original 80-clock slot.
Only rows without enough delay are inlined; every pixel/ABI remains native.
"""
from collections import defaultdict
import re
from mac_row_compiler import compact_layout, trim_delay_ladders, verify_rows


def retime(code, functions, target=71):
    assert 60<=target<=77
    blocks={};name=None
    for line in code[code.index('.section .text')+1:]:
        if line.startswith('.global') or not line.strip():continue
        if line.endswith(':'):name=line[:-1];blocks[name]=[]
        else:blocks[name].append(line)
    rows=[b for b in blocks if b.startswith('po_mac_row_')]
    assert len(rows)==len(functions)
    inlined=[]
    for row in rows:
        values=[int(m[1]) for line in blocks[row] if (m:=re.search(r'po_local_\d+_(\d+)',line))]
        assert len(values)==1,(row,values)
        delay=values[0]-(77-target)
        if delay<0:
            i=int(row.rsplit('_',1)[1]);inlined.append(i)
            # Start conservatively with a long branch. Compact layout relaxes
            # it and rebalances the nearby delay before final verification.
            delay=target-len(functions[i])*2-3-4
            assert delay>=0,(row,len(functions[i]))
            blocks[row]=list(functions[i])+[' jmp po_mac_delay_'+str(delay)]
        else:
            blocks[row]=[re.sub(r'po_local_\d+_\d+','po_mac_delay_'+str(delay),line)
                         if 'po_local_' in line else line for line in blocks[row]]
    while True:
        # Remove helpers whose final caller was inlined, and old local ladders.
        keep=set();todo=list(rows)
        while todo:
            b=todo.pop()
            if b in keep or b.startswith('po_mac_delay_'):continue
            assert not b.startswith('po_local_'),b
            keep.add(b)
            todo.extend(line.split()[1] for line in blocks[b] if re.match(r'\s*r?(?:call|jmp) ',line))
        raw=['.section .text']
        for b,lines in blocks.items():
            if b in keep:raw.extend(([('.global '+b)] if b in rows else [])+[b+':']+lines)
        for n in range(80,-1,-1):raw.extend(['po_mac_delay_'+str(n)+':',' nop' if n else ' ret'])
        try:
            compact=compact_layout(raw,row_cycles=target)
            break
        except AssertionError as error:
            detail=error.args[0]
            if not isinstance(detail,tuple) or detail[0] not in rows or detail[1]>=0:
                raise
            row=detail[0];i=int(row.rsplit('_',1)[1])
            assert i not in inlined,(row,'inline layout failed')
            inlined.append(i)
            delay=target-len(functions[i])*2-3-4
            assert delay>=0
            blocks[row]=list(functions[i])+[' jmp po_mac_delay_'+str(delay)]
    compact,trim=trim_delay_ladders(compact)
    size=verify_rows(compact,functions,row_cycles=target)
    return compact,dict(row_cycles=target,caller_slot_cycles=80,spi_tail_cycles=77-target,
        inlined_rows=inlined,drawing_bytes=size,**trim)
