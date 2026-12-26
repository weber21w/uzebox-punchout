"""Prepare exact fight graphics in retired movie input space during playback."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_crowd_assets import descriptors
from compressed_pickle import load as load_capture
from probe_128k_round_buffers import CAPACITY, ROOT, resource
from probe_128k_round_scanout import link_and_pack
from probe_128k_timed_returns import SECTOR, TIMED_MAIN, exercise, instrument, payload_for
from resident_deflate import pack as deflate
from resident_lz import _convert, unpack

BLOCK = 256
MAX_PACKED_BLOCK = 192
ENTRY = struct.Struct('<HB')


PREP_CODE = r'''
extern uint8_t PB_Unpack(uint16_t size,uint16_t bytes,uint8_t epoch);
volatile uint8_t prep_error,prep_left;
volatile uint16_t prep_first,prep_last;
static uint16_t prep_source,prep_target,prep_length;
static uint16_t prep_field=65535;

static void prep_step(void){
    uint16_t age=GetVsyncCounter()-crop_start;
    if(!prep_left || prep_error || prep_field==age || po_anim_due<=age+1)return;
    uint16_t count=prep_length<256?prep_length:256;
    /* Input reads are monotonic. The compressed bytes already copied to
     * the movie's SRAM cache can be reclaimed even if still being decoded. */
    if((uint32_t)po_anim<(uint32_t)prep_target+count)return;
    uint8_t record[3];
    CrowdRead(1,prep_source,record,3);
    uint16_t stored=word(record);
    uint8_t literal=record[2];
    if((literal && stored!=count) || (!literal && (!stored || stored>192))){
        prep_error=1;
        return;
    }

    /* The movie inflater is idle here. Only PB_Unpack's input range
     * overlaps its 25-byte state; the stream caches in sector stay live. */
    ResidentState saved;
    if(!literal)memcpy(&saved,RESIDENT_STATE,sizeof saved);
    uint8_t *output=(uint8_t*)po_commands+512;
    uint8_t epoch=po_epoch;
    if(literal){
        SpiRamReadInto(1,prep_source+3,output,count);
    }else{
        SpiRamReadInto(1,prep_source+3,po_lines+256,stored);
        if(!PB_Unpack(count,stored,epoch)){
            memcpy(RESIDENT_STATE,&saved,sizeof saved);
            if(epoch==po_epoch)prep_error=2;
            return;
        }
        memcpy(RESIDENT_STATE,&saved,sizeof saved);
    }
    if(epoch!=po_epoch)return;
    SpiRamWriteFrom(0,prep_target,output,count);
    if(epoch!=po_epoch)return;

    prep_source+=3+stored;
    prep_target+=count;
    prep_length-=count;
    if(prep_first==65535)prep_first=age;
    prep_last=GetVsyncCounter()-crop_start;
    prep_field=age;
    --prep_left;
}
'''


def timed_main():
    insert = '    uint16_t blocks=word(sector+6),audio=word(sector+8),history=-window;'
    assert TIMED_MAIN.count(insert) == 1
    main = TIMED_MAIN.replace(insert, insert + r'''
    prep_source=word(sector+10);
    prep_target=source;
    prep_length=word(sector+12);
    prep_left=(prep_length+255)>>8;
    prep_first=65535;''')
    schedule = '        intro_prefetch();'
    assert main.count(schedule) == 1
    return PREP_CODE + main.replace(schedule, schedule + r'''
        /* The scene keeps priority. Prepare one block per field, after its
         * back buffer and decoded lookahead are ready, outside tight tails. */
        if(po_buffer_ready==1 && po_anim_due>po_age+1 &&
           (!po_stream_left || po_ready==(po_window>>8)))prep_step();''')


def pose_pixels(fight, pose):
    pose_count, height = struct.unpack_from('<HB', fight, 10)
    assert 0 <= pose < pose_count
    descriptor = struct.unpack_from('<I', fight, 32)[0] - 32768
    offset, length = struct.unpack_from('<HH', fight, 320 + pose * 4)
    rows = descriptors(fight[descriptor + offset:descriptor + offset + length], height)
    assert len(rows) == height
    body = bytearray()
    for lo, hi, flags in rows:
        source = (lo | hi << 8 | (flags & 128) << 9) - 32768
        assert 512 <= source and source + 32 <= descriptor
        body.extend(fight[source:source + 32])
    body.extend(flags & 127 for _, _, flags in rows)
    return bytes(body)


def prepare_graphics(cartridge, match, round_number, *, selected_pose=None):
    fight = resource(cartridge, match)
    pose_count, height = struct.unpack_from('<HB', fight, 10)
    selector = load_capture(ROOT / 'build/complete-round-returns' /
                            f'm{match:02}-r{round_number}.bin')['handoff_ram'][0xA1]
    pose = fight[64 + selector] if selected_pose is None else selected_pose
    if pose >= pose_count:
        pose = 0  # The shipping renderer starts with pose zero when unmapped.
    body = pose_pixels(fight, pose)
    ring_address = struct.unpack_from('<I', fight, 40)[0] - 32768
    size, blocks = struct.unpack_from('<HH', fight, ring_address)
    ring = unpack(fight[ring_address + 4:ring_address + size], blocks * BLOCK)
    assert len(ring) == 7168
    crowd = ring[3840:6400] + bytes(64)
    return ring + body + crowd * 2, dict(selector=selector, pose=pose, pose_rows=height,
                                         ring_bytes=len(ring), pose_bytes=len(body),
                                         crowd_bytes=2 * len(crowd))


def attach_prep(wire, graphics, window, *, literal_ranges=(), optimal=False):
    target = struct.unpack_from('<H', wire, 2)[0]
    packed = bytearray()
    compressed_blocks = 0
    for at in range(0, len(graphics), BLOCK):
        raw = graphics[at:at + BLOCK]
        encoded = _convert(deflate(raw, 9))
        if optimal:
            from resident_lz import _optimal
            encoded=min((encoded,_optimal(raw,8,window_bytes=255)),key=len)
        # PB_Unpack supports one 256-byte history page, including overlap.
        literal = (len(encoded) >= len(raw) or len(encoded) > MAX_PACKED_BLOCK or
                   any(at<end and at+len(raw)>start for start,end in literal_ranges))
        payload = raw if literal else encoded
        if not literal:
            assert unpack(payload, len(raw)) == raw
            compressed_blocks += 1
        packed.extend(ENTRY.pack(len(payload), literal))
        packed.extend(payload)
    assert target + len(graphics) <= min(len(wire), 65536)
    # Keep prep in bank 1 and leave the shipping inflater's final read-ahead.
    source = max(65536, len(wire) + SECTOR)
    wire.extend(bytes(source - len(wire)))
    wire.extend(packed)
    wire.extend(bytes((-len(wire)) % SECTOR))
    assert len(wire) <= CAPACITY - window, (len(wire), window)
    struct.pack_into('<H', wire, 0, len(wire) // SECTOR)
    struct.pack_into('<HH', wire, 10, source - 65536, len(graphics))
    return target, dict(prep_source=source, prep_target=target, prep_packed_bytes=len(packed),
                        prep_compressed_blocks=compressed_blocks,
                        prep_total_blocks=(len(graphics) + BLOCK - 1) // BLOCK,
                        free_before_history=CAPACITY - window - len(wire))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--match', type=int, choices=range(14), default=11)
    parser.add_argument('--round', type=int, choices=(2, 3), default=2)
    parser.add_argument('--port', type=int, default=19019)
    parser.add_argument('--verify-all-frames', action='store_true')
    args = parser.parse_args()
    out = args.out.resolve()
    emulator = ROOT.parents[1] / 'tools/CUzeboxEX/cuzebox'
    cartridge = (ROOT / 'default/PUNCHOUT.UZE').read_bytes()
    history = 14 if args.match == 4 else None
    wire, frames, handoff, packed, window = payload_for(cartridge, args.assets, args.match, args.round, 8, history)
    graphics, detail = prepare_graphics(cartridge, args.match, args.round)
    target, layout = attach_prep(wire, graphics, window)
    link_and_pack(out, timed_main(), wire, transform=instrument,
                  extra_flags=('-DPO_SHARED_SCENE_READ=1','-DPB_OUTPUT=po_commands+512'), assembly=(ROOT / 'src/PackingDecode.s',))
    report = exercise(out, emulator, args.port, frames, handoff, prepared=(target, graphics),
                      verify_all_frames=args.verify_all_frames)
    report.update(match=args.match, round=args.round, handoff_field=handoff,
                  fields_prepared_before_handoff=handoff-report['prep_last_field'],
                  movie_packed_bytes=packed, history_bytes=window, payload_bytes=len(wire),
                  cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),
                  diagnostic_sha256=hashlib.sha256((out / 'PORASTER.UZE').read_bytes()).hexdigest(),
                  **detail, **layout)
    (out / 'prep-timing.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)
    assert not report['late_commits'] and report['handoff_marker_lateness'] == 0, report
    assert report['fields_prepared_before_handoff'] > 0, report


if __name__ == '__main__':
    main()
