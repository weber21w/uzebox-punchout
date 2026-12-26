"""Fixed-clock experiment: nine command bytes and two independent Mac actors.

Each interleaved record stores OP(i), A(i-1), B(i-1). Prefetching record i+1
obtains current A(i)/B(i), after each register's last source-code use. No new
SRAM cells are required. Production is unchanged.
"""
import inspect
from generate_triplet_pixels import generate as original_generate

def generate(ko_strip=False,clear_right=False,*,two_order=None,one_order=None):
    source=inspect.getsource(original_generate).replace('def generate(', 'def _generate(',1)
    source=source.replace('count=6 if interleaved_commands else 3','count=9 if interleaved_commands else 3')
    source=source.replace("'mov r19,r23','mov r21,r23','mov r22,r23',None)[number]",
        "'mov r19,r23',None,None,None,'mov r24,r23','mov r25,r23',None)[number]")
    source=source.replace('            if number>=2:\n','            if 2<=number<6:\n')
    begin=source.index('                if number==5 and mac_x_io:')
    end=source.index('        if not transaction and not interleaved_commands:',begin)
    source=source[:begin]+'''                if number>=3:
                    add(('meta_save',number-2),f'mov r{number+3},r23',1,[previous])
                else:
                    add(('meta_save',number-2),'sts META,r19',2,[previous])
'''+source[end:]
    marker="            if number>=2:deps.append(('store',47))"
    source=source.replace(marker,marker+"\n            if number in (6,7):deps.append(('copy',number+10))")
    source=source.replace("[('meta_in',5)]","[('meta_in',8)]")
    if ko_strip:
        from native_mac_strip import transform
        source=transform(source,single_cycle_close=False)
    if clear_right:
        marker='    def emit(op,cost):'
        setup='''
    # GPIOR2 selects a field-wide gap in the erase band: normal fields clear
    #52..95; wide referee fields clear68..95 and208..223. The mixer clears
    #the preceding four cells and selects the band's initial cursor.
    for i,op in enumerate(('in r23,GPIOR2','add r30,r23','adc r31,r3')):
        add(('clear_gap',i),op,1,[('clear_gap',i-1)] if i else [('clear',27)])
    for node in nodes:
        if node[0]==('clear',28):node[3].add(('clear_gap',2))

'''
        assert source.count(marker)==1;source=source.replace(marker,setup+marker)
    scope={'FIFO':(0,1,2,9,24,25)};exec(source,scope)
    return scope['_generate'](two_order=two_order,one_order=one_order,clear_count=44,compact_tail=True,mac_x_io=True,
        literal_xor_blue=True,interleaved_commands=True)

if __name__=='__main__':
    import json
    ops,plan=generate();print(json.dumps({k:v for k,v in plan.items() if k!='video_output_cycles'},indent=2))
