#!/usr/bin/env python3
"""Check exact FC67 reuse with actual FG64 stage/legacy scalar/real SPI."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def cached_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("'PunchOutNativeForegroundRows.c'", "'NativeForegroundRowsCached.c','NativeForegroundCacheCheck.s'")
    replace("assert len(bus.stores)-stores==432", "assert len(bus.stores)-stores==683")
    replace("    cases=[];fixtures=[];baselines=[]", "    cases=[];fixtures=[];baselines=[];cache_hits=[]")
    replace("            assert all(at<=p<at+432 for p,v in bus.stores[stores:])", "            allowed=set(range(at,at+432))|set(range(31232+88,31232+288))|set(range(layout['native_foreground_cache']['tail_address'],layout['native_foreground_cache']['tail_address']+49))|{31232+86}\n            assert all(p in allowed for p,v in bus.stores[stores:])")
    replace("            assert all(x==y or at<=i<at+432 for i,(x,y) in enumerate(zip(before,bus.image)))", "            assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(before,bus.image)))")
    marker="            if True:\n"
    assert source.count(marker)==1
    extra='''            cold_image=bytes(bus.image);mem[work:work+324]=b'\\xcc'*324
            mem[epoch]=78;mem[state+21]=3;mem[frame+5]=0;stores=len(bus.stores)
            ok,warm=call('PO_NativeForegroundRows_Fill',args)
            assert ok and mem[frame+5]==1 and mem[frame+4]==78 and mem[state+21]==0
            assert not bus.stores[stores:] and bytes(bus.image)==cold_image
            assert bytes(bus.image[at:at+432])==expected and warm<clocks and warm<124440
            assert call('PO_NativeForegroundRows_Ready',{24:frame&255,25:frame>>8})[0]
            row['exact_input_hit_clocks']=warm;cache_hits.append(dict(match=match,snapshot=index,clocks=warm,table_bytes_written=0,epoch_changed=True,IRQ_workspace_overwritten=True))
'''
    source=source.replace(marker,extra+marker)
    replace("    assert all(at<=p<at+432 for p,v in bus.stores[stores:])", "    assert all(at<=p<at+432 or p==31232+86 for p,v in bus.stores[stores:])")
    replace("    assert all(x==y or at<=i<at+432 for i,(x,y) in enumerate(zip(before,bus.image)))", "    assert all(x==y or at<=i<at+432 or i==31232+86 for i,(x,y) in enumerate(zip(before,bus.image)))\n    assert bus.image[31232+86]==0")
    replace("        active_raster_storage_unchanged=True", "        exact_input_cache=True,exact_input_cache_hits=cache_hits,new_SPI_allocated_bytes=49,inline_snapshot_bytes=200,additional_static_SRAM_bytes=0,assembly_snapshot_comparison=True,active_raster_storage_unchanged=True")
    replace("    for path,h in bindings.items():assert", "    for path in (ROOT/'tools/test_native_cached_foreground_rows.py',ROOT/'src/PunchOutNativeForegroundRows.c'):bind(path)\n    for path,h in bindings.items():assert")
    replace("print('PASS AVR interval rows',row,flush=True)", "print('PASS cached AVR foreground',match,index,clocks,warm,flush=True)")
    return source

def main():
    base=ROOT/'tools/test_native_foreground_read_spi_rows.py';source=base.read_text()
    old="    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))"
    assert source.count(old)==1
    source=source.replace(old,"    source=cached_variant(source)\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),cached_variant=cached_variant))
if __name__=='__main__':main()
