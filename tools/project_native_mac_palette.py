#!/usr/bin/env python3
"""Keep native fragment geometry and project only foreground colors to port art."""
import argparse,hashlib,json
from pathlib import Path
from native_port_palette import profile


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    source={n:json.loads((a.geometry/n).read_text()) for n in ('functions.json','recipes.json','spi-rows.json','validation.json')}
    fragments=source['spi-rows.json'];changes=0;profiles={}
    for f in fragments:
        if f['match']<0:assert not any(v>=256 for v in f['pixels']);continue
        port=profile(f['match']);profiles[f['match']]={k:v for k,v in port.items() if k!='legacy_rows'}
        for i,v in enumerate(f['pixels']):
            if v<256:continue
            mapped=256+port['mapping'][v-256];changes+=v!=mapped;f['pixels'][i]=mapped
    # All compiled foreground loads used by these captures already have the
    # port's exact color. Reject instead of silently changing shared functions.
    for recipe in source['recipes.json']:
        if recipe['spi'] is None:continue
        match=fragments[recipe['spi'][0]]['match']
        if match<0:continue
        mapping=profile(match)['mapping']
        for fid,left in recipe['entries']:
            for x,color,lookup in source['functions.json'][fid]['points']:
                if lookup:assert mapping.get(color,color)==color,(match,fid,color,'Compiled color needs explicit relocation')
    for name in ('functions.json','recipes.json','contexts.json'):(a.output/name).write_bytes((a.geometry/name).read_bytes())
    (a.output/'spi-rows.json').write_text(json.dumps(fragments)+'\n')
    report=source['validation.json'];report.update(port_foreground_palette=True,foreground_color_occurrences_projected=changes,
        source_geometry=str(a.geometry.resolve()),projection_profiles=profiles,
        geometry_unchanged=True,mac_referee_colors_unchanged=True,
        source_geometry_files_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in a.geometry.glob('*.json')})
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Projected',changes,'foreground color occurrences; geometry unchanged')
if __name__=='__main__':main()
