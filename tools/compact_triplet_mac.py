"""Share additional Mac store chunks while retaining every 77-clock row."""
import re
from mac_row_compiler import factor_rows,compact_layout,trim_delay_ladders,verify_rows


def compact(code):
    blocks={};name=None
    for line in code[code.index('.section .text')+1:]:
        if line.startswith('.') or not line.strip():continue
        if line.endswith(':'):name=line[:-1];blocks[name]=[]
        else:blocks[name].append(line)
    rows=[name for name in blocks if name.startswith('po_mac_row_')]
    assert len(rows)==1133
    functions=[]
    for row in rows:
        todo=[row];stores=[]
        while todo:
            name=todo.pop()
            if name.startswith('po_local_'):continue
            for line in blocks[name]:
                if line.startswith(' std '):stores.append(line)
                if re.match(r'\s*r?(?:call|jmp) ',line):todo.append(line.split()[1])
        assert len({op.split(',')[0] for op in stores})==len(stores)
        functions.append(stores)
    original=verify_rows(code,functions)
    raw=code[:code.index('.section .text')]+['.section .text']
    for name,lines in blocks.items():
        if name.startswith('po_local_'):continue
        raw += [name+':']+[re.sub(r'po_local_\d+_(\d+)',r'po_mac_delay_\1',v) for v in lines]
    for delay in range(80,-1,-1):raw += ['po_mac_delay_'+str(delay)+':',' nop' if delay else ' ret']
    # Three-store chunks only save space when enough rows share them. The
    # existing factorer charges each owner for its added CALL/RET clocks.
    factored=factor_rows(raw,min_stores=3,max_steps=400,helper_prefix='po_mac_rechunk_')
    output=compact_layout(factored,group_bytes=3800)
    output,trim=trim_delay_ladders(output);size=verify_rows(output,functions)
    assert size<original
    old_trimmed,old_trim=trim_delay_ladders(code)
    baseline=verify_rows(old_trimmed,functions)
    return output,dict(rows=len(rows),row_cycles=77,original_bytes=original,
        previous_trimmed_bytes=baseline,drawing_bytes=size,bytes_saved=baseline-size,
        pixels_exact=True,write_guards_verified=True,**trim)
