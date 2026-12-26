"""Bundle only the runnable UZE, generated SD files and setup instructions."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
root=Path(__file__).resolve().parents[1]
out=root/'default/resident'
manifest=json.loads((out/'manifest.json').read_text())
target=root/'default/PUNCHOUT-SD.zip'
with ZipFile(target,'w',ZIP_DEFLATED) as archive:
    archive.write(root/'default/PUNCHOUT.UZE','PUNCHOUT.UZE')
    for profile in manifest['profiles']:
        archive.write(out/profile['file'],profile['file'])
    archive.write(root/'docs/sd_spi_gallery.md','README.md')
print(target,target.stat().st_size,'bytes')
