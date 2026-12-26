"""Search instruction priorities for the22-byte metadata-free RGB variant."""
import inspect,json,random
from pathlib import Path
import native_direct_masked as base

def generate_function():
    def prepare(source):
        old="'mov r19,r23',None,None,None,'mov r24,r23','mov r25,r23',None,None)[number]"
        assert source.count(old)==1;source=source.replace(old,"None,None,None,None,'mov r24,r23','mov r25,r23',None,None)[number]")
        old="add(('meta_save',number-2),'sts META,r19',2,[previous])"
        assert source.count(old)==1;source=source.replace(old,old.replace('META,r19','META,r23'))
        old="            if number in (6,7):deps.append(('copy',number+10))"
        assert source.count(old)==1;source=source.replace(old,old+"\n            if number==3:deps.append(('meta_save',0))")
        source=source.replace("                if byte>=16:deps.append(('meta_save',channel))\n",'')
        source=source.replace('video_output_cycles=outputs,','node_cycles={str(k):v for k,v in done.items()},video_output_cycles=outputs,')
        return source
    text=inspect.getsource(base.generate).replace('def generate(', 'def generate22(',1)
    marker="    scope={'FIFO':";assert text.count(marker)==1;text=text.replace(marker,'    source=prepare(source)\n'+marker)
    scope=dict(inspect=inspect,original_generate=base.original_generate,transform=base.transform,prepare=prepare)
    exec(text,scope);return scope['generate22']

if __name__=='__main__':
    generate=generate_function();rng=random.Random(46969);best=0;roles=['source_in','copy','page','page_inc','meta_in','meta_capture','meta_save','ko_lookup','mask15_prepare']
    dest=Path(__file__).resolve().parents[1]/'build/native-mask22-greedy-v69';dest.mkdir(exist_ok=True,parents=True)
    orders=[['source_in'],['source_in','copy'],['source_in','page_inc','page','copy'],['copy','source_in'],None]
    orders += [rng.sample(roles,len(roles)) for _ in range(500)]
    twos=[None,['store','load','source_mask'],['source_mask','load','store'],['load','source_mask','store'],['load','store','source_mask'],['source_mask','store','load']]
    for trial,one in enumerate(orders):
        for two in twos:
            ops,report=generate(zero_tail_bytes=0,dispatch_cycles=3,one_order=one,two_order=two)
            score=report['scheduled']
            if score>best:
                best=score;print('BEST',trial,score,report['nodes'],report['stored_pixels'],one,two,flush=True)
            if report['complete']:
                (dest/'schedule.json').write_text(json.dumps(dict(passed=True,one_order=one,two_order=two,report=report,ops=ops),indent=2)+'\n');print('COMPLETE',one,two,flush=True);raise SystemExit
    print('NO COMPLETE',best,flush=True)
