#!/usr/bin/env python3
"""Audit direct-mask applicability and preserve the unsuccessful22-byte probe."""
import ctypes as C,hashlib,json,struct
from collections import Counter
from pathlib import Path
from capture_native_display import unpack,metadata
from native_mask22_solver import windows
from test_native_direct_hybrid import window
import probe_native_masked22 as probe
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-mask22-investigation-v69';output.mkdir(exist_ok=True,parents=True);bindings={}
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        bindings[str(path.resolve())]=actual;return raw
    reference=ROOT/'build/native-foreground-delta-sequence-avr-v68'
    previous=json.loads(bind(reference/'validation.json'));assert previous['passed']
    for path,h in previous['source_bindings'].items():bind(Path(path),h)
    captures=json.loads(bind(ROOT/'build/native-roster-display-v54/validation.json'))
    case=next(c for c in captures['cases'] if c['match']==11 and c['profile']=='pressure')
    file=ROOT/'build/native-roster-display-v54'/case['snapshot_file'];bind(file,case['sha256']);snapshot=unpack(file)[0];m=metadata(snapshot)
    image=bind(ROOT/'build/native-foreground-cache-allocated-v67/fight-11.bin');layout=json.loads(bind(ROOT/'build/native-foreground-cache-allocated-v67/fight-11.json'))
    legacy=bind(ROOT/'build/native-foreground-allocated-v62/fight-11.bin');library=reference/'reference.so';bind(library)
    lib=C.CDLL(str(library));ptr=C.POINTER(C.c_ubyte);init=lib.reference_init;init.argtypes=[ptr,C.c_ubyte];init.restype=C.c_ubyte
    frame=lib.reference_frame;frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];frame.restype=C.c_ubyte
    assert init((C.c_ubyte*131072).from_buffer_copy(legacy),11)
    out=(C.c_ubyte*432)();assert frame((C.c_ubyte*256).from_buffer_copy(snapshot[2048:2304]),16 if m['control']&32 else 8,m['low_fe'],m['high_fe'],11,m['bottom_scroll'],out)
    table=bytes(out);zero=struct.unpack_from('<I',image,32768+24)[0];packet=bytearray(layout['packed_records']['bytes'])
    for part in layout['packed_records']['segments']:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
    counts={19:Counter(),22:Counter()};x_values=Counter();nonzero=0
    for row in range(144):
        rid,x=struct.unpack_from('<HB',table,row*3);prefix,length=window(packet[12+rid*3+2])
        if rid!=zero:nonzero+=1;x_values[x]+=1
        for read_bytes in (19,22):
            kind='zero' if rid==zero else 'raw' if prefix==0 and length==22 else 'masked' if prefix+length<=read_bytes and x<=68 and x+64>=96 else 'expand'
            counts[read_bytes][kind]+=1
    solver_file=ROOT/'build/native-mask22-schedule-v69/schedule.json';solver=json.loads(bind(solver_file));assert not solver['passed'] and solver['status']=='UNKNOWN'
    nodes=[]
    class Captured(Exception):pass
    def capture(n):nodes.extend(n);raise Captured
    probe.generate.__globals__['solve']=capture
    try:probe.generate(zero_tail_bytes=0,dispatch_cycles=3)
    except Captured:pass
    spec=[(k,op,c,sorted(deps),after,latency) for k,op,c,deps,after,latency in nodes]
    planner=ROOT/'tools/native_mask22_solver.py';expected=hashlib.sha256((repr(spec)+str(solver['fixed_greedy_prefix'])+hashlib.sha256(planner.read_bytes()).hexdigest()).encode()).hexdigest()
    assert expected==solver['node_hash']
    twos=sum(n[2]==2 for n in nodes);slots=sum((hi-lo)//2 for lo,hi in windows())
    assert twos+28>slots
    for path in (Path(__file__),planner,ROOT/'tools/probe_native_masked22.py',ROOT/'tools/probe_native_mask22_greedy.py',ROOT/'tools/native_direct_masked.py',ROOT/'tools/generate_triplet_pixels.py',ROOT/'tools/native_mac_strip.py'):bind(path)
    result=dict(passed=True,audit_only=True,runtime_integrated=False,ship_eligible=False,sample='Sandman first pressure captured display',
        original_OAM_and_legacy_scalar=True,erase_start=48,wide=False,nonzero_source_rows=nonzero,nonzero_X_histogram=dict(x_values),
        planner_counts={str(k):dict(v) for k,v in counts.items()},hypothetical_22_byte_mask_has_no_sample_coverage_gain=counts[19]==counts[22],
        solver_status=solver['status'],complete_22_byte_schedule_verified=False,all_22_byte_schedules_ruled_out=False,
        masked_fast_two_clock_operations=twos,full_erase_extra_two_clock_operations=28,available_two_clock_slots=slots,
        full_erase_masked_under_this_instruction_set_exceeds_slot_capacity=twos+28>slots,source_bindings=bindings)
    (output/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS geometry audit',nonzero,dict(x_values),result['planner_counts'],'2-clock',twos+28,'>',slots,flush=True)
if __name__=='__main__':main()
