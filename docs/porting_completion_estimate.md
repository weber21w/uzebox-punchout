# Porting completion estimate after v102

This is a working estimate for the current logic-first PunchOutUze tree. It is not a claim of frame-perfect parity.

## Summary

| Area | Estimate | Notes |
|---|---:|---|
| Overall fight-logic porting | 65-70% | Major VM structure is in place; many contact/reward/window values remain provisional. |
| Full playable Uzebox port | 40-45% | Fight logic exists, but final graphics/audio/menu/cutscene/polish work is still large. |
| ROM-derived opponent scheduler and streams | 75-80% | Banks 0-5 have scheduler/stream/frame-command structures. Exact behavior still needs trace validation. |
| Contact/window/damage parity | 50-60% | Ownership is clean, but upstream hitbox/contact-byte selectors and exact reward tables remain incomplete. |
| Round flow/referee/getup/decision | 45-55% | Isolated VM exists; exact NES routines are still provisional. |
| Mac control/input/action logic | 65-75% | Punch/dodge/block action layer is isolated and deterministic, but not proven frame-perfect. |
| Rendering/audio integration | 20-30% | Current renderer is a debug stub; sound IDs are placeholders/bridges, not final audio. |
| Whole-game shell/menu/cutscenes/passwords | 25-35% | Match-select RAM shape exists; full game presentation flow is not done. |

## Practical answer

If the goal is a logic scaffold that can be incrementally compared against the NES, the port is past the halfway point and structurally solid. If the goal is something that feels like a complete Uzebox game, it is not close yet because most visible/audio presentation and exact fight polishing remain.

Current best single-number estimates:

```text
fight logic: 65-70%
full game:   40-45%
```

## v102 dynamic-bank note

The broad estimate is unchanged. v102 closes the live opponent selector's
MMC2 low-pattern FE bank-state gap: all 556 valid selectors now have a proven
negative-`$A0` set/keep action, positive nonzero `$A0` is modeled as a keep,
and 939 ordered calls validate 435 sets plus 504 keeps. This supplies exact
bank-selection state but not converted tiles, scene placement, complete NMI
OAM composition, or the real Uzebox renderer.

## v100 complete-selector note

The broad estimate is unchanged. v100 replaces the 68 selectors inferred from
first-dispatch rows with all 556 renderer-valid selectors found in 563 table
slots across 11 shared graphics maps. This closes the live `$A1` resolution gap
for the discovered Rev-A fight profiles, including family-1 and later family-2
records. Complete persistent-OAM composition, dynamic CHR-bank tracing, asset
conversion, and the real Uzebox renderer remain the dominant graphics work.

## v101 ordered-OAM note

The broad estimate is unchanged. v101 converts all 167 proven frame-command
bindings into ordered baseline traces: 1,412 `$C550` dispatches, 940 `$C890`
calls, and 488 unique post-render OAM states. It closes the missing persistent
ordering evidence for 164 reset/profile command cycles and marks three
state-dependent `$8DAE` exits explicitly. Full NMI composition, live-state
branch traces, dynamic CHR banks, asset conversion, and the real Uzebox
renderer remain the dominant graphics work.

## v99 live-selector note

The broad estimate is unchanged. v99 makes the v98 graphics bridge persistent
through later graphics-writing commands in an active `$C550` stream. The 90
known writes provide 68 conflict-free profile-local `$A1` selectors, and an
unresolved later selector now preserves the last proven pose instead of
inventing a mapping. Complete persistent-OAM composition, dynamic CHR-bank
tracing, asset conversion, and the real Uzebox renderer remain the dominant
graphics work.

## v98 graphics runtime-bridge note

The broad estimate is unchanged. v98 removes one integration gap by publishing
the exact v97 first-dispatch graphics state to the C runtime for all 167 proven
bindings. Ninety graphics-writing rows now select a persistent `$C890` family,
pose pointer, and `$A0/$A1/$B0/$B1` state; 77 proven no-write rows correctly
retain the previous pose. The large remaining rendering work is still complete
persistent-OAM composition, dynamic CHR-bank tracing, asset conversion, and the
real Uzebox renderer.

## Biggest remaining blockers

1. Replace the provisional upstream Mac/opponent contact-byte selector with ROM-derived logic.
2. Replace the provisional bank-specific damage, avoid, counter, score, and star reward tables.
3. Validate at least Glass Joe frame-by-frame against emulator traces before broad opponent tuning.
4. Translate referee count/getup/decision routines instead of using the current isolated approximations.
5. Replace the debug renderer and placeholder sound IDs with the final Uzebox presentation layer.
6. Measure real AVR flash/RAM/cycle cost after installing `avr-gcc`; the current sandbox can only host-compile.

## v43 effect on estimate

v43 closes a timing bug in the current structural path: `$0322` contact freeze now holds both normal fight logic and the round clock. That is a small percentage increase, but it removes a real parity seam in frame ordering.


## v44 note

The completion estimate is unchanged. v44 improves ownership/parity structure by moving hit flash and shake timers onto the contact FX bridge, but it does not materially reduce the remaining ROM-exact frame-parity, rendering, audio, menu, or AVR validation work.


## v45 note

The completion estimate is unchanged. v45 fixes a real frame-ordering issue in the contact visual-FX path: newly queued flash/shake timers now render at their full requested length instead of being decremented before the first render-state capture. This improves local polish/parity but does not reduce the remaining ROM-exact contact, reward, rendering, audio, menu, or AVR-validation work.


## v46 note

The completion estimate is unchanged. v46 fixes a fight-state carryover bug: contact freeze from `$0322` is cleared when a hit transitions into a round-locked/non-fight phase such as a referee count, so stale hit-stop cannot fire after get-up. This is a correctness/ordering fix inside the current scaffold, not a major increase in ROM-exact coverage.

## v47 note

The completion estimate is unchanged. v47 fixes another contact-state carryover bug: pending `$60/$61/$70` contact FX is cleared when round flow is locked outside the active fight phase, so stale hit sound/visual requests cannot fire after get-up. This improves correctness in the current scaffold but does not materially reduce the remaining ROM-exact contact, reward, rendering, audio, menu, or AVR-validation work.

## v48 note

The completion estimate is unchanged. v48 fixes a buildability regression in `PunchOutCore.c` and tightens contact-FX state ownership by clearing `$70` during normal `$60/$61` FX consumption. That prevents stale contact effect state in active fight frames, but it does not materially reduce the remaining ROM-exact contact, reward, rendering, audio, menu, or AVR-validation work.


## v49 note

The completion estimate is unchanged. v49 fixes another contact-state carryover bug by clearing pending low-bit `$36` contact selector requests during round-lock/count phases. This prevents stale hit-reaction action-set selection after get-up, but it does not materially reduce the remaining ROM-exact contact, reward, rendering, audio, menu, or AVR-validation work.


## v50 note

The completion estimate is unchanged. v50 fixes a narrower contact-state carryover bug by clearing the internal/pending `$B457` arm state during round-lock/count phases. This prevents queued contact input state from surviving into post-get-up fight logic, but it does not materially reduce the remaining ROM-exact contact, reward, rendering, audio, menu, or AVR-validation work.


## v51 note

The completion estimate is unchanged. v51 fixes an active-fight contact-state bug by refreshing `$03CB` from every completed contact byte instead of letting the counter flag stick after a `$60` hit. This improves correctness inside the current `$B457` contact bridge, but it does not materially reduce the remaining ROM-exact contact selector, reward, rendering, audio, menu, or AVR-validation work.

## v52 note

The completion estimate is unchanged. v52 fixes reward-chain ownership by making `ApplyMacPunchHit()` initialize the no-override damage/score sentinels before bank-specific Mac-hit hooks run. That makes the current provisional reward pipeline safer to replace with ROM-derived logic, but it does not materially reduce the remaining contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.



## v53 note

The completion estimate is unchanged. v53 completes the reward-sentinel ownership cleanup by removing the remaining Bank 1 no-override reset, so `ApplyMacPunchHit()` is the only owner of the default damage/score sentinels. This improves hook-chain correctness and replacement safety, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.


## v54 note

The completion estimate is unchanged. v54 fixes another contact-state carryover edge: pending opponent whiff/hit selector-bridge sidecar bytes `$37/$39/$90` are cleaned during round-lock/count phases when they still match the bridge seed values. This improves state hygiene in the current contact VM bridge, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.


## v55 note

The completion estimate is unchanged. v55 tightens opponent hit/whiff selector-bridge ownership by releasing contact ownership when the action-set VM consumes or replaces the bridge request during active fight logic. This prevents later round-lock cleanup from treating unrelated `$39/$90` scheduler state as bridge-owned sidecar, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.

## v56 note

The completion estimate is unchanged. v56 tightens selector-bridge ownership release by running the release check after every action-set VM attempt, not only after successful selection. This closes another state-hygiene edge around `$36`, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.



## v57 note

The completion estimate is unchanged. v57 fixes contact-FX latch coherence by preventing a new FX request from overwriting `$70` while `$60/$61` already hold an unconsumed event. This is another state-hygiene/parity fix inside the current contact bridge; it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.

## v58 note

The completion estimate is unchanged. v58 fixes another contact-FX state-hygiene edge by clearing malformed/orphan `$60/$61/$70` latch states during normal active-fight FX consumption. This prevents stale contact-FX sidecar bytes from surviving indefinitely, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.


## v59 note

The completion estimate is unchanged. v59 tightens contact-FX latch validation by requiring `$61` and `$70` to match before an armed `$60` latch can emit sound/visual FX. Mismatched latches are cleared as stale state. This improves contact-state hygiene and debug truthfulness, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.


## v60 note

The completion estimate is unchanged. v60 fixes a contact-FX sidecar corruption edge: transient `$B457` wait-path writes to `$70` no longer overwrite `$70` while `$60/$61/$70` hold a pending FX event. This keeps v59's strict `$61 == $70` validation from discarding valid FX due to unrelated wait-frame debug writes, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.

## v61 note

The completion estimate is unchanged. v61 preserves non-FX `$70` contact wait/debug bytes through the contact-FX consumer while still clearing orphan FX sidecars. This improves debug truthfulness and state hygiene inside the current `$B457` bridge, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.



## v62 contact FX clear guard

`PO_ContactVM_ClearFx()` now clears any nonzero `$60` or `$61` malformed FX latch state during round-lock cleanup, and clears orphan known `$70` FX sidecars `$48/$49`. It preserves non-FX `$70` wait/debug values such as `$3A/$47` when no `$60/$61` latch is active. This brings the explicit cleanup path in line with the stricter v58-v61 consumer behavior. v62 also marks ignored busy-latch FX requests with `PO_CONTACT_FX_BUSY_DROP` for immediate VM/debug traces without changing the single-latch behavior.

Generated traces: `docs/contact_fx_clear_guard_trace.csv` and `docs/contact_fx_busy_drop_trace.csv`.


## v63 note

The completion estimate is unchanged. v63 fixes a contact-FX debug/reporting edge: busy-dropped FX requests now have a separate per-frame drop latch, so a same-frame consume of the already-queued FX no longer hides the fact that another request was ignored. This improves trace/debug truthfulness around the current one-shot `$60/$61/$70` latch, but it does not materially reduce the remaining ROM-exact contact selector, exact reward table, rendering, audio, menu, or AVR-validation work.

## v64 note

The completion estimate is unchanged. v64 improves contact-FX debug truthfulness by making the busy-drop latch report the actual dropped effect kind instead of only the generic busy-drop marker. This does not change gameplay or queue/replay behavior; it only makes traces and the debug row more useful while the remaining ROM-exact contact selector, reward table, rendering, audio, menu, and AVR-validation work remains.



## v65 note

The completion estimate is unchanged. v65 improves contact-FX cleanup diagnostics by distinguishing valid pending FX clears from malformed/stale latch clears during round-lock cleanup. It does not change gameplay behavior or reduce the remaining ROM-exact contact selector, reward table, rendering, audio, menu, and AVR-validation work.

## v66 note

The completion estimate is unchanged. v66 fixes a narrow contact queue/state-hygiene edge by preventing a new Mac-hit `$B457` request from replacing another Mac-hit contact byte before the translated contact path completes. This improves active-fight contact determinism, but it does not materially reduce the remaining ROM-exact contact selector, reward table, rendering, audio, menu, and AVR-validation work.

## v67 estimate note

v67 fixes an important correctness hole in the v66 `$B457` queue-busy guard. This improves contact VM reliability but does not move the broad completion estimate: fight-logic porting is still roughly 65-70%, and the full playable Uzebox port is still roughly 40-45% because rendering, audio, menus/cutscenes, exact opponent parity, and real AVR validation remain large outstanding areas.

## v68 estimate note

The completion estimate is unchanged. v68 improves `$B457` contact-debug truthfulness by splitting refused busy-drop requests into separate `last_drop_*` fields, but it does not replace any remaining provisional contact-byte, reward, rendering, audio, menu, or AVR-validation work. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.


## v69 estimate note

The completion estimate is unchanged. v69 is a contact-debug ownership cleanup: it preserves `$B457` busy-drop sidecar fields through same-frame round-lock pending cleanup, but it does not replace any remaining provisional contact-byte tables, reward tables, rendering, audio, menu, or AVR validation work. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.

## v70 estimate note

The completion estimate is unchanged. v70 is a contact-debug and cleanup-ownership pass: round-lock cleanup now reports all contact state classes cleared in the frame instead of only the final cleanup helper result. This improves trace truthfulness, but it does not replace remaining ROM-exact contact-byte tables, reward tables, rendering, audio, menu, or AVR-validation work. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.

## v71 estimate note

The completion estimate is unchanged. v71 improves contact cleanup diagnostics by distinguishing true `$B457` queued/in-flight cancellation from completed-contact residue cleanup during round-lock/count phases. It does not replace the remaining provisional contact-byte tables, reward tables, rendering, audio, menu/cutscene work, or AVR validation. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.

## v72 estimate note

The completion estimate is unchanged. v72 improves round-lock cleanup diagnostics by making completed `$B457` residue the lowest-priority aggregate result when residue is cleared alongside active FX, freeze, or selector state. It does not replace the remaining provisional contact-byte tables, reward tables, rendering, audio, menu/cutscene work, or AVR validation. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.

## v73 estimate note

The completion estimate is unchanged. v73 improves `$B457` contact debug ownership by preserving completed-contact diagnostics when round-lock cleanup clears only residue. It does not replace remaining provisional contact-byte tables, reward values, rendering, audio, menu/cutscene work, or AVR validation. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.


## v74 estimate note

The completion estimate is unchanged. v74 fixes malformed `$B457` state handling by rejecting missing queued contact payloads before they can create fake hit-stop/selector/FX output. It does not replace the remaining provisional contact-byte tables, exact damage/score values, rendering, audio, menu/cutscene work, or AVR validation. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.


## v75 estimate note

The completion estimate is unchanged. v75 fixes malformed `$B457` queued payload handling by rejecting unsupported nonzero contact bytes before they can create fake hit-stop/selector/FX output. It does not replace the remaining provisional contact-byte tables, exact reward values, rendering, audio, menu/cutscene work, or AVR validation. Fight-logic porting remains roughly 65-70%, and the full playable Uzebox port remains roughly 40-45%.


## v76 bad hit-kind queue guard

No percentage change. This is a correctness/hygiene pass at the contact VM API boundary: invalid Mac-hit kind values no longer become body-hit contact payloads. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.


## v77 opponent-control queue guard

No percentage change. This is another contact VM boundary-hygiene pass: invalid opponent bridge control reasons now get a dedicated drop result and sidecar record instead of being hidden behind the generic blocked result. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.


## v78 opponent selector-bridge busy guard

No percentage change. v78 closes another contact VM boundary/ownership edge by preventing a valid opponent whiff/hit bridge request from overwriting another still-pending contact-owned opponent bridge. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.

## v80 update - opponent bridge respects non-owned selector requests

Opponent whiff/hit bridge queueing now refuses to overwrite any already-pending low-bit `$36` selector request, not only a selector request owned by the opponent bridge sidecar. This protects pending Mac-hit `$B457` completions and other selector producers from being silently replaced by a later opponent interaction in the same frame. Locked/consumed selector state (`$36` bit 7 set) is still allowed because ownership has moved to the action-set VM. Generated trace: `docs/contact_opponent_selector_busy_trace.csv`.

## v82 estimate note

No percentage change. v82 is another contact VM ownership-safety pass: it prevents stale opponent selector-bridge sidecar state from being associated with the new `$B457` Mac-hit `$36=$02` completion write. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.


## v83 estimate note

No percentage change. v83 is another contact VM ownership-safety pass: stale opponent selector-bridge sidecar state is now dropped from `$B457` clear/cancel paths as well as successful completion, while live bridges remain preserved. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.


## v84 estimate note

No percentage change. v84 is another contact VM state-hygiene pass: orphaned `$B457` queued-payload sidecar state is now cleared explicitly instead of being silently overwritten or left stuck behind a busy result. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.

## v85 estimate note

No percentage change. v85 is another contact VM integrity pass: queued `$B457` ownership and metadata must remain coherent through completion, preventing corrupted sidecars from producing valid-looking contact output. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.

## v86 estimate note

No percentage change. v86 closes an active-fight contact deadlock where queued/countdown `$B457` state could remain permanently busy after losing the `$CF` entry gate. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.

## v87 estimate note

No percentage change. v87 closes the companion active-fight deadlock to v86: live queued/high-bit-gated `$B457` work can no longer remain permanently busy after losing the `$03C3` countdown while `$CF` remains set. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.

## v88 estimate note

No percentage change. v88 closes the third translated `$B457` active-fight deadlock class: a VM-owned queued hit can no longer remain permanently busy after both `$D5/$D7` active-side high bits are lost while `$CF` and a nonzero `$03C3` remain. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.

## v89 estimate note

No percentage change. v89 replaces a known divergence in the translated `$B457` output path: a Mac-hit effect blocked by a busy `$60` latch is now deferred and retried through the ROM-derived `$03C3` bit-7 path instead of being permanently dropped. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.


## v90 estimate note

No percentage change. v90 replaces the provisional `$B4FB-$B524` RAM-only countdown with the confirmed Rev-A gate/timer/output sequence and exposes the direct `$B454` side entry for future callers. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.


## v91 estimate note

No percentage change. v91 carries the confirmed `$43-$49` ROM contact request byte through latch consumption and into the core sound bridge, making the v90 staged side-path output usable by later audio work. It does not yet translate the bank-11 sound sequences into Uzebox patches or replace the provisional upstream contact-byte selector. Fight-logic porting remains roughly 65-70%; full playable Uzebox completion remains roughly 40-45%.


## v93 estimate note

Graphics extraction/reconstruction advances from roughly 10-15% to roughly 20%. The complete raw CHR inventory now has a confirmed active-fight base quartet, a validated fixed-setup catalog, and a structured 16-entry opponent-presentation table. Palette extraction, metasprite/OAM reconstruction, background assembly, per-animation dynamic-bank tracing, and the actual Uzebox renderer remain unimplemented, so the full playable-port estimate remains roughly 40-45%. Fight-logic porting remains roughly 65-70%.

## v94 estimate note

Graphics extraction/reconstruction advances from roughly 20% to roughly 30%. Exact 32-byte palettes are now available for every confirmed fight profile, both 11-byte opponent-presentation patch variants are extracted, and the fight palette is proven to require at most 12 distinct colors. The remaining graphics work is still substantial: OAM/metasprite pose reconstruction, dynamic per-animation MMC2 bank tracing, ring/HUD/background assembly, asset conversion, and the runtime renderer. Fight-logic porting remains roughly 65-70%, and the full playable-port estimate remains roughly 40-45%.

## v95 estimate note

Graphics extraction/reconstruction advances from roughly 30% to roughly 35%.
The presentation pose pointer tables, OAM patch lists, and original position,
attribute, and tile command interpreters are now executable offline, producing
exact OAM manifests for all 16 profiles. The extracted records are sparse moving
overlays rather than complete portraits, so profile background/PPU command
reconstruction, live-fight metasprites, dynamic MMC2 tracing, asset conversion,
and the runtime renderer remain substantial work. Fight-logic porting remains
roughly 65-70%, and the full playable-port estimate remains roughly 40-45%.

## v96 estimate note

Graphics extraction/reconstruction advances from roughly 35% to roughly 45%.
The profile-specific presentation portrait layer is now structurally complete:
all `+$00` PPU command lists execute through the original interpreter and combine
with the exact v95 OAM overlays and v94 palette patches. The common full-screen
presentation frame, live-fight metasprites, dynamic MMC2 animation-bank tracing,
ring/HUD reconstruction, asset conversion, and runtime renderer remain open.
Fight-logic porting remains roughly 65-70%; the full playable Uzebox estimate is
now roughly 45%.

## v97 estimate note

Graphics extraction/reconstruction advances from roughly 45% to roughly 50%.
The current 167 proven opponent frame bindings now pass through the original
`$C550 -> $C890` renderer chain, resolving 90 graphics-writing states and 44
unique bank-local pose records across all 15 fight profiles with zero emulation
errors. Complete live-fight poses still require persistent OAM layer composition,
dynamic MMC2 animation-bank tracing, ring/HUD reconstruction, asset conversion,
and the runtime renderer. Fight-logic porting remains roughly 65-70%; the full
playable Uzebox estimate remains roughly 45%.
