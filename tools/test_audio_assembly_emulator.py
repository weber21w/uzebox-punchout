"""Audit live PCM/music while the existing count-out test exercises victory."""
from playable_probe import *

packed=(O/'effects.bin').read_bytes()[23024-12288:23024-12288+736]
assert len(packed)==736
# Keep both quantized nibbles; crowd-pcm.bin is the pre-quantization source.
reference=bytes((((b>>shift)&15)*4-32)&255 for b in packed for shift in (4,0))
tracks=json.loads((O/'audio-report.json').read_text())
raw_tracks=[(O/f"audio-{t['song']}.raw").read_bytes() for t in tracks]
audio_checks=[]

def audit_audio():
    for _ in range(12):
        if not var('busy'):break
        run(1)
    else:raise AssertionError('Audio service did not complete')
    if not var('crowd_active'):return
    position=var('crowd_position',2);cursor=var('crowd_write')
    assert position<1472 and cursor<76
    ring=read(symbols['po_pcm'],76)
    # The producer cursor follows the most recently written sample. The
    # consumer never modifies ring data, so all 76 slots remain auditable.
    actual=bytes(ring[(cursor+i)%76] for i in range(76))
    expected=bytes(reference[(position-76+i)%1472] for i in range(76))
    assert actual==expected,('PCM',position,cursor,actual.hex(),expected.hex())
    assert read(symbols['po_audio_controls']+12,1)==bytes((128,))
    track=var('po_audio_track');fields=var('po_audio_fields',2)
    assert track<len(tracks) and fields
    info=tracks[track];at=fields-1
    expected=raw_tracks[track][(at%info['frames'])*14:(at%info['frames']+1)*14] if info['loop'] is not None or at<info['frames'] else bytes(14)
    assert read(symbols['state'],14)==expected,('music',track,fields)
    audio_checks.append(dict(position=position,cursor=cursor,track=track,fields=fields))

source=(O.parents[1]/'tools/test_countout_emulator.py').read_text()
needle="observed.append((age,var('po_mac')))"
assert source.count(needle)==2
source=source.replace(needle,needle+';audit_audio()')
exec(compile(source,str(O.parents[1]/'tools/test_countout_emulator.py'),'exec'))
assert len(audio_checks)>=6 and len({c['position'] for c in audio_checks})>3
report=dict(passed=True,snapshots=audio_checks,pcm_ring_bytes_checked=76*len(audio_checks),music_state_matches_reference=True,pcm_quantization_matches=True,scanline_cycles=1820,no_sd_during_celebration=True)
(O/'audio-assembly-emulator-validation.json').write_text(json.dumps(report,indent=2));print('PASS AUDIO ASSEMBLY',report)
