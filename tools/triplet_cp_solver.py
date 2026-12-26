"""Optional offline CP-SAT search of exact row alignment and palette capacity.

This changes asset packing only. Every returned row and palette is independently
round-tripped by the codec and exported-byte verifier before it can be used.
"""
from collections import Counter,defaultdict
from functools import partial
from pathlib import Path
import hashlib,json
from roster_triplet_codec import palette_slots,PHASES


def optimizer(fight,crowd,anchors,counts,time_limit=60,warm_start=None):
    assert tuple(counts)==(6,)*6, 'Joint search currently requires six equal runs'
    palette_choices={};seen=set()
    for start in range(64,221):
        fixed=Counter({c:len(v) for c,v in palette_slots(fight,crowd,start,mutable_colors=(0,)*6).items()})
        fixed[0]-=36;fixed.update(anchors)
        key=tuple(sorted((c,n) for c,n in fixed.items() if n))
        if key not in seen:seen.add(key);palette_choices[start]=dict(fixed)
    warm={};bindings={}
    if warm_start:
        filename=Path(warm_start);raw=filename.read_bytes();bindings[str(filename.resolve())]=hashlib.sha256(raw).hexdigest()
        warm={bytes.fromhex(r['semantic_pixels']):PHASES.index(r['phase']) for r in json.loads(raw)}
    return partial(solve,palette_choices=palette_choices,time_limit=time_limit,warm=warm,warm_bindings=bindings)


def solve(options,capacity,initial,free_slots=59,*,mutable_colors=None,mutable_counts=(6,)*6,
          palette_choices=None,time_limit=60,warm=None,warm_bindings=None):
    from ortools.sat.python import cp_model
    import ortools
    model=cp_model.CpModel();row_choices=[];users=defaultdict(list);selected_words=set();hint_phases=[]
    for i,opts in enumerate(options):
        raw=b''.join(opts[0])[:64];hint=(warm or {}).get(raw,initial[i])
        if opts[hint] is None:hint=initial[i]
        hint_phases.append(hint);choices=[]
        for phase,triples in enumerate(opts):
            if triples is None:continue
            var=model.new_bool_var(f'r{i}p{phase}');choices.append((phase,var))
            model.add_hint(var,int(phase==hint))
            for triple in set(triples[:-1]):users[triple].append(var)
        model.add_exactly_one(v for phase,v in choices);row_choices.append(choices)
        selected_words.update(opts[hint][:-1])
    words={triple:model.new_bool_var('w'+triple.hex()) for triple in sorted(users)}
    for triple,var in words.items():
        for parent in users[triple]:model.add_implication(parent,var)
        model.add_bool_or([var.Not(),*users[triple]])
        model.add_hint(var,int(triple in selected_words))
    starts=sorted(palette_choices);start_index=model.new_int_var(0,len(starts)-1,'start')
    colors=sorted({t[0] for t in words});allocations={};deficits={}
    for color in colors:
        allocation=model.new_int_var(0,6,f'run{color}');allocations[color]=allocation
        model.add_hint(allocation,(mutable_colors or []).count(color))
        values=[palette_choices[start].get(color,0) for start in starts]
        fixed=model.new_int_var(min(values),max(values),f'fixed{color}');model.add_element(start_index,values,fixed)
        deficit=model.new_int_var(0,len(words),f'private{color}');deficits[color]=deficit
        demand=sum(var for t,var in words.items() if t[0]==color)
        model.add_max_equality(deficit,[0,demand-fixed-6*allocation])
    model.add(sum(allocations.values())==6)
    model.add(sum(deficits.values())<=free_slots)
    model.minimize(sum(deficits.values())*10000+sum(words.values()))
    solver=cp_model.CpSolver();solver.parameters.max_time_in_seconds=time_limit
    solver.parameters.num_search_workers=1;solver.parameters.random_seed=469
    # Accept the first valid capacity result; a time limit is never a pass.
    class FirstFit(cp_model.CpSolverSolutionCallback):
        def on_solution_callback(self):self.stop_search()
    status=solver.solve(model,FirstFit())
    report=dict(method='cp_sat_joint',ortools_version=ortools.__version__,status=solver.status_name(status),
        single_worker=True,seed=469,time_limit_seconds=time_limit,palette_choices=len(starts),
        rows=len(options),triplets=len(words),warm_source_bindings=warm_bindings or {},
        objective=solver.objective_value if status in (cp_model.FEASIBLE,cp_model.OPTIMAL) else None,
        bound=solver.best_objective_bound,branches=solver.num_branches)
    if status not in (cp_model.FEASIBLE,cp_model.OPTIMAL):return list(initial),report
    phases=[next(phase for phase,v in choices if solver.boolean_value(v)) for choices in row_choices]
    assigned=[color for color,var in allocations.items() for _ in range(solver.value(var))]
    assert len(assigned)==6
    report.update(mutable_colors=assigned,mutable_start=starts[solver.value(start_index)],
        private_entries=sum(solver.value(v) for v in deficits.values()))
    for filename,digest in (warm_bindings or {}).items():assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==digest
    return phases,report
