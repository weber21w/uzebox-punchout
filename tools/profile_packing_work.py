"""Compare foreground-only prefetch CPU work against the preserved C build."""
import hashlib
import json
import struct
import test_packing_benchmark as b
import test_packing_prefetch as t

p=b.p;R=b.R;O=b.O


def symbols(directory):
    p.symbols.clear()
    for line in (directory/'symbols.txt').read_text().splitlines():
        words=line.split()
        if len(words) in (3,4):p.symbols[words[-1]]=int(words[0],16)&65535


def case(directory,match):
    symbols(directory)
    p.cmd('PAUSE');p.cmd('BREAK CLEAR ALL');p.cmd('WATCH CLEAR ALL');p.cmd('RASTER_BREAK CLEAR')
    p.cmd('EMU_SET frame_limiter 0');p.cmd(f'LOAD_ROM WAIT {directory/"PUNCHOUT.UZE"}');p.run(180)
    layout=json.loads((R/f'default/128k-prefetch-prototype/{match:02}.json').read_text())
    pf=(R/f'default/crowd-playable/PF{match:02}.DAT').read_bytes()
    b.write('SPIRAM',0,(R/f'default/128k-prefetch-prototype/F{match:02}.bin').read_bytes())
    for name,value,size in [('pb_virtual',layout['regions']['virtual_fight']['offset'],4),
                            ('pb_cache',t.CACHE,4),('pb_map',t.MAP,4),('pb_tag_base',t.TAGS,4),
                            ('pb_prepared',t.PREPARED,4),('pb_descriptor',struct.unpack_from('<I',pf,32)[0]-32768,4),
                            ('pb_slots',96,1),('pb_blocks',(struct.unpack_from('<I',pf,40)[0]-32768+255)//256,2),
                            ('pb_height',pf[12],1)]:b.put(name,value,size)
    begin=b.measure(0,4,1,False);steps=[]
    while not p.var('pb_ready'):
        assert len(steps)<256
        steps.append(b.measure(0,5,1,False))
    commit=b.measure(0,6,1,False)
    t.check_pixels(pf,0)
    return dict(match=match,service_calls=len(steps),start_cycles=begin['cycles'],
                work_cycles=sum(s['cycles'] for s in steps),commit_cycles=commit['cycles'],
                total_cycles=begin['cycles']+sum(s['cycles'] for s in steps)+commit['cycles'],
                misses=begin['misses']+sum(s['misses'] for s in steps))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',default='prefetch-before')
    parser.add_argument('--output',default='prefetch-cpu-comparison.json')
    args=parser.parse_args()
    results=[]
    try:
        for match in (11,12,0):
            before=case(O/args.baseline,match);after=case(O,match)
            assert before['misses']==after['misses'] and before['service_calls']==after['service_calls']
            result=dict(match=match,before=before,after=after,
                        total_cycle_reduction_percent=100*(1-after['total_cycles']/before['total_cycles']))
            results.append(result);print(result,flush=True)
        report=dict(passed=True,scope='Foreground CPU cycles, interrupts disabled; excludes scheduling/idle delays.',
                    cases=results,elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
        (O/args.output).write_text(json.dumps(report,indent=2)+'\n')
    finally:
        symbols(O);p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1')
