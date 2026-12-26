"""Compare diagnostic and compact fight builds frame by frame on the host.

This checks optimization equivalence, not accuracy against the NES ROM.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--cc', default='gcc')
    args = p.parse_args()
    root = args.project_root.resolve()
    import sys
    sys.path.insert(0, str(root / 'tools'))
    from test_live_fight_graphics_bridge import write_stubs

    # Serialize individual members to avoid layout/padding differences. Keep
    # every nested VM and all window fields used by the gameplay path.
    header = (root / 'src/PunchOutCore.h').read_text()
    core, frame = header.split('} PunchOutCore;', 1)
    core = core[core.index('typedef struct'):]
    frame = frame[:frame.index('} PunchOutRenderState;')]
    def members(text):
        text = re.sub(r'#if PO_DIAGNOSTICS\n.*?#endif', '', text, flags=re.S)
        return re.findall(r'^\s*\w+\s+(\w+)(?:\[[^\]]+\])?;', text, re.M)
    core_members, frame_members = members(core), members(frame)
    types = {}
    for path in (root / 'src').glob('*.h'):
        for body, name in re.findall(r'typedef struct\s*\{(.*?)\}\s*(\w+);', path.read_text(), re.S):
            types[name] = body
    def emit_member(expression, kind):
        if kind in ('u8', 'u16'):
            return f'emit(&{expression}, sizeof({expression}));'
        body = re.sub(r'#if PO_DIAGNOSTICS\n.*?#endif', '', types[kind], flags=re.S)
        code = ''
        for line in body.splitlines():
            match = re.match(r'\s*(\w+)\s+(\w+)(?:\[[^\]]+\])?;', line)
            if match:
                code += emit_member(expression + '.' + match[2], match[1])
            elif '*' in line and ';' in line:
                assert line.strip() == 'const u8 *stream;', line
                # Host addresses differ between executables; compare stream
                # presence and all stream bytes, plus source address/length.
                code += f'present = {expression}.stream != 0; emit(&present, 1);'
                code += f'if(present) emit({expression}.stream, {expression}.stream_len);'
        return code
    writes = emit_member('c', 'PunchOutCore') + emit_member('r', 'PunchOutRenderState')
    harness = '''#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include "PunchOutCore.h"
static PunchOutCore c; static PunchOutRenderState r;
static uint32_t random_state = 0x8319;
static unsigned used; static unsigned char buffer[4096]; static u8 present;
static void emit(const void *p, size_t n) { if (used + n > sizeof(buffer)) exit(2); memcpy(buffer + used, p, n); used += n; }
int main(void) {
  unsigned match, scenario, f; u8 input = 0;
  for (match = 0; match < PO_MATCH_COUNT; ++match) {
    for (scenario = 0; scenario < 4; ++scenario) {
      PO_Init(&c); PO_StartMatch(&c, match);
      for (f = 0; f < 4096; ++f) {
        random_state ^= random_state << 13;
        random_state ^= random_state >> 17;
        random_state ^= random_state << 5;
        if (scenario == 0) input = 0;
        if (scenario == 1) input = (f & 3) ? 0 : ((f & 4) ? PO_INPUT_A : PO_INPUT_B);
        if (scenario == 2 && !(f % 11)) input = (u8)random_state;
        if (scenario == 3) {
          input = (u8)random_state;
          /* Exercise low stamina, stars, and near-end clock transitions. */
          if (!(f % 256)) { c.mac_stamina = 1; c.opponent_stamina = 1;
            c.mac_stars = 3; c.clock_min = 2; c.clock_sec = 59; }
        }
        PO_SetInput(&c, input); PO_Frame(&c, &r);
        used = 0;
        WRITES
        fwrite(buffer, 1, used, stdout);
      }
    }
  }
  return ferror(stdout) ? 1 : 0;
}
'''.replace('WRITES', writes)
    sources = [s for s in (root / 'src').glob('PunchOut*.c')
               if s.name != 'PunchOutRenderStub.c']
    digests = []
    with tempfile.TemporaryDirectory(prefix='po-core-') as temp:
        tmp = Path(temp)
        write_stubs(tmp / 'include')
        (tmp / 'main.c').write_text(harness)
        # Binary stdout is needed on Windows; redirect via freopen in the C
        # harness to avoid CRT newline conversion of state bytes.
        harness = harness.replace('unsigned match, scenario, f;',
                                  'freopen("trace.bin", "wb", stdout); unsigned match, scenario, f;')
        (tmp / 'main.c').write_text(harness)
        for diagnostics in (1, 0):
            exe = tmp / f'core-{diagnostics}.exe'
            subprocess.run([args.cc, '-std=c99', '-O2', '-fsigned-char',
                            f'-DPO_DIAGNOSTICS={diagnostics}',
                            '-I' + str(tmp / 'include'), '-I' + str(root / 'src'),
                            *map(str, sources), str(tmp / 'main.c'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], cwd=tmp, check=True)
            digest = hashlib.sha256()
            with (tmp / 'trace.bin').open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
            digests.append(digest.hexdigest())
    assert digests[0] == digests[1], 'Gameplay/render traces differ between configurations'
    report = dict(passed=True, matches=14, scenarios_per_match=4,
                  frames_compared=14 * 4 * 4096, trace_sha256=digests[0],
                  core_members_compared=len(core_members), render_members_compared=len(frame_members),
                  scope='Host equivalence of full and compact core; not ROM parity or AVR timing')
    out = root / 'default/logic-budget-compact'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
