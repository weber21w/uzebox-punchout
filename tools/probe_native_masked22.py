"""UNFINISHED22-byte schedule probe. No validated raster or production use.

The bounded solver has not found a complete schedule. Feasibility alone
would still require AVR pixel/erase/ABI/SPI/full-field verification.
"""
import inspect
import native_direct_masked as base
from generate_triplet_pixels import generate as original_generate
from native_mac_strip import transform
from native_mask22_solver import solve
masks=base.masks


def _tail_mask(source):
    first=source.index('    def work(budget):')
    last=source.index('    for stop,register in',first)
    replacement="""    # Finish the red value of triplet16 before metadata borrows r19.
    # The later red values retain the META store barrier. Actor PCs use
    # r6/r7, so the inherited green/blue barriers are unnecessary.
    for ni,(key,op,cost,deps,after,latency) in enumerate(nodes):
        deps=set(deps)
        if key==('meta_capture',2):deps.add(('store',48))
        if key[0]=='load' and key[1]>=48:
            if key[1]==48 or key[1]%3:deps.discard(('meta_save',key[1]%3))
        nodes[ni]=(key,op,cost,deps,after,latency)
    times=_solve(nodes)
    assigned={times[k]:(k,op,cost,deps,after,latency) for k,op,cost,deps,after,latency in nodes}
    def work(budget):
        while budget:
            node=assigned.get(clock)
            if node is None:emit('nop',1);budget-=1;continue
            key,op,cost,deps,after,latency=node
            assert key not in done and cost<=budget and deps<=done.keys(),(clock,key,deps-done.keys())
            assert after is None or clock>=done[after]+latency
            done[key]=clock;emit(op,cost);budget-=cost
"""
    source=source[:first]+replacement+source[last:]
    source=source.replace('video_output_cycles=outputs,','node_cycles={str(k):v for k,v in done.items()},video_output_cycles=outputs,')
    return source


def _make_generate():
    text=inspect.getsource(base.generate).replace('def generate(', 'def generate22(',1)
    marker="    scope={'FIFO':"
    assert text.count(marker)==1
    text=text.replace(marker,'    source=_tail_mask(source)\n'+marker)
    text=text.replace("'MASKED':masked}","'MASKED':masked,'_solve':solve}")
    scope=dict(inspect=inspect,original_generate=original_generate,transform=transform,_tail_mask=_tail_mask,solve=solve)
    exec(compile(text,__file__,'exec'),scope)
    return scope['generate22']

generate=_make_generate()


def hybrid():
    fast,fast_report=generate(zero_tail_bytes=0,dispatch_cycles=3,legacy_ko=False)
    full,full_report=base.generate(clear_count=44,masked=False,zero_tail_bytes=0,dispatch_cycles=3,legacy_ko=True)
    for ops,report in ((fast,fast_report),(full,full_report)):
        assert report['complete'] and report['total_cycles']==1523,report['missing']
        assert report['stored_pixels']==64 and report['metadata_bytes']==9
        assert ops[-2:]==[(1521,'nop',1),(1522,'nop',1)]
    assert fast_report['video_output_cycles']==full_report['video_output_cycles']
    code=['.text','.global hybrid_test','hybrid_test:',' out SPDR,r23',' sbrc r8,7',' rjmp .Lhybrid_full',' nop']
    for name,ops in (('fast',fast),('full',full)):
        if name=='full':code+=['.Lhybrid_full:']
        for clock,op,cost in ops[2:-2]:
            assert 4<=clock<1521
            if clock==1519:
                assert op=='nop' and cost==1
                op='movw r0,r12'
            code+=[' '+op.replace('.L',f'.Lhybrid_{name}_')]
        code+=[' rjmp hybrid_done']
    code+=['.global hybrid_done','hybrid_done:',' ret']
    return code,dict(masked=fast_report,full=full_report)
