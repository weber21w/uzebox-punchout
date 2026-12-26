#!/usr/bin/env python3
"""Run the unchanged source-pixel/captured-input differential on NR44."""
import hashlib
import json
from pathlib import Path
import sys

import test_native_row_packed as shared
from native_row_predict_packed import PredictRows


def main():
    # Share the same independent pixel oracle and captured native C inputs as
    # NR43; substituting a new expected-image generator would weaken this test.
    shared.PackedRows = PredictRows
    shared.main()
    output = Path(sys.argv[sys.argv.index('--output')+1])
    report_path = output/'validation.json'
    report = json.loads(report_path.read_text())
    assert report['passed']
    for name in (__file__,'native_row_predict.py','native_row_predict_packed.py'):
        path = Path(name)
        if not path.is_absolute():
            path = Path(__file__).parent/path
        report['source_bindings'][str(path.resolve())] = hashlib.sha256(path.read_bytes()).hexdigest()
    report['format'] = 'NR44'
    report['AVR_predictive_decoder_verified'] = False
    report_path.write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    main()
