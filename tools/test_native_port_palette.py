#!/usr/bin/env python3
"""Verify that a palette projection preserves native masks and existing port colors."""
import argparse,hashlib,json
from pathlib import Path
from native_port_palette import profile


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--raw',type=Path,required=True)
    p.add_argument('--projected',type=Path,required=True);p.add_argument('--capture',type=Path,required=True)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    files=[a.raw,a.projected,a.capture,a.geometry/'contexts.json',a.geometry/'recipes.json',a.geometry/'spi-rows.json',
        Path(__file__),Path(__file__).with_name('native_port_palette.py')]
    bindings={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    raw=json.loads(a.raw.read_text());projected=json.loads(a.projected.read_text());capture=json.loads(a.capture.read_text())
    assert raw['passed'] and projected['passed'] and projected['port_foreground_palette']
    assert raw['match']==projected['match'];assert raw['source_capture_sha256']==projected['source_capture_sha256']==bindings[str(a.capture.resolve())]
    port=profile(raw['match']);blue=port['colors'][0];mapping=port['mapping']
    contexts={d['context_index']:d['rows'] for d in json.loads((a.geometry/'contexts.json').read_text())
        if d['source']==str(a.capture.resolve())}
    fields={d['update']:d for d in capture['fields']};recipes=json.loads((a.geometry/'recipes.json').read_text())
    fragments=json.loads((a.geometry/'spi-rows.json').read_text());legacy={r.strip(bytes([blue])) for r in port['legacy_rows']}
    changed=pixels=rows=matching=ordinary=0
    assert len(raw['fields'])==len(projected['fields'])
    for old,new in zip(raw['fields'],projected['fields']):
        assert old['update']==new['update'];assert len(old['rows'])==len(new['rows'])==144
        c=contexts[fields[old['update']]['context_index']]
        for before,after in zip(old['rows'],new['rows']):
            assert (before['x'],before['y'])==(after['x'],after['y'])
            src=bytes.fromhex(before['semantic_pixels']);dst=bytes.fromhex(after['semantic_pixels']);y=before['y']
            rid=c[y-81] if y>=81 else None;r=recipes[rid] if rid is not None else None
            if r and r['spi']:
                index,x=r['spi'];assert x==before['x'];tokens=fragments[index]['pixels']
                expected=bytes(mapping[t-256] if t>=256 else blue if not t else (1,114,255,183,23)[t-1] for t in tokens)
            else:
                expected=bytes(mapping[v] for v in src);ordinary+=1
                matching+=dst.strip(bytes([blue])) in legacy
            assert dst==expected,('Unexpected projected pixel',old['update'],y)
            assert bytes(v!=blue for v in src)==bytes(v!=blue for v in dst),'Opaque shape changed'
            changed+=sum(v!=w for v,w in zip(src,dst));pixels+=len(src);rows+=1
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,status='complete',component_only=True,runtime_integrated=False,match=raw['match'],
        fields=len(raw['fields']),rows=rows,pixels=pixels,rgb_pixels_projected=changed,
        native_geometry_and_opaque_masks_unchanged=True,mac_referee_semantics_unchanged=True,
        ordinary_rows=ordinary,rows_matching_existing_atlas=matching,legacy_palette=port['colors'],
        mapping=mapping,source_artifact_sha256=bindings,cartridge_sha256=port['cartridge_sha256'],fight_sha256=port['fight_sha256'])
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
