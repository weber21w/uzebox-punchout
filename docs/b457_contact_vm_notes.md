# `$B457-$B530` contact VM notes

V11 added `PunchOutContactVM.c/.h`, a narrow translation of the fixed-bank contact/control path beginning at `$B457`.

The important confirmed write remains:

```asm
B4CF: A9 02    LDA #$02
B4D1: 85 36    STA $36
```

That write feeds `$B10A`; low bit 1 in `$36` selects action-set `$07`.

## Translated downstream contact path

The C contact VM routes Mac hit events through the same RAM shape used by `$B457`:

- `$CF` enables the contact routine.
- `$D5/$D7` high bits route through the active-contact branch.
- `$03C3` is the contact countdown.
- `$0322` receives the decoded freeze/hit-stop timer.
- `$03C5/$03CB` receive contact-byte flags.
- `$36` receives `$02` only after the `$B457` countdown path completes.
- `$60/$61/$70` receive the late-frame animation/sound request shape.

## v37 contact-byte selector bridge

The upstream ROM routine that chooses the exact contact byte and sets `$CF/$D5/$D7` is still not fully translated. v37 replaces the old body-only queue with one centralized provisional selector:

| Mac hit kind | Contact byte | `$0322` freeze | `$03C5` | `$03CB` | Downstream `$36` |
|---|---:|---:|---:|---:|---:|
| body | `$20` | `6` | `1` | `0` | `$02` |
| head | `$10` | `3` | `0` | `0` | `$02` |
| counter | `$60` | `6` | `1` | `1` | `$02` |
| star | `$30` | `9` | `1` | `0` | `$02` |

This is not final contact parity. The downstream `$B4A2-$B4D1` decode is translated, but the byte selection above is a controlled bridge until the original hitbox/contact-byte source tables are found. The benefit is that every Mac-hit type now shares one replacement point instead of mixing the `$B457` VM for body hits with the older direct `$36` control bridge for head/counter/star hits.

## Runtime routing

`PunchOutCore.c` now routes these control reasons through `PO_ContactVM_QueueMacHit()`:

```text
MAC_BODY_HIT    -> body contact byte
MAC_HEAD_HIT    -> head contact byte
MAC_COUNTER_HIT -> counter contact byte
MAC_STAR_HIT    -> star contact byte
```

v39 also routes opponent whiff and opponent-hit control reasons through `PO_ContactVM_QueueOpponentInteraction()` before synchronizing the existing control debug fields:

```text
OPPONENT_WHIFF -> bridge write $36=$08 -> selector hint $02
OPPONENT_HIT   -> bridge write $36=$02 -> selector hint $07
```

These two paths do not yet run through the `$B457` contact-byte countdown because the upstream opponent-hit/whiff routines are still not translated. They are deliberately named as a selector bridge so the remaining direct-control dependency is removed without pretending the path is exact.

## Remaining blockers

The next routines to translate are still the upstream contact-byte / hitbox selectors and frame-path callers around:

```text
$C291
$C3D9
$C4E7
$B530
```

Those routines should eventually replace the temporary byte table in `ContactByteForHitKind()`, the opponent selector bridge in `PO_ContactVM_QueueOpponentInteraction()`, and the current `$90/$39` bridge used after `$B457` writes `$36=$02`.


## v39 bridge table

Generated trace: `docs/contact_control_bridge_trace.csv`.

| reason | path | contact byte | `$36` | selected hint | `$0322` | `$03C5` | `$03CB` |
|---|---|---:|---:|---:|---:|---:|---:|
| mac body hit | `$B457` contact byte | `$20` | `$02` | `$07` | `6` | `1` | `0` |
| mac head hit | `$B457` contact byte | `$10` | `$02` | `$07` | `3` | `0` | `0` |
| mac counter hit | `$B457` contact byte | `$60` | `$02` | `$07` | `6` | `1` | `1` |
| mac star hit | `$B457` contact byte | `$30` | `$02` | `$07` | `9` | `1` | `0` |
| opponent whiff | selector bridge | `$00` | `$08` | `$02` | `0` | `0` | `0` |
| opponent hit | selector bridge | `$00` | `$02` | `$07` | `0` | `0` | `0` |

## v40 `$0322` contact-freeze gate

Earlier versions decoded the `$B4A2-$B4D1` contact byte into `$0322`, but the main fight frame did not consume it. v40 adds `PO_ContactVM_FrameFreeze()` and calls it from `PO_Frame()` before Mac input, opponent scheduler stepping, frame-command window application, and fight-contact resolution.

The current frame gate is intentionally narrow:

```text
if $0322 != 0:
	$0322--
	skip normal fight logic for this frame
else:
	run normal fight logic
```

Generated trace: `docs/contact_freeze_gate_trace.csv`.

| Mac hit kind | Contact byte | Freeze frames consumed | First normal frame |
|---|---:|---:|---:|
| body | `$20` | `6` | frame `6` |
| head | `$10` | `3` | frame `3` |
| counter | `$60` | `6` | frame `6` |
| star | `$30` | `9` | frame `9` |

This makes the existing contact-byte decode observable in gameplay: Mac and opponent action timers no longer advance during hit-stop. Exact NES timing can replace this gate later if the original caller also pauses or advances other subsystems differently.

## v41 contact FX ownership

The contact VM now consumes the `$60/$61/$70` effect request emitted by the translated `$B457` completion path. `$60=$81,$61=$48,$70=$48` maps to `PO_CONTACT_FX_MAC_HIT`; consuming the effect clears `$60/$61` so the current debug sound event is one-shot. See `docs/contact_fx_bridge_trace.csv`.


## v42 opponent-hit FX bridge

The `$B457` Mac-hit completion path still emits `$60=$81,$61=$48,$70=$48`. v42 does not change that translated path. It extends the neighboring opponent-interaction bridge so opponent hits also use the contact FX latch instead of a direct core sound write.

Current FX codes consumed by `PO_ContactVM_ConsumeFx()`:

| code | event | render/debug sound | source |
|---:|---|---:|---|
| `$48` | `PO_CONTACT_FX_MAC_HIT` | `1` | translated `$B457` Mac-hit completion |
| `$49` | `PO_CONTACT_FX_OPPONENT_HIT` | `2` | provisional opponent-hit bridge |

Opponent whiff remains a selector-only bridge and leaves `$60/$61/$70` idle.

## v44 contact visual-FX consumption

The contact FX latch now owns both audio and the visible hit timers for decoded fights:

| FX code | Event | Core-visible effects |
|---:|---|---|
| `$48` | `PO_CONTACT_FX_MAC_HIT` | `sound_id=1`, `screen_flash >= 3` |
| `$49` | `PO_CONTACT_FX_OPPONENT_HIT` | `sound_id=2`, `camera_shake >= 5` |

`ApplyMacPunchHit()` and `ApplyOpponentHit()` keep equivalent fallback helpers only for the non-contact-VM path. Generated trace: `docs/contact_visual_fx_bridge_trace.csv`.


## v45 visual FX timer ordering

Contact FX still come from the `$60/$61/$70` latch described in v44. v45 only changes when the core decrements the visible timers derived from that latch. Existing `screen_flash` and `camera_shake` values decay at the start of `PO_Frame()`, before contact processing can consume a new FX event.

This avoids immediately shortening newly queued contact FX:

| Event | v44 first rendered timer | v45 first rendered timer |
|---|---:|---:|
| `$48` Mac-hit flash | `2` | `3` |
| `$49` opponent-hit shake | `4` | `5` |

Generated trace: `docs/contact_visual_fx_timer_order_trace.csv`.

## v46 contact-freeze round-lock clear

A knockout/contact frame can finish the translated `$B457` path, arm `$0322`, and then transition round flow into a non-fight/count phase. Since normal fight logic is locked during that phase, v45 could leave `$0322` stale until the next active fight segment.

v46 adds `PO_ContactVM_ClearFrameFreeze()` and a core-side `ClearContactFreezeIfRoundLocked()` guard. If round flow is no longer in `PO_ROUND_FLOW_PHASE_FIGHT`, the guard clears `$0322/$0321` after contact FX have had a chance to fire. This keeps contact freeze local to active fight frames and prevents delayed post-getup hit-stop. Generated trace: `docs/contact_freeze_round_lock_trace.csv`.

## v47 contact-FX round-lock clear

When round flow leaves the active fight phase, contact-owned FX requests are now cleared with `PO_ContactVM_ClearFx()`. This prevents `$60/$61/$70` requests from waiting through a referee count/get-up sequence and firing late. Generated trace: `docs/contact_fx_round_lock_trace.csv`.

## v48 contact-FX full-latch consume

Normal contact-FX consumption now clears `$70` in addition to `$60/$61`. Earlier versions consumed the event but left `$70` showing the last effect code (`$48` Mac hit or `$49` opponent hit). v48 treats `$60/$61/$70` as one one-shot latch in the active fight path, matching the round-lock cleanup behavior added in v47. Generated trace: `docs/contact_fx_latch_clear_trace.csv`.


## v49 selector cleanup on round lock

The contact VM now owns cleanup of stale low-bit `$36` selector requests when round flow is no longer in the active fight phase. This complements the v46/v47 cleanup of `$0322/$0321` and `$60/$61/$70`.

`PO_ContactVM_ClearSelectorRequest()` clears only pending low-bit `$36` requests and refuses to clear when `$36` bit 7 is set. This keeps selected/locked action-set state intact while preventing a knockout-frame hit-reaction request from being consumed after get-up.

Generated trace: `docs/contact_selector_round_lock_trace.csv`.


## v50 pending `$B457` round-lock cleanup

Round-lock cleanup now also clears the contact VM's internal pending/armed `$B457` state. Earlier cleanup passes cleared output-side state (`$0322/$0321`, `$60/$61/$70`, and pending low-bit `$36`), but a queued Mac-hit could still leave the input-side `$B457` arm bytes live while the referee/count phase blocked normal fight logic.

`PO_ContactVM_ClearPending()` clears:

```text
contact_vm.pending
$CF/$D5/$D7/$C1/$03C1/$03C3/$03C4/$05D2
last contact byte / hit kind / control reason
```

Generated trace: `docs/contact_pending_round_lock_trace.csv`.


## v51 contact flag refresh

The `$B457` contact completion now refreshes both `$03C5` and `$03CB` from the current contact byte on every completed Mac hit. This fixes a stale counter-flag path where a `$60` counter hit could leave `$03CB=1`, then a later `$20/$10/$30` contact would preserve that stale `$03CB` value.

Generated trace: `docs/contact_flag_refresh_trace.csv`.

## v52 reward override sentinel note

The `$B457` contact completion still produces the selector/freeze/FX side of a Mac hit. v52 does not change contact-byte behavior; it tightens the reward side by making `ApplyMacPunchHit()` initialize `damage_override=$FF` and `score_override=$FFFF` before bank-specific reward hooks inspect or replace them. This keeps contact ownership and reward ownership separate while preventing stale/provisional reward override state from depending on the first bank hook.



## v54 selector-bridge sidecar cleanup

v49 cleared stale contact-owned low-bit selector requests in `$36` during round-lock/count phases. Opponent whiff/hit interactions also seed the selector bridge sidecar bytes:

```text
$37=$00
$39=$01
$90=$01
```

v54 adds `selector_bridge_owned` tracking inside `PO_ContactVM`. When round flow is outside the active fight phase and that bridge request is still pending, `PO_ContactVM_ClearSelectorRequest()` now clears `$36` plus `$39/$90` only if those bytes still contain the exact bridge seed values. If `$36` is already locked/selected or another VM has advanced `$39/$90`, the cleanup leaves scheduler-owned state alone and only drops contact ownership.

Generated trace: `docs/contact_selector_bridge_clear_trace.csv`.


## v55 selector-bridge ownership release

v54 added `selector_bridge_owned`, but ownership was only cleared by round-lock cleanup. v55 adds an active-fight release path: after `PO_ActionSetVM_TrySelect()` consumes an opponent hit/whiff bridge request, `PO_ContactVM_ReleaseSelectorBridgeIfConsumed()` drops contact ownership without clearing RAM sidecar bytes.

The bridge now stores the exact seeded `$36` request in `selector_bridge_flags36`. Round-lock cleanup only clears `$39/$90` as bridge-owned sidecar if `$36` still exactly matches that seeded request. If `$36` was consumed (`$80`) or replaced by another selector request, ownership is dropped and `$39/$90` are left to the scheduler/action-set path.

Generated trace: `docs/contact_selector_bridge_release_trace.csv`.

## v56 unconditional selector-bridge release

v55 added `PO_ContactVM_ReleaseSelectorBridgeIfConsumed()`, but `ApplyActionSetSelectIfNeeded()` only called it from the selected/bad-pointer branch. v56 calls it after every `PO_ActionSetVM_TrySelect()` result. This closes the edge where `$36` is already locked, replaced, or cleared before the selector VM gets to consume the opponent hit/whiff bridge request.

The release rule is unchanged: if `$36` still exactly equals the bridge-seeded request and bit 7 is clear, ownership stays live. Otherwise ownership is dropped without clearing `$39/$90`. Generated trace: `docs/contact_selector_bridge_unconditional_release_trace.csv`.


## v57 contact FX latch queue rule

The translated contact path now treats `$60/$61/$70` as one busy one-shot FX latch. Earlier versions wrote `$70` before testing `$60`, so a second FX request could leave `$70` showing the newer code while `$61` still held the event that would actually be consumed. v57 only writes `$70/$61/$60` when `$60` is idle. While busy, the existing latch is preserved unchanged.

This keeps `$70` debug/sidecar state coherent with `$61` and matches the v48 decision that normal FX consumption clears all three bytes together.


## v59 contact FX sidecar-match cleanup

The contact FX consumer now treats `$60/$61/$70` as a validated latch, not just a busy bit plus a consumable code. An armed latch only emits FX when `$61` and `$70` agree. Mismatched pairs such as `$60=$81,$61=$48,$70=$49` are cleared without producing sound or visual effects and report `PO_CONTACT_RESULT_FX_STALE_CLEAR`. Valid `$48/$48` and `$49/$49` pairs still consume normally. Generated trace: `docs/contact_fx_mismatch_latch_trace.csv`.


## v60 `$70` wait-path guard

`$70` is shared by the modeled `$B457` wait path and the current contact-FX sidecar. v60 keeps that sharing safe by refusing to write transient wait/debug `$70` values while `$60` indicates an armed or busy FX latch.

This preserves the v59 `$61 == $70` validation rule for real FX events while still allowing idle wait frames to expose their transient `$70` debug value. Generated trace: `docs/contact_fx_70_wait_guard_trace.csv`.

## v61 `$70` debug preserve

v60 allowed the translated `$B457` wait path to write `$70` only when no FX latch was busy. v61 completes that split by teaching the FX consumer not to erase idle non-FX `$70` wait/debug values. `$70=$3A/$47` can now remain visible after `PO_ContactVM_ConsumeFx()` when `$60/$61` are idle, while orphan FX sidecars `$48/$49` still clear as malformed FX state.

Generated trace: `docs/contact_fx_debug70_preserve_trace.csv`.



## v62 contact FX clear guard

`PO_ContactVM_ClearFx()` now clears any nonzero `$60` or `$61` malformed FX latch state during round-lock cleanup, and clears orphan known `$70` FX sidecars `$48/$49`. It preserves non-FX `$70` wait/debug values such as `$3A/$47` when no `$60/$61` latch is active. This brings the explicit cleanup path in line with the stricter v58-v61 consumer behavior. v62 also marks ignored busy-latch FX requests with `PO_CONTACT_FX_BUSY_DROP` for immediate VM/debug traces without changing the single-latch behavior.

Generated traces: `docs/contact_fx_clear_guard_trace.csv` and `docs/contact_fx_busy_drop_trace.csv`.


## v63 busy FX drop debug latch

The `$B457` completion path and the opponent-hit bridge share the same `$60/$61/$70` one-shot FX latch. If that latch is already busy, v57+ ignores the new request. v63 records that ignored request in `last_fx_drop` independently from `last_fx`, because `last_fx` may be overwritten later in the same frame when the original latch is consumed. This keeps the debug row truthful without changing gameplay behavior.

Generated trace: `docs/contact_fx_busy_drop_latch_trace.csv`.

## v64 contact FX busy-drop kind

v63 made dropped busy-latch FX visible through `last_fx_drop`, but it stored only the generic `PO_CONTACT_FX_BUSY_DROP` marker. That proved a drop happened, but not which effect was lost.

v64 keeps `last_fx=PO_CONTACT_FX_BUSY_DROP` as the immediate queue result and changes `last_fx_drop` / `dbg_contact_fx_drop` to preserve the actual dropped FX kind:

```text
Mac-hit FX drop      -> dbg_contact_fx_drop = 01
opponent-hit FX drop -> dbg_contact_fx_drop = 02
other FX drop        -> dbg_contact_fx_drop = 03
```

The single-latch behavior is unchanged: dropped FX are not queued or replayed. Generated traces: `docs/contact_fx_busy_drop_trace.csv`, `docs/contact_fx_busy_drop_latch_trace.csv`, and `docs/contact_fx_busy_drop_code_trace.csv`.



## v65 contact FX clear-result classification

The contact-FX clear path used during round-lock/count cleanup now reports whether it discarded a valid pending FX latch or cleaned malformed state. Valid `$60/$61/$70` latches report `PO_CONTACT_RESULT_FX_CLEAR`; malformed/orphan/mismatched latch cleanup reports `PO_CONTACT_RESULT_FX_STALE_CLEAR`. This keeps the `$B457` contact bridge debug result from making corrupted latch cleanup look like a normal valid FX discard.

Generated trace: `docs/contact_fx_clear_result_trace.csv`.

## v66 queue-time busy guard

The translated `$B457` bridge now treats the active Mac-hit contact byte as a one-shot pending request until the countdown/gate state has completed. A second `PO_ContactVM_QueueMacHit()` call during that window no longer overwrites `last_contact_byte` and the RAM seed state. Instead it reports `PO_CONTACT_RESULT_B457_BUSY_DROP` and leaves the original request to complete.

The busy guard is intentionally narrower than the round-lock pending cleanup test: it checks `vm->pending`, `$03C3`, and the negative/high-bit gate markers in `$D5/$D7`, but not the long-lived completed-contact residue in `$CF`, `$C1`, or `$03C1`. This keeps normal later hits from being blocked after the previous contact has completed.

Generated trace: `docs/contact_b457_queue_busy_trace.csv`.

## v67 queued payload vs. busy-drop debug

`PO_ContactVM_QueueMacHit()` now stores the in-flight `$B457` payload in dedicated fields:

```text
queued_contact_byte
queued_hit_kind
queued_control_reason
```

`PO_ContactVM_FrameB457()` decodes from `queued_contact_byte` rather than `last_contact_byte`. This keeps a busy-dropped second hit from changing the first pending contact's freeze and flag decode. The public/debug `last_*` fields remain free to report the most recent queue result.

Trace: `docs/contact_b457_queue_payload_trace.csv`.

## v68 busy-drop sidecar

`PO_ContactVM_QueueMacHit()` now keeps refused busy-guard requests out of the normal active contact debug fields. The active/contact-completion fields remain:

```text
last_contact_byte
last_hit_kind
last_control_reason
queued_contact_byte
queued_hit_kind
queued_control_reason
```

Busy-dropped requests use a separate per-frame sidecar:

```text
last_drop_reason
last_drop_contact_byte
last_drop_hit_kind
last_drop_control_reason
```

This keeps the v67 queued payload split readable: `last_contact_byte` describes the active queued/completed payload, while `last_drop_contact_byte` describes the refused second hit. Generated trace: `docs/contact_b457_drop_sidecar_trace.csv`.


## v69 busy-drop sidecar through round-lock cleanup

`last_drop_*` is now preserved by `PO_ContactVM_ClearPending()`. A dropped second Mac-hit request can occur in the same frame that a hit pushes round flow into a count/get-up phase; round-lock cleanup must clear the live `$B457` arm bytes, but should not hide the refused-request diagnostic before the render/debug state sees it. `PO_ContactVM_BeginFrame()` remains the owner that clears the per-frame drop sidecar.

## v70 round-lock cleanup aggregate result

`ClearContactStateIfRoundLocked()` now routes through `PO_ContactVM_ClearRoundLockState()` instead of calling the four cleanup helpers directly from the core. The helper still clears the same contact state:

```text
$B457 pending/armed bytes
$60/$61/$70 contact FX latch
$0322/$0321 hit-stop freeze
pending $36 contact selector request
```

The new part is reporting. v69 could clear several classes in one round-lock frame, but the final debug result only reflected the last cleanup function that changed state. v70 adds `last_round_lock_clear_mask` and exposes it as `dbg_contact_round_lock_clear`, so the frame can show every cleanup class that happened:

```text
bit 0 = pending $B457 state cleared
bit 1 = contact FX state cleared
bit 2 = contact freeze state cleared
bit 3 = contact selector state cleared
```

The VM also keeps a prioritized final result: pending clear wins over FX clear, which wins over freeze clear, which wins over selector clear. Gameplay state changes are unchanged; this is a cleanup/debug ownership pass. Generated trace: `docs/contact_round_lock_cleanup_trace.csv`.

## v71 round-lock residue vs pending clear

The `$B457` cleanup path now distinguishes active pending contact state from completed-contact residue. A true pending clear requires at least one of:

```text
vm->pending
queued contact payload still present
$03C3 countdown/gate state nonzero
high bit set in $D5 or $D7
```

If only completed residue such as `$CF/$C1/$03C1/$03C4/$05D2` remains, cleanup reports `PO_CONTACT_RESULT_B457_RESIDUE_CLEAR` and uses round-lock mask bit `10` instead of the pending bit `01`. The bytes cleared are unchanged; only the VM/debug classification changes. Generated trace: `docs/contact_round_lock_residue_trace.csv`.

## v72 round-lock residue result priority

Completed `$B457` residue cleanup remains tracked as round-lock mask bit `10` and result `PO_CONTACT_RESULT_B457_RESIDUE_CLEAR`, but it no longer overrides active cleanup result reporting when other contact state is cleared in the same round-lock frame.

This matters when completed residue survives beside a valid `$60/$61/$70` FX latch or `$0322` freeze. The mask still shows residue, but the primary `last_result` now reports the active discarded state rather than the harmless residue bucket.

Generated trace: `docs/contact_round_lock_priority_trace.csv`.

## v73 round-lock residue debug preservation

Residue-only `$B457` cleanup no longer erases completed-contact diagnostics. If `$B457` already decoded the contact byte and only residue such as `$CF/$C1/$03C1` remains, `PO_ContactVM_ClearPending()` preserves `last_contact_byte`, `last_hit_kind`, and `last_control_reason` while clearing the RAM residue.

True queued/in-flight cancellation still clears those debug fields, because there was no completed contact to preserve. This keeps same-frame knockdown/count transitions from hiding the contact byte that caused the transition. Generated trace: `docs/contact_round_lock_residue_debug_trace.csv`.


## v74 `$B457` missing payload guard

The `$B457` completion path now treats an armed gate/countdown state with `queued_contact_byte=$00` as malformed translated state. `PO_ContactVM_FrameB457()` clears the `$B457` arm bytes and reports `PO_CONTACT_RESULT_B457_MISSING_PAYLOAD_CLEAR` instead of decoding `$00` into `$0322=01`, `$03C5=00`, `$03CB=00`, `$36=02`, and a Mac-hit FX request.

This keeps missing payload/debug corruption from creating a fake Mac-hit reaction. Valid queued payloads such as `$20/$10/$60/$30` still decode through the same translated `$B4A2-$B4D1` path. Generated trace: `docs/contact_b457_missing_payload_trace.csv`.


## v75 bad payload validation

v74 guarded only `queued_contact_byte == $00`. v75 adds a second completion guard for nonzero unsupported bytes. The current translated bridge recognizes only the provisional Mac-hit payload bytes `$10/$20/$30/$60`; any other queued byte clears the `$B457` arm state and reports `PO_CONTACT_RESULT_B457_BAD_PAYLOAD_CLEAR`.

This prevents malformed state such as `$01` or `$FF` from manufacturing hit-stop, contact flags, `$36=$02`, and Mac-hit FX. Valid translated payloads continue through the same `$B4A2-$B4D1` path. Trace: `docs/contact_b457_bad_payload_trace.csv`.


## v76 `$B457` bad hit-kind queue guard

The public Mac-hit queue entry now rejects unsupported `hit_kind` values before selecting a provisional contact byte. This keeps malformed caller state from becoming a valid body-hit `$20` payload. The guard reports `PO_CONTACT_RESULT_B457_BAD_HIT_KIND_DROP`, does not arm a new queued payload or mutate any already-active queued payload, and records the rejected hit kind in the per-frame drop sidecar. Valid hit kinds `$00-$03` remain unchanged. Trace: `docs/contact_b457_bad_hit_kind_trace.csv`.


## v77 opponent-control queue guard

`PO_ContactVM_QueueOpponentInteraction()` now rejects unsupported opponent control reasons before writing the provisional selector bridge. The valid bridge reasons remain opponent whiff and opponent hit; invalid values report `PO_CONTACT_RESULT_BAD_OPPONENT_CONTROL_DROP`, write no `$36/$39/$90` bridge bytes, and record the rejected byte in `last_drop_control_reason`.

This keeps malformed caller state separate from a normal `PO_CONTACT_RESULT_BLOCKED` gameplay outcome. Trace: `docs/contact_bad_opponent_control_trace.csv`.


## v78 opponent selector-bridge busy guard

`PO_ContactVM_QueueOpponentInteraction()` now refuses a second valid opponent whiff/hit bridge request while the previous contact-owned bridge is still pending in `$36`. The result is `PO_CONTACT_RESULT_OPPONENT_BRIDGE_BUSY_DROP`; `$36/$37/$39/$90` and `selector_bridge_owned/selector_bridge_flags36` remain tied to the active bridge, and the refused request is captured in `last_drop_*` sidecar fields.

When ownership is stale because `$36` was already locked or replaced, the new helper releases only the contact ownership sidecar and permits a fresh valid bridge write. Generated trace: `docs/contact_opponent_bridge_busy_trace.csv`.

## v80 update - opponent bridge respects non-owned selector requests

Opponent whiff/hit bridge queueing now refuses to overwrite any already-pending low-bit `$36` selector request, not only a selector request owned by the opponent bridge sidecar. This protects pending Mac-hit `$B457` completions and other selector producers from being silently replaced by a later opponent interaction in the same frame. Locked/consumed selector state (`$36` bit 7 set) is still allowed because ownership has moved to the action-set VM. Generated trace: `docs/contact_opponent_selector_busy_trace.csv`.


## v81 Mac-hit queue preserves live opponent bridge ownership

`PO_ContactVM_QueueMacHit()` now distinguishes live opponent selector-bridge ownership from stale ownership. Before v81, queuing a Mac-hit `$B457` request always cleared `selector_bridge_owned/selector_bridge_flags36`, even when `$36` still contained the live opponent whiff/hit bridge request. That made the v79 selector-busy hold keep `$B457` from overwriting `$36`, but it also removed the sidecar needed by the normal bridge release/round-lock cleanup path.

v81 keeps live bridge ownership when `SelectorBridgeRequestIsPending()` is true and drops ownership only when `$36` has already been consumed, locked, or replaced. Generated trace: `docs/contact_b457_preserve_bridge_owner_trace.csv`.


## v82 `$B457` stale bridge-owner drop

The final translated `$B457` completion path now releases any remaining opponent selector-bridge ownership sidecar before it writes the Mac-hit selector request `$36=$02`. A live opponent bridge cannot reach this point because the v79 selector-busy hold returns while an unlocked low-bit `$36` request is still pending. Therefore, any ownership left at completion time is stale.

This closes a narrow ownership collision: stale old hit-bridge ownership with `selector_bridge_flags36=$02` could otherwise appear to own the new Mac-hit `$36=$02` request and later release or clean up the wrong selector state. The new guard drops only `selector_bridge_owned/selector_bridge_flags36`; it does not clear `$39/$90`, since those bytes may already be scheduler-owned. Generated trace: `docs/contact_b457_stale_bridge_owner_drop_trace.csv`.


## v83 `$B457` clear-path stale bridge-owner drop

v82 dropped stale opponent selector-bridge ownership at the successful `$B457` completion write. v83 moves that logic behind a shared stale-owner helper and calls it from the malformed-payload/clear path too.

This closes the remaining pre-completion cleanup edge: `PO_ContactVM_ClearPending()` and `ClearB457PayloadAndRam()` can cancel or discard an armed `$B457` request without leaving an obsolete `selector_bridge_owned/selector_bridge_flags36` sidecar attached to later selector state. Live opponent bridges are still preserved by testing the current `$36` value before dropping ownership. The helper never clears `$39/$90`; it only drops the ownership sidecar when it is stale.

Generated trace: `docs/contact_b457_clear_stale_bridge_owner_trace.csv`.


## v84 `$B457` orphan queued-payload guard

`PO_ContactVM_QueueMacHit()` now treats queued `$B457` VM sidecar state as valid only while the translated RAM gate is still armed. If `pending`, `queued_contact_byte`, `queued_hit_kind`, or `queued_control_reason` indicate a queued payload but `$03C3` and the high-bit `$D5/$D7` gates are idle, the state is classified as an orphaned payload instead of being silently overwritten by the new hit.

The new cleanup result is `PO_CONTACT_RESULT_B457_ORPHAN_PAYLOAD_CLEAR` (`$17`). Queue-time orphan cleanup clears the stale `$B457` payload/RAM bytes, records the incoming hit in the `last_drop_*` sidecar, and returns without arming the new request. Explicit `PO_ContactVM_ClearPending()` also sees sidecar-only orphan payloads now, so round-lock cleanup can clear them instead of reporting idle.

Live queued contacts are unchanged: if the `$B457` RAM gate is still active, a second Mac-hit request still reports the existing busy-drop result and preserves the original payload. Generated trace: `docs/contact_b457_orphan_queue_guard_trace.csv`.

## v85 `$B457` queued-payload metadata coherence guard

v84 validated whether `queued_contact_byte` was one of the four provisional translated Mac-hit bytes, but it did not verify that the rest of the VM sidecar still described that same hit. A partially corrupted queue could therefore complete contradictory state such as:

```text
queued_contact_byte=$10, queued_hit_kind=body
queued_contact_byte=$20, queued_control_reason=MAC_HEAD_HIT
pending=0 with an otherwise valid queued tuple
```

Those states previously produced normal `$0322` freeze, `$36=$02`, and Mac-hit FX while exposing mismatched hit/debug metadata. v85 adds `B457QueuedMetadataIsCoherent()` and requires all of the following before final decode:

```text
pending != 0
queued_hit_kind is body/head/counter/star
ContactByteForHitKind(queued_hit_kind) == queued_contact_byte
ControlReasonForHitKind(queued_hit_kind) == queued_control_reason
```

Failure reports `PO_CONTACT_RESULT_B457_BAD_METADATA_CLEAR` (`$18`), copies the malformed tuple to `last_drop_contact_byte`, `last_drop_hit_kind`, and `last_drop_control_reason`, then clears the `$B457` payload/RAM state without writing freeze, selector, or FX output. Valid queued contacts are unchanged.

Generated trace: `docs/contact_b457_payload_metadata_guard_trace.csv`.

## v86 `$B457` missing-entry-gate recovery

The translated `$B457` frame routine previously returned idle immediately whenever `$CF` was zero. That is correct for a truly idle routine, but it also meant a partially lost entry gate could strand otherwise live work forever:

```text
$CF=$00
pending/queued payload present, or $03C3 / $D5 / $D7 still armed
```

`PO_ContactVM_QueueMacHit()` then continued to see the sidecar/RAM gate as busy, while `PO_ContactVM_FrameB457()` could never advance it. v86 classifies that state as `PO_CONTACT_RESULT_B457_MISSING_ENTRY_GATE_CLEAR` (`$19`), copies any queued tuple into `last_drop_*`, and clears the in-flight `$B457` payload/RAM gate.

The guard deliberately uses `B457PendingPayloadIsArmed()` rather than the broader residue test. Completed-contact debug residue such as `$C1/$03C1` with no pending payload/countdown is still preserved for the existing residue and round-lock cleanup path.

Generated trace: `docs/contact_b457_missing_entry_gate_trace.csv`.

## v87 `$B457` missing-countdown recovery

The translated frame path now treats `$CF!=0` plus `$03C3=$00` as idle only when there is no live queued tuple and neither `$D5` nor `$D7` retains its active high bit. If any of those in-flight ownership signals remain, the request cannot advance and would otherwise stay permanently busy.

The VM now preserves the abandoned queued tuple in `last_drop_*`, clears the common `$B457` arm state, and reports `PO_CONTACT_RESULT_B457_MISSING_COUNTDOWN_CLEAR` (`$1A`). Completed-contact `$CF/$C1/$03C1` residue is not considered in-flight and remains untouched. Generated trace: `docs/contact_b457_missing_countdown_trace.csv`.

## v88 `$B457` missing active-side gate recovery

The remaining provisional `$B4FB` side branch could still strand a VM-owned Mac-hit queue when `$CF` and a nonzero `$03C3` survived but both active-side high bits in `$D5/$D7` were lost. For a queued sidecar produced by `ArmB457Inputs()`, that state has no completion route: the side branch can wait or increase `$03C3` toward five, but it cannot restore an active side or reach the final contact-byte decode. A pending low-bit `$36` request could also hide the malformed state behind the selector-busy hold.

v88 detects that combination before the selector hold, preserves the abandoned queued tuple in `last_drop_*`, clears the common `$B457` arm state, and reports `PO_CONTACT_RESULT_B457_MISSING_ACTIVE_GATE_CLEAR` (`$1B`). It emits no freeze, selector, or FX output and does not clear an unrelated existing `$36` request.

The guard requires a dirty VM queued sidecar. RAM-only `$B4FB` state with no queued Mac-hit payload remains unchanged so a later exact upstream ROM translation can continue to model that branch. Normal `$D5`- or `$D7`-active contacts and the high-bit `$03C3` sound-only path are unchanged.

Generated trace: `docs/contact_b457_missing_active_gate_trace.csv`.

## v89 ROM-style deferred `$B457` FX retry

The Rev-A ROM does not discard the contact animation/sound request when `$60` is already busy. The confirmed fixed-bank path is:

```asm
B4E4: A5 60       LDA $60
B4E6: D0 3E       BNE $B526
...
B526: AD C3 03    LDA $03C3
B529: 09 80       ORA #$80
B52B: 8D C3 03    STA $03C3

B457: A5 CF       LDA $CF
...
B45B: AD C3 03    LDA $03C3
B45E: 30 F1       BMI $B451
B451: 4C F4 B4    JMP $B4F4
B4F4: 29 7F       AND #$7F
B4F6: 8D C3 03    STA $03C3
B4F9: 10 E9       BPL $B4E4
```

v88 kept the older `$60/$61/$70` event coherent, but `QueueFxRequest()` classified the new `$48` Mac-hit effect as a permanent busy drop. v89 preserves the old event and records the new code in `deferred_fx_code`, while `$03C3` bit 7 mirrors the ROM retry gate.

`PO_ContactVM_ServiceDeferredFx()` now has two outcomes:

- `PO_CONTACT_RESULT_B457_FX_DEFER_WAIT` (`$1C`) while `$60` remains busy; bit 7 stays armed.
- `PO_CONTACT_RESULT_B457_FX_DEFER_EMIT` (`$1D`) after the old event is consumed; the VM clears bit 7 and writes the saved code into a fresh `$60/$61/$70` latch.

The core services this output-only retry even while `$0322` contact freeze skips normal fight logic. This prevents the effect from being delayed until hit-stop ends. A new Mac-hit request remains busy-blocked until the deferred event has been emitted. Round-lock pending cleanup cancels the deferred sidecar and clears the `$03C3` retry gate.

This uses one additional byte in `PO_ContactVM`; it does not add another FX queue or overwrite the existing one-shot latch.

Generated trace: `docs/contact_b457_deferred_fx_retry_trace.csv`.



## v90 exact `$B4FB-$B524` staged contact-FX side path

The RAM-only side branch previously used a provisional countdown that incremented `$03C3` but did not reproduce the original output requests or terminal gates. v90 translates the confirmed Rev-A bytes:

```asm
B4FB: AD C3 03    LDA $03C3
B4FE: C9 05       CMP #$05
B500: 90 14       BCC $B516
B502: A5 D4       LDA $D4
B504: D0 ED       BNE $B4F3
B506: A5 D6       LDA $D6
B508: D0 E9       BNE $B4F3
B50A: A5 70       LDA $70
B50C: C9 3A       CMP #$3A
B50E: D0 E3       BNE $B4F3
B510: A9 43       LDA #$43
B512: 85 70       STA $70
B514: D0 CE       BNE $B4E4
B516: CE C4 03    DEC $03C4
B519: D0 D8       BNE $B4F3
B51B: AD D2 05    LDA $05D2
B51E: 8D C4 03    STA $03C4
B521: EE C3 03    INC $03C3
B524: D0 B6       BNE $B4DC
```

`PO_ContactVM_FrameB4FB()` now models the direct `$B454 -> $B4FB` entry, including the first `$47` request when `$03C3` advances from zero. The normal `$B457` path calls the same helper when neither `$D5` nor `$D7` has an active high bit.

The translation now:

- decrements `$03C4` with real 8-bit wrap (`$00 -> $FF`) before deciding whether to reload it from `$05D2`;
- increments `$03C3` only when the timer reaches zero;
- emits `$48-$03C3`, producing staged request codes `$47,$46,$45,$44,$43`;
- at stage five, waits for `$D4=$00`, `$D6=$00`, and `$70=$3A` before emitting the final `$43`;
- uses the v89 one-byte deferred sidecar if `$60` already owns an older coherent FX event, rather than corrupting that latch.

Codes `$43-$47` retain the broad `PO_CONTACT_FX_OTHER` category, but v91 now preserves each exact request byte through consumption and forwards it to the core sound bridge. Their final Uzebox waveform/instrument mapping still depends on translating the downstream bank-11 audio data.

Generated trace: `docs/contact_b4fb_side_fx_trace.csv`.


## v91 exact `$43-$49` FX request-code preservation

The ROM path after `$B4E4` calls `$AA96`, which selects PRG bank `$0B` and dispatches `$8009 -> $8280`. The bank-11 request table at `$8800` contains valid pointer entries for every contact code `$43-$49`. v90 generated those bytes correctly, but the port retained only a broad FX category after consuming the `$60/$61/$70` latch.

v91 adds `last_fx_code` to retain the exact consumed request. The core now copies a consumed code directly to `sound_id`; `$48/$49` keep their existing flash/shake classifications, while `$43-$47` remain distinct for later audio-driver translation. The known-code cleanup range also expands to `$43-$49`, preventing an orphaned staged value in `$70` from surviving merely because it is not `$48` or `$49`.

Generated trace: `docs/contact_exact_fx_code_bridge_trace.csv`.
