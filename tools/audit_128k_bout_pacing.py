"""Audit complete reference-bout cadence and the compact renderer's coverage.

This deliberately reports incomplete 128-KiB coverage as a failure rather
than treating a bounded opening test as a whole-bout pacing pass.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--compact',type=Path,required=True)
    p.add_argument('--timing-report',type=Path,help='saved runtime report for this exact compact cartridge')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--require-complete',action='store_true',help='exit unsuccessfully unless whole-bout verification passes')
    args=p.parse_args()
    reference=json.loads((args.reference/'bout-pacing.json').read_text())
    rows=json.loads((args.reference/'pose-trace.json').read_text())
    assert reference['complete_bout'] and rows[-1].get('fight_over')
    assert reference['updates']==len(rows) and rows[-1]['tick']==len(rows)
    assert [r['tick'] for r in rows]==list(range(1,len(rows)+1))
    gaps=[dict(update=b['tick'],fields=b['field']-a['field'],pose=b['pose'],mac=b['mac'])
          for a,b in zip(rows,rows[1:]) if b['field']-a['field']>1]
    histogram=Counter(b['field']-a['field'] for a,b in zip(rows,rows[1:]))
    compact=json.loads((args.timing_report or args.compact/'stream-timing.json').read_text())
    image=args.compact/'PORASTER.UZE'
    digest=hashlib.sha256(image.read_bytes()).hexdigest()
    assert digest==compact['diagnostic_sha256'],'Stale compact-runtime timing report'
    limit=compact['last_idle_update_field']
    def first(key,value,default=65536):
        return next((r['tick'] for r in rows if r[key]==value),default)
    first4,first3,first2=first('pose',4),first('pose',3),first('pose',2)
    retained_return=next((r['tick'] for r in rows if r['pose']==17 and r['tick']>200),65536)
    # These are the concrete resident slots and the replacement performed by
    # idle_cycle_probe. Do not infer residency from a pose appearing earlier.
    def available(row):
        pose=row['pose'];tick=row['tick']
        retained=compact.get('retained_punch',{})
        retained_verified=(retained.get('pose')==17 and retained.get('address')==12416 and
                           compact.get('retained_punch_reused_field')==retained_return and
                           compact.get('retained_punch_bytes_matched')==retained.get('bytes'))
        retained_verified=retained_verified and tick<retained.get('retired_at_update',65536)
        count_verified=(compact.get('count_pose',{}).get('pose')==4 and
                        compact.get('count_pose_ready_field',65536)<first4 and
                        compact.get('count_pose_bytes_matched')==3544)
        late=compact.get('neutral_bout_records',{})
        late_verified=(compact.get('late_pose_records_ready_field',65536)<first3 and
                       late.get('pooled_pose_bytes')==3544)
        resident=compact.get('punching',{}).get('resident_reactions',{})
        if str(pose) in resident and compact.get('first_resident_reaction_fields',{}).get(str(pose))==first('pose',pose):
            return True
        return (pose in (0,1,33,34,35) or (pose==17 and (tick<=106 or retained_verified)) or
                (pose==21 and tick>=first('pose',21)) or
                (pose==4 and count_verified and first4<=tick<(first3 if compact.get('punching') else late.get('pose4_retired_at_update',65536))) or
                (pose==3 and late_verified and tick>=first3) or (pose==2 and late_verified and tick>=first2) or
                (pose==8 and compact.get('punching',{}).get('pose')==8 and compact.get('first_reaction8_field')==first('pose',8)))
    missing_pose=next((r for r in rows if r['pose'] is not None and not available(r)),None)
    supported_mac=compact.get('supported_mac_poses',[0,8])
    if compact.get('fall_mac_ready_field',65536)>=first('mac',14):
        supported_mac=[p for p in supported_mac if p in (0,8)]
    if compact.get('late_mac_records_ready_field',65536)>=first('mac',46):
        supported_mac=[p for p in supported_mac if p<46]
    missing_mac=next((r for r in rows if r['mac'] is not None and r['mac'] not in supported_mac),None)
    reasons=[]
    if limit<len(rows):reasons.append(dict(reason='bounded_runtime_stops_before_bout_end',first_update=limit+1,required_updates=len(rows)))
    if missing_pose:reasons.append(dict(reason='required_opponent_pose_not_resident',request=missing_pose))
    if missing_mac:reasons.append(dict(reason='required_mac_animation_not_integrated',request=missing_mac))
    if limit>=len(rows):
        checks=dict(fight_over=compact.get('neutral_bout_complete') is True,
            core_states=compact.get('idle_core_states_matched',0)+compact.get('early_core_states_matched',0)==len(rows),
            hud_frames=compact.get('idle_hud_frames_matched',0)+compact.get('early_hud_frames_matched',0)==len(rows)-1,
            live_crowd=compact.get('live_crowd_updates_matched',0)==len(rows)-10,
            opponent_rows=compact.get('idle_raster_rows_checked',0)==(len(rows)-10)*152,
            mac_frames=compact.get('idle_mac_frames_matched',0)==len(rows)-10,
            original_handoff=compact.get('handoff_field')==469 and compact.get('first_fight_raster_field')==469 and compact.get('handoff_marker_lateness')==0,
            entrance_pacing=not compact.get('late_commits'),
            publication_cadence=compact.get('idle_publication_cadence')==dict(first_update=10,last_update=len(rows),one_field_intervals=len(rows)-9,missed_fields=0),
            stack_margin=compact.get('untouched_stack_guard_bytes',0)>=16)
        for name,passed in checks.items():
            if not passed:reasons.append(dict(reason='required_complete_bout_check_missing',check=name))
    report=dict(whole_bout_verified=not reasons,scope=reference['scope'],
        reference_complete_bout=True,reference_updates=len(rows),
        reference_display_fields=rows[-1]['field'],reference_publication_delta_histogram=dict(histogram),
        reference_missed_display_fields=sum(g['fields']-1 for g in gaps),reference_stalls=gaps,
        reference_cartridge_sha256=reference['cartridge_sha256'],
        compact_verified_updates=limit,compact_cartridge_sha256=digest,
        compact_handoff_field=compact['handoff_field'],blockers=reasons)
    if not reasons:
        report.update(compact_display_fields=limit,compact_missed_display_fields=0,
            compact_publication_delta_histogram={'1':len(rows)-1},
            reference_stall_updates_eliminated=[g['update'] for g in gaps])
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if args.require_complete and not report['whole_bout_verified']:
        raise SystemExit(1)


if __name__=='__main__':main()
