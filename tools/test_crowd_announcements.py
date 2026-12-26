"""Every crowd profile must retain KO/TKO and GET UP! body colors."""
from pathlib import Path
import hashlib,json,os,struct
from build_crowd_assets import announcement_palette_cells

R=Path(__file__).resolve().parents[1]
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
expected=announcement_palette_cells();checks=0;profiles=0
for match in range(14):
    cw=(O/f'CW{match:02}.DAT').read_bytes()
    at=512+cw[8]*32+3840
    for profile in range(cw[10]):
        for code,color in expected.items():
            actual=cw[at+profile*896+320+384+code]
            assert actual==color,(match,profile,code+64,actual,color)
            checks+=1
        profiles+=1
report=dict(passed=True,matches=14,profiles=profiles,palette_cells_checked=checks,
    protected_codes=sorted(code+64 for code in expected),
    elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'announcement-palette-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
