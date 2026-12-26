"""Build-time CP-SAT scheduler for the existing1523-clock pixel windows.

No game/runtime dependency. Saved plans are intermediate build artifacts.
The AVR execution tests, not solver feasibility, prove pixel/SPI semantics.
"""
import hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/'build/native-mask22-schedule-v69'
FIXED_PREFIX=300
MAX_SECONDS=50


def windows():
    result=[(4,16),(17,32),(33,48),(49,75)]
    for x in range(240):
        if 208<=x<=216:continue
        first=75+6*x
        fixed=0 if x<8 or x>=232 else 4 if 104<=x<216 else 2
        result.append((first+fixed,first+5))
    result.append((1515,1519))
    return result


def solve(nodes):
    PLAN.mkdir(exist_ok=True,parents=True)
    spec=[(k,op,c,sorted(deps),after,latency) for k,op,c,deps,after,latency in nodes]
    digest=hashlib.sha256((repr(spec)+str(FIXED_PREFIX)+hashlib.sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
    target=PLAN/'schedule.json'
    if target.exists():
        prior=json.loads(target.read_text())
        if prior.get('node_hash')==digest and prior.get('passed'):
            return {tuple(entry['key']):entry['start'] for entry in prior['schedule']}
    sys.path.insert(0,str(ROOT/'build/native-mask22-solver-deps'))
    from ortools.sat.python import cp_model
    model=cp_model.CpModel();starts={};ends={};intervals=[];costs={}
    for i,(key,op,cost,deps,after,latency) in enumerate(nodes):
        allowed=[[lo,hi-cost] for lo,hi in windows() if hi-lo>=cost]
        at=model.new_int_var_from_domain(cp_model.Domain.from_intervals(allowed),f's{i}')
        end=model.new_int_var(0,1519,f'e{i}');model.add(end==at+cost)
        intervals.append(model.new_interval_var(at,cost,end,f'i{i}'));starts[key]=at;ends[key]=end;costs[key]=cost
    model.add_no_overlap(intervals)
    for key,op,cost,deps,after,latency in nodes:
        for before in deps:model.add(starts[key]>=ends[before])
        if after is not None:model.add(starts[key]>=starts[after]+latency)
        if key==('source_in',0):model.add(starts[key]>=65)
        if key[0]=='ko_lookup':model.add(starts[key]>=49);model.add(ends[key]<=1323)
    # Explicit register/flag lifetimes which the original greedy ordering
    # happened to satisfy but its scheduling DAG did not completely express.
    model.add(starts[('ko_lookup',2)]>=ends[('clear_gap',3)])
    model.add(starts[('clear_gap',3)]==ends[('clear_gap',2)])
    model.add(starts[('command',0,'start',0)]>=ends[('source_mask',15)])
    for code,first,last in ((1,0,7),(2,8,15),(3,16,21)):
        for byte in range(first,last+1):model.add(starts[('meta_save',code)]>=ends[('source_mask',byte)])
    for number in (3,4):model.add(starts[('meta_in',number+1)]>=ends[('meta_save',number-2)])
    # Favor completing OP metadata before the narrow middle work slots.
    # This is a candidate schedule constraint, not a general impossibility
    # proof if this bounded solve has no solution.
    # Metadata can arrive in the narrow middle slots; its SRAM store may
    # wait until the late wide slots. No artificial metadata deadline.
    for byte in range(21):model.add(starts[('source_mask',byte+1)]>=ends[('source_mask',byte)])
    early=[]
    for key,cost in costs.items():
        if cost!=2:continue
        before=model.new_bool_var('early_'+str(key))
        model.add(starts[key]<699).only_enforce_if(before)
        model.add(starts[key]>=1377).only_enforce_if(before.Not())
        early.append(before)
    late_capacity=sum((hi-max(lo,1377))//2 for lo,hi in windows() if hi>1377)
    model.add(sum(early)>=len(early)-late_capacity)
    hinted={}
    for lo,hi in windows():
        clock=lo
        while clock<hi:
            ready=[]
            for key,op,cost,deps,after,latency in nodes:
                if key in hinted or clock+cost>hi or not deps<=hinted.keys():continue
                if after is not None and clock<hinted[after]+latency:continue
                if key==('source_in',0) and clock<65:continue
                if key[0]=='ko_lookup' and clock<49:continue
                priority=(0,0,str(key)) if key[0] in ('source_out','meta_out') else (1 if cost==2 else 2,99,str(key))
                ready.append((priority,key,cost))
            if not ready:clock+=1;continue
            _,key,cost=min(ready);hinted[key]=clock;clock+=cost
    for key,at in hinted.items():
        model.add_hint(starts[key],at)
        if at<FIXED_PREFIX:model.add(starts[key]==at)
    solver=cp_model.CpSolver();solver.parameters.max_time_in_seconds=MAX_SECONDS
    solver.parameters.num_search_workers=4;solver.parameters.random_seed=46969
    solver.parameters.hint_conflict_limit=100
    begin=time.monotonic();status=solver.solve(model);duration=time.monotonic()-begin
    report=dict(passed=status in (cp_model.FEASIBLE,cp_model.OPTIMAL),status=solver.status_name(status),elapsed_seconds=duration,
        node_hash=digest,fixed_greedy_prefix=FIXED_PREFIX,nodes=len(nodes),work_clocks=sum(costs.values()),available_work_clocks=sum(hi-lo for lo,hi in windows()),
        fixed_pixel_clocks=1523,no_extra_SRAM=True,solver_only=True,AVR_runtime_verified=False)
    if report['passed']:
        schedule={key:solver.value(at) for key,at in starts.items()}
        report['schedule']=[dict(key=list(key),start=at,cycles=costs[key]) for key,at in sorted(schedule.items(),key=lambda v:v[1])]
        target.write_text(json.dumps(report,indent=2)+'\n');print('CP-SAT schedule',report['status'],len(nodes),'tasks',round(duration,3),'seconds',flush=True)
        return schedule
    target.write_text(json.dumps(report,indent=2)+'\n')
    raise RuntimeError(f'No22-byte schedule: {report}')
