"""Build a held-frame scatter-raster diagnostic, not a playable cartridge."""
import hashlib,json
from pathlib import Path
import probe_128k_round_scanout as probe
from triplet_movie_raster import source

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-movie-raster'
MAIN=r'''
volatile uint8_t crop_mode,crop_ready,crop_banks;
int main(void){
    mark_stack();SetRenderingParameters(16,0);po_enabled=0;
    PORTD|=_BV(PD6);DDRD|=_BV(PD6);crop_banks=SpiRamInitGetSize();
    po_scene_palette=1;crop_ready=1;SetRenderingParameters(16,192);
    for(;;)WaitVsync(1);
}
'''


def main():
    # The existing diagnostic builder calls its module-level raster factory.
    # Override only this process; all canonical sources/artifacts stay intact.
    probe.raster_source=source
    probe.link_and_pack(OUT,MAIN,bytes(512))
    report=dict(diagnostic_only=True,gameplay=False,capacity=131072,
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/triplet_movie_raster.py',OUT/'PlayableMode/videoMode.s')},
        elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest())
    (OUT/'build.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
