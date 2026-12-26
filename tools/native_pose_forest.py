"""Lossless bounded-depth pose forests with stable logical pose IDs.

Unlike the original greedy allocator, parents may have later logical IDs.
Optimization never changes decoded row commands, maximum ancestry, or IDs.
"""
import random
from native_pose_patch import patch,apply
from build_crowd_assets import descriptors


def restore(programs,height,max_depth=3):
    rows=[None]*len(programs)
    for index in range(len(programs)):
        path=[];node=index
        while node is not None:
            assert 0<=node<len(programs) and node not in path and len(path)<=max_depth
            path.append(node);node=programs[node]['parent']
    def visit(index,path):
        assert 0<=index<len(programs) and index not in path and len(path)<=max_depth
        if rows[index] is not None:return rows[index]
        item=programs[index];parent=item['parent']
        result=(bytes(v for row in descriptors(item['program'],height) for v in row) if parent is None
                else apply(visit(parent,path+(index,)),item['program']))
        rows[index]=result;return result
    for index in range(len(programs)):visit(index,())
    return rows


def optimize(commands,full,max_depth=3):
    n=len(commands)
    patches={(i,j):patch(commands[j],commands[i]) for i in range(n) for j in range(n) if i!=j}
    costs={(i,j):len(data) for (i,j),data in patches.items()}
    roots=[len(data) for data in full]
    def shape(parents):
        depths=[None]*n;heights=[0]*n;descendants=[set() for _ in range(n)]
        def depth(i,path=()):
            assert i not in path
            if depths[i] is None:depths[i]=0 if parents[i] is None else depth(parents[i],path+(i,))+1
            return depths[i]
        for i in range(n):depth(i)
        for i in range(n):
            node=i
            while parents[node] is not None:
                node=parents[node];descendants[node].add(i);heights[node]=max(heights[node],depths[i]-depths[node])
        assert max(depths)<=max_depth
        return depths,heights,descendants
    def cost(parents):return sum(roots[i] if j is None else costs[i,j] for i,j in enumerate(parents))
    orders=[list(range(n)),list(reversed(range(n))),sorted(range(n),key=lambda i:(roots[i],i)),
            sorted(range(n),key=lambda i:(sum(costs[j,i] for j in range(n) if j!=i),i))]
    rng=random.Random(0xF040)
    for _ in range(12):
        order=list(range(n));rng.shuffle(order);orders.append(order)
    best=None
    for order in orders:
        parents=[None]*n;depths=[0]*n;previous=[]
        for i in order:
            choices=[(roots[i],0,-1)]+[(costs[i,j],depths[j]+1,j) for j in previous if depths[j]<max_depth]
            size,depth,j=min(choices);parents[i]=None if j==-1 else j;depths[i]=depth;previous.append(i)
        while True:
            depths,heights,descendants=shape(parents);choice=None
            for i in range(n):
                old_cost=roots[i] if parents[i] is None else costs[i,parents[i]]
                for j in (None,*range(n)):
                    if j==i or j in descendants[i] or j==parents[i]:continue
                    new_depth=0 if j is None else depths[j]+1
                    if new_depth+heights[i]>max_depth:continue
                    saving=old_cost-(roots[i] if j is None else costs[i,j])
                    depth_saving=(depths[i]-new_depth)*(1+len(descendants[i]))
                    if saving<0 or (not saving and depth_saving<=0):continue
                    key=(saving,depth_saving,-i,-(j if j is not None else -1))
                    if choice is None or key>choice[0]:choice=(key,i,j)
            if choice is None:break
            _,i,j=choice;parents[i]=j
        depths,_,_=shape(parents);key=(cost(parents),sum(depths),tuple(-1 if p is None else p for p in parents))
        if best is None or key<best[0]:best=(key,parents,depths)
    key,parents,depths=best
    result=[dict(parent=j,program=bytes(full[i]) if j is None else patches[i,j],depth=depths[i]) for i,j in enumerate(parents)]
    assert all(len(item['program'])<=448 for item in result)
    return result
