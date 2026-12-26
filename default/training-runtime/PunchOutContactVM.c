#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutContactVM.h"
#include "PunchOutControlVM.h"

static u8 ReadRam(u8 *ram, u16 ram_size, u16 addr)
{
	if(addr >= ram_size)
	{
		return 0;
	}
	return PO_PackedRead(ram, addr);
}

static void WriteRam(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}
	PO_PackedWrite(ram, addr, value);
}

static u8 SelectorBridgeRequestIsPending(PO_ContactVM *vm, u8 *ram, u16 ram_size);
static void DropSelectorBridgeOwnership(PO_ContactVM *vm);
static u8 DropStaleSelectorBridgeOwnership(PO_ContactVM *vm, u8 *ram, u16 ram_size);
static u8 B457QueuedSidecarIsDirty(PO_ContactVM *vm);
static u8 B457ActiveSideGateIsPresent(u8 *ram, u16 ram_size);
static u8 B457RamGateIsBusy(u8 *ram, u16 ram_size);
static u8 B457QueuedPayloadIsOrphaned(PO_ContactVM *vm, u8 *ram, u16 ram_size);


static u8 B457StateIsArmed(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	if(B457QueuedSidecarIsDirty(vm) != 0)
	{
		return 1;
	}
	if(vm->deferred_fx_code != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_CF) != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_D5) != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_D7) != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_C1) != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_03C1) != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3) != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_03C4) != 0)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_05D2) != 0)
	{
		return 1;
	}
	return 0;
}


static u8 B457QueuedSidecarIsDirty(PO_ContactVM *vm)
{
	if(vm->pending != 0)
	{
		return 1;
	}
	if(vm->queued_contact_byte != 0 || vm->queued_hit_kind != 0xFF ||
		vm->queued_control_reason != PO_CONTROL_REASON_NONE)
	{
		return 1;
	}
	return 0;
}

static u8 B457ActiveSideGateIsPresent(u8 *ram, u16 ram_size)
{
	if((ReadRam(ram, ram_size, PO_CONTACT_RAM_D5) & 0x80) != 0)
	{
		return 1;
	}
	if((ReadRam(ram, ram_size, PO_CONTACT_RAM_D7) & 0x80) != 0)
	{
		return 1;
	}
	return 0;
}

static u8 B457RamGateIsBusy(u8 *ram, u16 ram_size)
{
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3) != 0)
	{
		return 1;
	}
	return B457ActiveSideGateIsPresent(ram, ram_size);
}

static u8 B457QueuedPayloadIsOrphaned(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	/*
	 * Queued payload ownership is only valid while the translated $B457 RAM gate
	 * is still armed.  If the VM sidecar says a payload exists but $03C3 and
	 * the $D5/$D7 high-bit gates are already idle, treat the sidecar as stale
	 * instead of letting the next queue call silently overwrite it.
	 */
	if(B457QueuedSidecarIsDirty(vm) == 0)
	{
		return 0;
	}
	return B457RamGateIsBusy(ram, ram_size) == 0 ? 1 : 0;
}

static u8 B457PendingPayloadIsArmed(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	/*
	 * True queued/in-flight contact work. This excludes completed-contact
	 * residue such as $CF/$C1/$03C1 that can remain after $B457 has already
	 * decoded the contact byte and written the selector/freeze/FX state.
	 */
	if(vm->pending != 0)
	{
		return 1;
	}
	if(vm->deferred_fx_code != 0)
	{
		return 1;
	}
	if(vm->queued_contact_byte != 0 || vm->queued_hit_kind != 0xFF ||
		vm->queued_control_reason != PO_CONTROL_REASON_NONE)
	{
		return 1;
	}
	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3) != 0)
	{
		return 1;
	}
	if((ReadRam(ram, ram_size, PO_CONTACT_RAM_D5) & 0x80) != 0)
	{
		return 1;
	}
	if((ReadRam(ram, ram_size, PO_CONTACT_RAM_D7) & 0x80) != 0)
	{
		return 1;
	}
	return 0;
}

static u8 B457RequestIsBusy(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	/*
	 * Queue-time busy check for an in-flight Mac-hit contact request.
	 * Do not treat the long-lived $CF/$C1/$03C1 residue from a completed
	 * contact as busy; only a live VM sidecar or still-pending countdown/gate
	 * state should block a new request.
	 */
	if(B457QueuedSidecarIsDirty(vm) != 0 || vm->deferred_fx_code != 0)
	{
		return 1;
	}
	return B457RamGateIsBusy(ram, ram_size);
}


static void ClearB457PayloadAndRam(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	vm->pending = 0;
	vm->queued_contact_byte = 0x00;
	vm->queued_hit_kind = 0xFF;
	vm->queued_control_reason = PO_CONTROL_REASON_NONE;
	vm->deferred_fx_code = 0x00;
	WriteRam(ram, ram_size, PO_CONTACT_RAM_CF, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_D5, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_D7, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_C1, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C1, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C4, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_05D2, 0x00);
	DropStaleSelectorBridgeOwnership(vm, ram, ram_size);
}

static u8 B457QueuedPayloadIsMissing(PO_ContactVM *vm)
{
	return vm->queued_contact_byte == 0 ? 1 : 0;
}

static u8 B457QueuedPayloadIsKnown(PO_ContactVM *vm)
{
	switch(vm->queued_contact_byte)
	{
	case 0x10:
	case 0x20:
	case 0x30:
	case 0x60:
		return 1;
	default:
		return 0;
	}
}

static u8 ContactFreezeFromByte(u8 value)
{
	u8 e0;
	u8 out;

	/*
	 * Mirrors the $B4A2-$B4B2 timing decode:
	 *   A = (contact_byte & $30) >> 3;
	 *   out = A + (A >> 1);
	 *   if out == 0, out = 1.
	 * Valid outputs are 1, 3, 6, 9 frames.
	 */
	e0 = (u8)((value & 0x30) >> 3);
	out = (u8)(e0 + (e0 >> 1));
	return out == 0 ? 1 : out;
}

static void Capture(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS

	vm->last_write36 = ReadRam(ram, ram_size, PO_CONTACT_RAM_36);
	vm->last_0322 = ReadRam(ram, ram_size, PO_CONTACT_RAM_0322);
	vm->last_03c3 = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3);
	vm->last_03c4 = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C4);
	vm->last_70 = ReadRam(ram, ram_size, PO_CONTACT_RAM_70);
	vm->last_60 = ReadRam(ram, ram_size, PO_CONTACT_RAM_60);
	vm->last_61 = ReadRam(ram, ram_size, PO_CONTACT_RAM_61);
	vm->last_03c5 = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C5);
	vm->last_03cb = ReadRam(ram, ram_size, PO_CONTACT_RAM_03CB);
#endif
}

static void ArmB457Inputs(u8 *ram, u16 ram_size, u8 contact_byte)
{
	/*
	 * The exact upstream routine that sets $CF/$D5/$D7 is not translated yet.
	 * These values route the translated $B457 path through $B473 and then into
	 * the confirmed $B4CF/$B4D1 write on the next late-frame contact pass.
	 */
	WriteRam(ram, ram_size, PO_CONTACT_RAM_CF, 0x01);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_D5, 0x80);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_D7, 0x80);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_C1, 0x99);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C1, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, 0x01);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C4, 0x01);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_05D2, 0x01);
	(void)contact_byte;
}

void PO_ContactVM_Clear(PO_ContactVM *vm)
{
	memset(vm, 0, sizeof(PO_ContactVM));
}

void PO_ContactVM_Reset(PO_ContactVM *vm)
{
	PO_ContactVM_Clear(vm);
	vm->enabled = 1;
	vm->queued_hit_kind = 0xFF;
	vm->last_hit_kind = 0xFF;
	vm->last_drop_hit_kind = 0xFF;
	vm->last_drop_control_reason = PO_CONTROL_REASON_NONE;
}

void PO_ContactVM_BeginFrame(PO_ContactVM *vm)
{
	vm->last_round_lock_clear_mask = 0x00;
	vm->last_fx_code = 0x00;
	vm->last_fx_drop = PO_CONTACT_FX_NONE;
	vm->last_drop_reason = PO_CONTACT_REASON_NONE;
	vm->last_drop_contact_byte = 0x00;
	vm->last_drop_hit_kind = 0xFF;
	vm->last_drop_control_reason = PO_CONTROL_REASON_NONE;
}

static u8 HitKindIsKnown(u8 hit_kind)
{
	switch(hit_kind)
	{
	case PO_CONTACT_HIT_KIND_BODY:
	case PO_CONTACT_HIT_KIND_HEAD:
	case PO_CONTACT_HIT_KIND_COUNTER:
	case PO_CONTACT_HIT_KIND_STAR:
		return 1;
	default:
		return 0;
	}
}

static u8 ContactByteForHitKind(u8 hit_kind)
{
	/*
	 * Provisional upstream contact-byte selector. The downstream decode is the
	 * translated $B4A2-$B4D1 path; these byte choices keep all Mac hit types on
	 * that path until the real ROM contact-byte tables are found.
	 *
	 * $10 -> 3-frame freeze, no $03C5/$03CB flag
	 * $20 -> 6-frame freeze, sets $03C5
	 * $30 -> 9-frame freeze, sets $03C5
	 * $60 -> 6-frame freeze, sets $03C5 and $03CB
	 */
	switch(hit_kind)
	{
	case PO_CONTACT_HIT_KIND_HEAD:
		return 0x10;
	case PO_CONTACT_HIT_KIND_COUNTER:
		return 0x60;
	case PO_CONTACT_HIT_KIND_STAR:
		return 0x30;
	case PO_CONTACT_HIT_KIND_BODY:
	default:
		return 0x20;
	}
}

static u8 ReasonForHitKind(u8 hit_kind)
{
	switch(hit_kind)
	{
	case PO_CONTACT_HIT_KIND_HEAD:
		return PO_CONTACT_REASON_MAC_HEAD_HIT;
	case PO_CONTACT_HIT_KIND_COUNTER:
		return PO_CONTACT_REASON_MAC_COUNTER_HIT;
	case PO_CONTACT_HIT_KIND_STAR:
		return PO_CONTACT_REASON_MAC_STAR_HIT;
	case PO_CONTACT_HIT_KIND_BODY:
	default:
		return PO_CONTACT_REASON_MAC_BODY_HIT;
	}
}

static u8 ControlReasonForHitKind(u8 hit_kind)
{
	switch(hit_kind)
	{
	case PO_CONTACT_HIT_KIND_HEAD:
		return PO_CONTROL_REASON_MAC_HEAD_HIT;
	case PO_CONTACT_HIT_KIND_COUNTER:
		return PO_CONTROL_REASON_MAC_COUNTER_HIT;
	case PO_CONTACT_HIT_KIND_STAR:
		return PO_CONTROL_REASON_MAC_STAR_HIT;
	case PO_CONTACT_HIT_KIND_BODY:
	default:
		return PO_CONTROL_REASON_MAC_BODY_HIT;
	}
}

static void CaptureQueuedPayloadAsDrop(PO_ContactVM *vm)
{
	vm->last_drop_reason = HitKindIsKnown(vm->queued_hit_kind) != 0 ?
		ReasonForHitKind(vm->queued_hit_kind) : PO_CONTACT_REASON_NONE;
	vm->last_drop_contact_byte = vm->queued_contact_byte;
	vm->last_drop_hit_kind = vm->queued_hit_kind;
	vm->last_drop_control_reason = vm->queued_control_reason;
}

static u8 B457QueuedMetadataIsCoherent(PO_ContactVM *vm)
{
	/*
	 * The queued contact byte, hit kind, and control reason are one payload.
	 * A valid-looking contact byte must not complete when either sidecar was
	 * lost or changed, because that would expose contradictory hit metadata
	 * while still producing freeze, selector, and FX output.
	 */
	if(vm->pending == 0)
	{
		return 0;
	}
	if(HitKindIsKnown(vm->queued_hit_kind) == 0)
	{
		return 0;
	}
	if(ContactByteForHitKind(vm->queued_hit_kind) != vm->queued_contact_byte)
	{
		return 0;
	}
	if(ControlReasonForHitKind(vm->queued_hit_kind) != vm->queued_control_reason)
	{
		return 0;
	}
	return 1;
}

static u8 ContactReasonForOpponentControl(u8 control_reason)
{
	switch(control_reason)
	{
	case PO_CONTROL_REASON_OPPONENT_WHIFF:
		return PO_CONTACT_REASON_OPPONENT_WHIFF;
	case PO_CONTROL_REASON_OPPONENT_HIT:
		return PO_CONTACT_REASON_OPPONENT_HIT;
	default:
		return PO_CONTACT_REASON_NONE;
	}
}

static u8 Flags36ForOpponentControl(u8 control_reason)
{
	switch(control_reason)
	{
	case PO_CONTROL_REASON_OPPONENT_WHIFF:
		return 0x08;
	case PO_CONTROL_REASON_OPPONENT_HIT:
		return 0x02;
	default:
		return 0;
	}
}

static void WriteSelectorBridge(u8 *ram, u16 ram_size, u8 flags36)
{
	/*
	 * Narrow bridge for opponent whiff/hit interactions. These paths are not
	 * part of the translated $B457 Mac-hit byte decoder yet, but they are still
	 * contact-side selector requests feeding the same $B10A/$B139 state.
	 */
	WriteRam(ram, ram_size, PO_CONTACT_RAM_36, flags36);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_37, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_39, 0x01);
	/* Preserve the attack state until its own hit/recovery branch completes. */
}


static u8 SelectorLowRequestIsPending(u8 *ram, u16 ram_size)
{
	u8 flags36;

	flags36 = ReadRam(ram, ram_size, PO_CONTACT_RAM_36);
	return ((flags36 & 0x80) == 0 && (flags36 & 0x0F) != 0) ? 1 : 0;
}

static u8 SelectorBridgeRequestIsPending(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 flags36;

	if(vm->selector_bridge_owned == 0)
	{
		return 0;
	}

	flags36 = ReadRam(ram, ram_size, PO_CONTACT_RAM_36);
	return ((flags36 & 0x80) == 0 && flags36 == vm->selector_bridge_flags36) ? 1 : 0;
}

static void DropSelectorBridgeOwnership(PO_ContactVM *vm)
{
	/*
	 * Drop only the ownership sidecar; do not touch $39/$90 here because they
	 * may now belong to the action-set scheduler or another selector owner.
	 */
	vm->selector_bridge_owned = 0;
	vm->selector_bridge_flags36 = 0;
}

static u8 DropStaleSelectorBridgeOwnership(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	if(vm->selector_bridge_owned == 0)
	{
		return 0;
	}
	if(SelectorBridgeRequestIsPending(vm, ram, ram_size) != 0)
	{
		return 0;
	}

	DropSelectorBridgeOwnership(vm);
	return 1;
}

static u8 FxLatchIsBusy(u8 *ram, u16 ram_size)
{
	return ReadRam(ram, ram_size, PO_CONTACT_RAM_60) != 0 ? 1 : 0;
}

static u8 ContactFxCodeIsKnown(u8 code)
{
	/*
	 * Confirmed bank-11 $8800 sound-request table entries used by the
	 * translated $B4DC-$B524 contact path.  $43-$47 are the staged
	 * side-path requests, $48 is Mac hit, and $49 is opponent hit.
	 */
	return (code >= PO_CONTACT_FX_CODE_STAGE_MIN && code <= PO_CONTACT_FX_CODE_OPPONENT_HIT) ? 1 : 0;
}

static u8 FxForCode(u8 code)
{
	switch(code)
	{
	case PO_CONTACT_FX_CODE_MAC_HIT:
		return PO_CONTACT_FX_MAC_HIT;
	case PO_CONTACT_FX_CODE_OPPONENT_HIT:
		return PO_CONTACT_FX_OPPONENT_HIT;
	default:
		return PO_CONTACT_FX_OTHER;
	}
}

static u8 ContactFxLatchIsValid(u8 latch, u8 code, u8 code70)
{
	if((latch & 0x80) == 0)
	{
		return 0;
	}
	if(code == 0)
	{
		return 0;
	}
	return code70 == code ? 1 : 0;
}

static void WriteContact70DebugIfFxIdle(u8 *ram, u16 ram_size, u8 code)
{
	/*
	 * $70 is also used by the translated $B457 wait path as a transient
	 * contact animation/debug byte. Once $60/$61/$70 hold an armed one-shot
	 * FX latch, do not let those transient writes mutate $70 and make a valid
	 * pending FX event look stale to the stricter v59 consumer.
	 */
	if(FxLatchIsBusy(ram, ram_size) != 0)
	{
		return;
	}

	WriteRam(ram, ram_size, PO_CONTACT_RAM_70, code);
}

static u8 QueueFxRequest(PO_ContactVM *vm, u8 *ram, u16 ram_size, u8 code)
{
	/*
	 * $60/$61/$70 are treated as one one-shot contact-FX latch. Do not
	 * overwrite $70 while $60 is busy, otherwise the debug/sidecar code no
	 * longer matches the consumable $61 event and a later consume clears a
	 * different pending request than the one it actually delivered.
	 */
	if(FxLatchIsBusy(ram, ram_size) != 0)
	{
		vm->last_fx = PO_CONTACT_FX_BUSY_DROP;
		vm->last_fx_drop = FxForCode(code);
		return 0;
	}

	vm->last_fx = PO_CONTACT_FX_NONE;
	WriteRam(ram, ram_size, PO_CONTACT_RAM_70, code);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_61, code);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_60, 0x81);
	return 1;
}

static u8 QueueOrDeferB457Fx(PO_ContactVM *vm, u8 *ram, u16 ram_size, u8 code)
{
	u8 c3;

	/*
	 * Shared translation of $B4E4-$B52E. The ROM writes the new code to
	 * $70 before checking $60; this port keeps the older coherent
	 * $60/$61/$70 latch intact and stores the blocked code in the one-byte
	 * deferred sidecar introduced in v89.
	 */
	if(FxLatchIsBusy(ram, ram_size) != 0)
	{
		c3 = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3);
		vm->deferred_fx_code = code;
		WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, (u8)(c3 | 0x80));
		vm->last_fx = PO_CONTACT_FX_NONE;
		vm->last_result = PO_CONTACT_RESULT_B457_FX_DEFER_WAIT;
		return 0;
	}

	vm->deferred_fx_code = 0x00;
	QueueFxRequest(vm, ram, ram_size, code);
	return 1;
}

static u8 FrameB4FBSidePath(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 c3;
	u8 timer;

	/* Exact $B4FB-$B524 RAM-owned side entry from the Rev-A fixed bank. */
	c3 = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3);
	if(c3 >= 5)
	{
		/* $B502-$B50E: wait until both motion gates are idle and $70=$3A. */
		if(ReadRam(ram, ram_size, PO_CONTACT_RAM_D4) != 0 ||
			ReadRam(ram, ram_size, PO_CONTACT_RAM_D6) != 0 ||
			ReadRam(ram, ram_size, PO_CONTACT_RAM_70) != 0x3A)
		{
			vm->last_result = PO_CONTACT_RESULT_WAIT;
			Capture(vm, ram, ram_size);
			return vm->last_result;
		}

		/* $B510-$B514 selects the final staged request code $43. */
		if(QueueOrDeferB457Fx(vm, ram, ram_size, PO_CONTACT_FX_CODE_STAGE_MIN) != 0)
		{
			vm->last_result = PO_CONTACT_RESULT_SOUND_ONLY;
		}
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	/*
	 * $B516-$B524 uses an actual 8-bit DEC. A zero timer wraps to $FF
	 * and therefore does not reload on this frame.
	 */
	timer = (u8)(ReadRam(ram, ram_size, PO_CONTACT_RAM_03C4) - 1);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C4, timer);
	if(timer != 0)
	{
		vm->last_result = PO_CONTACT_RESULT_WAIT;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C4,
		ReadRam(ram, ram_size, PO_CONTACT_RAM_05D2));
	c3 = (u8)(c3 + 1);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, c3);

	/* $B4DC-$B4E2: staged request codes descend from $47 to $43. */
	if(QueueOrDeferB457Fx(vm, ram, ram_size, (u8)(PO_CONTACT_FX_CODE_MAC_HIT - c3)) != 0)
	{
		vm->last_result = PO_CONTACT_RESULT_SOUND_ONLY;
	}
	Capture(vm, ram, ram_size);
	return vm->last_result;
}

u8 PO_ContactVM_QueueMacHit(PO_ContactVM *vm, u8 *ram, u16 ram_size, u8 hit_kind)
{
	u8 contact_byte;

	if(vm->enabled == 0)
	{
		return 0;
	}

	if(HitKindIsKnown(hit_kind) == 0)
	{
		vm->last_drop_reason = PO_CONTACT_REASON_NONE;
		vm->last_drop_hit_kind = hit_kind;
		vm->last_drop_control_reason = PO_CONTROL_REASON_NONE;
		vm->last_drop_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_B457_BAD_HIT_KIND_DROP;
		Capture(vm, ram, ram_size);
		return 0;
	}

	contact_byte = ContactByteForHitKind(hit_kind);
	if(B457QueuedPayloadIsOrphaned(vm, ram, ram_size) != 0)
	{
		vm->last_drop_reason = ReasonForHitKind(hit_kind);
		vm->last_drop_hit_kind = hit_kind;
		vm->last_drop_control_reason = ControlReasonForHitKind(hit_kind);
		vm->last_drop_contact_byte = contact_byte;
		ClearB457PayloadAndRam(vm, ram, ram_size);
		vm->last_reason = PO_CONTACT_REASON_NONE;
		vm->last_hit_kind = 0xFF;
		vm->last_control_reason = PO_CONTROL_REASON_NONE;
		vm->last_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_B457_ORPHAN_PAYLOAD_CLEAR;
		Capture(vm, ram, ram_size);
		return 0;
	}
	if(B457RequestIsBusy(vm, ram, ram_size) != 0)
	{
		vm->last_drop_reason = ReasonForHitKind(hit_kind);
		vm->last_drop_hit_kind = hit_kind;
		vm->last_drop_control_reason = ControlReasonForHitKind(hit_kind);
		vm->last_drop_contact_byte = contact_byte;
		vm->last_result = PO_CONTACT_RESULT_B457_BUSY_DROP;
		Capture(vm, ram, ram_size);
		return 0;
	}

	ArmB457Inputs(ram, ram_size, contact_byte);
	vm->pending = 1;
	vm->queued_contact_byte = contact_byte;
	vm->queued_hit_kind = hit_kind;
	vm->queued_control_reason = ControlReasonForHitKind(hit_kind);
	/*
	 * A Mac-hit $B457 request can be queued while an opponent whiff/hit
	 * selector bridge is still pending in $36.  v79 will hold $B457
	 * completion until that selector is consumed; keep bridge ownership intact so
	 * the normal release/round-lock cleanup path can still clear only the bytes
	 * that belong to the bridge.  Stale ownership is still dropped here.
	 */
	DropStaleSelectorBridgeOwnership(vm, ram, ram_size);
	vm->last_reason = ReasonForHitKind(hit_kind);
	vm->last_hit_kind = hit_kind;
	vm->last_control_reason = ControlReasonForHitKind(hit_kind);
	vm->last_contact_byte = contact_byte;
	vm->last_result = PO_CONTACT_RESULT_WAIT;
	Capture(vm, ram, ram_size);
	return 1;
}

u8 PO_ContactVM_QueueMacBodyHit(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	return PO_ContactVM_QueueMacHit(vm, ram, ram_size, PO_CONTACT_HIT_KIND_BODY);
}

u8 PO_ContactVM_QueueOpponentInteraction(PO_ContactVM *vm, u8 *ram, u16 ram_size, u8 control_reason)
{
	u8 flags36;
	u8 contact_reason;

	if(vm->enabled == 0)
	{
		return 0;
	}

	flags36 = Flags36ForOpponentControl(control_reason);
	contact_reason = ContactReasonForOpponentControl(control_reason);
	if(flags36 == 0 || contact_reason == PO_CONTACT_REASON_NONE)
	{
		vm->last_drop_reason = PO_CONTACT_REASON_NONE;
		vm->last_drop_hit_kind = 0xFF;
		vm->last_drop_control_reason = control_reason;
		vm->last_drop_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_BAD_OPPONENT_CONTROL_DROP;
		Capture(vm, ram, ram_size);
		return 0;
	}

	if(SelectorBridgeRequestIsPending(vm, ram, ram_size) != 0)
	{
		vm->last_drop_reason = contact_reason;
		vm->last_drop_hit_kind = 0xFF;
		vm->last_drop_control_reason = control_reason;
		vm->last_drop_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_OPPONENT_BRIDGE_BUSY_DROP;
		Capture(vm, ram, ram_size);
		return 0;
	}

	/*
	 * Do not let a new opponent bridge request overwrite a selector request
	 * already pending in $36, even when that request was produced by another
	 * contact path such as translated $B457.  A locked/consumed selector
	 * ($36 bit 7 set) is owned by the action-set VM and is not busy here.
	 */
	if(SelectorLowRequestIsPending(ram, ram_size) != 0)
	{
		if(vm->selector_bridge_owned != 0)
		{
			DropSelectorBridgeOwnership(vm);
		}
		vm->last_drop_reason = contact_reason;
		vm->last_drop_hit_kind = 0xFF;
		vm->last_drop_control_reason = control_reason;
		vm->last_drop_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_OPPONENT_SELECTOR_BUSY_DROP;
		Capture(vm, ram, ram_size);
		return 0;
	}

	if(vm->selector_bridge_owned != 0)
	{
		DropSelectorBridgeOwnership(vm);
	}

	WriteSelectorBridge(ram, ram_size, flags36);
	vm->selector_bridge_owned = 1;
	vm->selector_bridge_flags36 = flags36;
	if(control_reason == PO_CONTROL_REASON_OPPONENT_HIT)
	{
		QueueFxRequest(vm, ram, ram_size, PO_CONTACT_FX_CODE_OPPONENT_HIT);
	}
	vm->pending = 0;
	vm->last_reason = contact_reason;
	vm->last_hit_kind = 0xFF;
	vm->last_control_reason = control_reason;
	vm->last_contact_byte = 0x00;
	vm->last_result = PO_CONTACT_RESULT_WRITE36_BRIDGE;
	Capture(vm, ram, ram_size);
	return 1;
}


u8 PO_ContactVM_IsFrameFreezeActive(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	if(vm->enabled == 0)
	{
		return 0;
	}

	return ReadRam(ram, ram_size, PO_CONTACT_RAM_0322) != 0 ? 1 : 0;
}

u8 PO_ContactVM_FrameFreeze(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 freeze;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return 0;
	}

	freeze = ReadRam(ram, ram_size, PO_CONTACT_RAM_0322);
	if(freeze == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		Capture(vm, ram, ram_size);
		return 0;
	}

	freeze--;
	WriteRam(ram, ram_size, PO_CONTACT_RAM_0322, freeze);
	vm->last_result = PO_CONTACT_RESULT_FREEZE_TICK;
	Capture(vm, ram, ram_size);
	return 1;
}

u8 PO_ContactVM_ClearFrameFreeze(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	if(vm->enabled == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return 0;
	}

	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_0322) == 0)
	{
		Capture(vm, ram, ram_size);
		return 0;
	}

	WriteRam(ram, ram_size, PO_CONTACT_RAM_0322, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_0321, 0x00);
	vm->last_result = PO_CONTACT_RESULT_FREEZE_CLEAR;
	Capture(vm, ram, ram_size);
	return 1;
}

u8 PO_ContactVM_ConsumeFx(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 latch;
	u8 code;
	u8 code70;
	u8 fx;

	if(vm->enabled == 0)
	{
		vm->last_fx = PO_CONTACT_FX_NONE;
		vm->last_fx_code = 0x00;
		return PO_CONTACT_FX_NONE;
	}

	latch = ReadRam(ram, ram_size, PO_CONTACT_RAM_60);
	code = ReadRam(ram, ram_size, PO_CONTACT_RAM_61);
	code70 = ReadRam(ram, ram_size, PO_CONTACT_RAM_70);
	if(ContactFxLatchIsValid(latch, code, code70) == 0)
	{
		vm->last_fx = PO_CONTACT_FX_NONE;
		vm->last_fx_code = 0x00;

		/*
		 * $70 also carries non-FX contact wait/debug codes from the translated
		 * $B457 path.  Do not erase those when $60/$61 are idle; only clear
		 * malformed one-shot FX latch state.
		 */
		if(latch != 0 || code != 0 || ContactFxCodeIsKnown(code70) != 0)
		{
			WriteRam(ram, ram_size, PO_CONTACT_RAM_60, 0x00);
			WriteRam(ram, ram_size, PO_CONTACT_RAM_61, 0x00);
			WriteRam(ram, ram_size, PO_CONTACT_RAM_70, 0x00);
			vm->last_result = PO_CONTACT_RESULT_FX_STALE_CLEAR;
		}
		Capture(vm, ram, ram_size);
		return PO_CONTACT_FX_NONE;
	}

	fx = FxForCode(code);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_60, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_61, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_70, 0x00);
	vm->last_fx = fx;
	vm->last_fx_code = code;
	vm->last_result = PO_CONTACT_RESULT_FX_CLEAR;
	Capture(vm, ram, ram_size);
	return fx;
}


u8 PO_ContactVM_ClearFx(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 latch;
	u8 code;
	u8 code70;

	if(vm->enabled == 0)
	{
		vm->last_fx = PO_CONTACT_FX_NONE;
		vm->last_fx_code = 0x00;
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return 0;
	}

	latch = ReadRam(ram, ram_size, PO_CONTACT_RAM_60);
	code = ReadRam(ram, ram_size, PO_CONTACT_RAM_61);
	code70 = ReadRam(ram, ram_size, PO_CONTACT_RAM_70);
	if(latch == 0 && code == 0 && ContactFxCodeIsKnown(code70) == 0)
	{
		vm->last_fx = PO_CONTACT_FX_NONE;
		vm->last_fx_code = 0x00;
		Capture(vm, ram, ram_size);
		return 0;
	}

	WriteRam(ram, ram_size, PO_CONTACT_RAM_60, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_61, 0x00);
	if(latch != 0 || code != 0 || ContactFxCodeIsKnown(code70) != 0)
	{
		WriteRam(ram, ram_size, PO_CONTACT_RAM_70, 0x00);
	}
	vm->last_fx = PO_CONTACT_FX_NONE;
	vm->last_fx_code = 0x00;
	vm->last_result = ContactFxLatchIsValid(latch, code, code70) != 0 ?
		PO_CONTACT_RESULT_FX_CLEAR : PO_CONTACT_RESULT_FX_STALE_CLEAR;
	Capture(vm, ram, ram_size);
	return 1;
}



u8 PO_ContactVM_ClearSelectorRequest(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 flags36;
	u8 changed;
	u8 bridge_pending;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return 0;
	}

	changed = 0;
	flags36 = ReadRam(ram, ram_size, PO_CONTACT_RAM_36);
	bridge_pending = (u8)(vm->selector_bridge_owned != 0 &&
		(flags36 & 0x80) == 0 && flags36 == vm->selector_bridge_flags36);

	if((flags36 & 0x80) == 0 && (flags36 & 0x0F) != 0)
	{
		WriteRam(ram, ram_size, PO_CONTACT_RAM_36, 0x00);
		changed = 1;
	}

	/*
	 * Opponent whiff/hit selector bridge owns a small sidecar write set:
	 *   $37=$00, $39=$01, $90=$01.
	 * Only clear $39/$90 if $36 still exactly matches the bridge-seeded request.
	 * If the selector VM consumed it ($36=$80) or another VM changed $36, drop
	 * contact ownership without clearing scheduler-owned sidecar state.
	 */
	if(bridge_pending != 0)
	{
		if(ReadRam(ram, ram_size, PO_CONTACT_RAM_37) == 0x00)
		{
			WriteRam(ram, ram_size, PO_CONTACT_RAM_37, 0x00);
		}
		if(ReadRam(ram, ram_size, PO_CONTACT_RAM_39) == 0x01)
		{
			WriteRam(ram, ram_size, PO_CONTACT_RAM_39, 0x00);
			changed = 1;
		}
		if(ReadRam(ram, ram_size, PO_CONTACT_RAM_90) == 0x01)
		{
			WriteRam(ram, ram_size, PO_CONTACT_RAM_90, 0x00);
			changed = 1;
		}
		vm->selector_bridge_owned = 0;
		vm->selector_bridge_flags36 = 0;
	}
	else if(vm->selector_bridge_owned != 0 &&
		((flags36 & 0x80) != 0 || flags36 != vm->selector_bridge_flags36))
	{
		DropSelectorBridgeOwnership(vm);
	}

	if(changed == 0)
	{
		Capture(vm, ram, ram_size);
		return 0;
	}

	vm->last_result = bridge_pending != 0 ? PO_CONTACT_RESULT_SELECTOR_BRIDGE_CLEAR : PO_CONTACT_RESULT_SELECTOR_CLEAR;
	Capture(vm, ram, ram_size);
	return 1;
}


u8 PO_ContactVM_ClearRoundLockState(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 mask;
	u8 b457_result;
	u8 fx_result;
	u8 freeze_result;
	u8 selector_result;

	if(vm->enabled == 0)
	{
		vm->last_round_lock_clear_mask = 0x00;
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return 0;
	}

	mask = 0x00;
	b457_result = PO_CONTACT_RESULT_IDLE;
	fx_result = PO_CONTACT_RESULT_IDLE;
	freeze_result = PO_CONTACT_RESULT_IDLE;
	selector_result = PO_CONTACT_RESULT_IDLE;

	if(PO_ContactVM_ClearPending(vm, ram, ram_size) != 0)
	{
		b457_result = vm->last_result;
		if(b457_result == PO_CONTACT_RESULT_B457_RESIDUE_CLEAR)
		{
			mask |= PO_CONTACT_ROUND_LOCK_CLEAR_RESIDUE;
		}
		else
		{
			mask |= PO_CONTACT_ROUND_LOCK_CLEAR_PENDING;
		}
	}
	if(PO_ContactVM_ClearFx(vm, ram, ram_size) != 0)
	{
		mask |= PO_CONTACT_ROUND_LOCK_CLEAR_FX;
		fx_result = vm->last_result;
	}
	if(PO_ContactVM_ClearFrameFreeze(vm, ram, ram_size) != 0)
	{
		mask |= PO_CONTACT_ROUND_LOCK_CLEAR_FREEZE;
		freeze_result = vm->last_result;
	}
	if(PO_ContactVM_ClearSelectorRequest(vm, ram, ram_size) != 0)
	{
		mask |= PO_CONTACT_ROUND_LOCK_CLEAR_SELECTOR;
		selector_result = vm->last_result;
	}

	vm->last_round_lock_clear_mask = mask;
	if((mask & PO_CONTACT_ROUND_LOCK_CLEAR_PENDING) != 0)
	{
		vm->last_result = b457_result;
	}
	else if((mask & PO_CONTACT_ROUND_LOCK_CLEAR_FX) != 0)
	{
		vm->last_result = fx_result;
	}
	else if((mask & PO_CONTACT_ROUND_LOCK_CLEAR_FREEZE) != 0)
	{
		vm->last_result = freeze_result;
	}
	else if((mask & PO_CONTACT_ROUND_LOCK_CLEAR_SELECTOR) != 0)
	{
		vm->last_result = selector_result;
	}
	else if((mask & PO_CONTACT_ROUND_LOCK_CLEAR_RESIDUE) != 0)
	{
		vm->last_result = b457_result;
	}
	else
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
	}
	Capture(vm, ram, ram_size);
	return mask;
}

u8 PO_ContactVM_ReleaseSelectorBridgeIfConsumed(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 flags36;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return 0;
	}

	if(SelectorBridgeRequestIsPending(vm, ram, ram_size) != 0)
	{
		Capture(vm, ram, ram_size);
		return 0;
	}

	if(vm->selector_bridge_owned == 0)
	{
		Capture(vm, ram, ram_size);
		return 0;
	}

	flags36 = ReadRam(ram, ram_size, PO_CONTACT_RAM_36);
	(void)flags36;
	DropSelectorBridgeOwnership(vm);
	vm->last_result = PO_CONTACT_RESULT_SELECTOR_BRIDGE_RELEASE;
	Capture(vm, ram, ram_size);
	return 1;
}

u8 PO_ContactVM_ClearPending(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 active_pending;
	u8 orphan_payload;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return 0;
	}

	if(B457StateIsArmed(vm, ram, ram_size) == 0)
	{
		Capture(vm, ram, ram_size);
		return 0;
	}

	orphan_payload = B457QueuedPayloadIsOrphaned(vm, ram, ram_size);
	active_pending = B457PendingPayloadIsArmed(vm, ram, ram_size);
	vm->pending = 0;
	vm->queued_contact_byte = 0x00;
	vm->queued_hit_kind = 0xFF;
	vm->queued_control_reason = PO_CONTROL_REASON_NONE;
	vm->deferred_fx_code = 0x00;
	if(active_pending != 0)
	{
		vm->last_reason = PO_CONTACT_REASON_NONE;
		vm->last_hit_kind = 0xFF;
		vm->last_control_reason = PO_CONTROL_REASON_NONE;
		vm->last_contact_byte = 0x00;
	}
	/*
	 * Do not clear completed-contact debug fields for residue-only cleanup.
	 * A round-lock frame can clear $CF/$C1/$03C1 after the contact byte already
	 * completed; render/debug still needs to see the completed hit byte/kind.
	 * True queued/in-flight cancellation still clears the normal contact fields.
	 *
	 * Also do not clear the per-frame busy-drop sidecar here. Round-lock cleanup
	 * can run after a same-frame refused $B457 request; that diagnostic should
	 * stay visible until the next PO_ContactVM_BeginFrame() call.
	 */
	WriteRam(ram, ram_size, PO_CONTACT_RAM_CF, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_D5, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_D7, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_C1, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C1, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C4, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_05D2, 0x00);
	DropStaleSelectorBridgeOwnership(vm, ram, ram_size);
	if(orphan_payload != 0)
	{
		vm->last_result = PO_CONTACT_RESULT_B457_ORPHAN_PAYLOAD_CLEAR;
	}
	else
	{
		vm->last_result = active_pending != 0 ?
			PO_CONTACT_RESULT_PENDING_CLEAR : PO_CONTACT_RESULT_B457_RESIDUE_CLEAR;
	}
	Capture(vm, ram, ram_size);
	return 1;
}


u8 PO_ContactVM_ServiceDeferredFx(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 code;
	u8 c3;

	if(vm->enabled == 0 || vm->deferred_fx_code == 0)
	{
		return 0;
	}

	code = vm->deferred_fx_code;
	c3 = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3);
	if(FxLatchIsBusy(ram, ram_size) != 0)
	{
		/*
		 * ROM $B526-$B52B: keep bit 7 set while $60 owns an older event.
		 * The deferred code lives in a VM sidecar instead of overwriting $70,
		 * preserving the strict $60/$61/$70 one-shot latch coherence.
		 */
		WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, (u8)(c3 | 0x80));
		vm->last_result = PO_CONTACT_RESULT_B457_FX_DEFER_WAIT;
		Capture(vm, ram, ram_size);
		return 0;
	}

	/* ROM $B4F4 -> $B4E4: clear bit 7 and retry the saved effect. */
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, (u8)(c3 & 0x7F));
	vm->deferred_fx_code = 0x00;
	QueueFxRequest(vm, ram, ram_size, code);
	vm->last_result = PO_CONTACT_RESULT_B457_FX_DEFER_EMIT;
	Capture(vm, ram, ram_size);
	return 1;
}


u8 PO_ContactVM_FrameB4FB(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	if(vm->enabled == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return vm->last_result;
	}

	return FrameB4FBSidePath(vm, ram, ram_size);
}

u8 PO_ContactVM_FrameB457(PO_ContactVM *vm, u8 *ram, u16 ram_size)
{
	u8 a;
	u8 contact_byte;
	u8 freeze;
	u8 c3;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_CONTACT_RESULT_IDLE;
		return vm->last_result;
	}

	if(ReadRam(ram, ram_size, PO_CONTACT_RAM_CF) == 0)
	{
		/*
		 * $CF is the translated $B457 entry gate. A live queued sidecar or
		 * countdown/high-bit RAM gate without $CF can never advance: the old
		 * early return left it permanently busy during active fight logic.
		 * Preserve any queued tuple for diagnostics, then clear only genuine
		 * in-flight state. Completed-contact residue ($C1/$03C1 only) remains
		 * untouched for the normal residue/round-lock cleanup path.
		 */
		if(B457PendingPayloadIsArmed(vm, ram, ram_size) != 0)
		{
			CaptureQueuedPayloadAsDrop(vm);
			ClearB457PayloadAndRam(vm, ram, ram_size);
			vm->last_reason = PO_CONTACT_REASON_NONE;
			vm->last_hit_kind = 0xFF;
			vm->last_control_reason = PO_CONTROL_REASON_NONE;
			vm->last_contact_byte = 0x00;
			vm->last_result = PO_CONTACT_RESULT_B457_MISSING_ENTRY_GATE_CLEAR;
			Capture(vm, ram, ram_size);
			return vm->last_result;
		}

		vm->last_result = PO_CONTACT_RESULT_IDLE;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	a = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3);
	if((a & 0x80) == 0 && a != 0 && B457QueuedSidecarIsDirty(vm) != 0 &&
		B457ActiveSideGateIsPresent(ram, ram_size) == 0)
	{
		/*
		 * A queued Mac-hit created by ArmB457Inputs() always starts with an
		 * active-side high bit in $D5/$D7. If the queued tuple remains live but
		 * both bits are lost while $03C3 is still nonzero, the translated $B4FB
		 * side path can only wait or raise the countdown toward five; it has no
		 * route back to the final contact-byte decode. Clear that deadlocked
		 * translated queue before the selector-busy hold can hide it indefinitely.
		 *
		 * RAM-only $B4FB state with no VM queued sidecar remains available for a
		 * later exact upstream translation and is not classified as malformed.
		 */
		CaptureQueuedPayloadAsDrop(vm);
		ClearB457PayloadAndRam(vm, ram, ram_size);
		vm->last_reason = PO_CONTACT_REASON_NONE;
		vm->last_hit_kind = 0xFF;
		vm->last_control_reason = PO_CONTROL_REASON_NONE;
		vm->last_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_B457_MISSING_ACTIVE_GATE_CLEAR;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}
	if(a == 1 && SelectorLowRequestIsPending(ram, ram_size) != 0)
	{
		/*
		 * The translated $B457 completion is about to force $36=$02.  If a
		 * previous low-bit selector request is still pending in $36, hold this
		 * contact for another late-frame pass instead of overwriting it.
		 * Locked/consumed selector state ($36 bit 7 set) is not treated as
		 * pending here; the action-set VM already owns that state.
		 */
		vm->last_result = PO_CONTACT_RESULT_B457_SELECTOR_BUSY_WAIT;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}
	if((a & 0x80) != 0)
	{
		if(vm->deferred_fx_code != 0)
		{
			PO_ContactVM_ServiceDeferredFx(vm, ram, ram_size);
			return vm->last_result;
		}

		/* $B4F4: clear high bit for RAM-only sound/animation state. */
		WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, (u8)(a & 0x7F));
		vm->last_result = PO_CONTACT_RESULT_SOUND_ONLY;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}
	if(a == 0)
	{
		/*
		 * $03C3 is the translated contact countdown.  A live queued sidecar
		 * or $D5/$D7 high-bit gate with $CF still present but $03C3 already
		 * zero cannot advance through the active-contact branch.  The old idle
		 * return left that request permanently busy, mirroring the missing-$CF
		 * deadlock fixed in v86 from the opposite side of the gate pair.
		 *
		 * Completed-contact residue has no pending tuple or high-bit gate, so it
		 * still returns idle and remains available to residue/round-lock cleanup.
		 */
		if(B457PendingPayloadIsArmed(vm, ram, ram_size) != 0)
		{
			CaptureQueuedPayloadAsDrop(vm);
			ClearB457PayloadAndRam(vm, ram, ram_size);
			vm->last_reason = PO_CONTACT_REASON_NONE;
			vm->last_hit_kind = 0xFF;
			vm->last_control_reason = PO_CONTROL_REASON_NONE;
			vm->last_contact_byte = 0x00;
			vm->last_result = PO_CONTACT_RESULT_B457_MISSING_COUNTDOWN_CLEAR;
			Capture(vm, ram, ram_size);
			return vm->last_result;
		}

		vm->last_result = PO_CONTACT_RESULT_IDLE;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	/*
	 * $B462-$B477 gate: a negative $D5 or $D7 indicates the active contact side.
	 * Clear the high bits and decrement $03C3.
	 */
	a = ReadRam(ram, ram_size, PO_CONTACT_RAM_D5);
	if((a & 0x80) != 0)
	{
		WriteRam(ram, ram_size, PO_CONTACT_RAM_D5, (u8)(a & 0x7F));
		a = ReadRam(ram, ram_size, PO_CONTACT_RAM_D7);
	}
	else
	{
		a = ReadRam(ram, ram_size, PO_CONTACT_RAM_D7);
		if((a & 0x80) == 0)
		{
			return FrameB4FBSidePath(vm, ram, ram_size);
		}
	}

	WriteRam(ram, ram_size, PO_CONTACT_RAM_D7, (u8)(a & 0x7F));
	c3 = ReadRam(ram, ram_size, PO_CONTACT_RAM_03C3);
	c3--;
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C3, c3);

	if(c3 != 0)
	{
		if(c3 < 5)
		{
			WriteContact70DebugIfFxIdle(ram, ram_size, (u8)(PO_CONTACT_FX_CODE_MAC_HIT - c3));
		}
		else
		{
			WriteContact70DebugIfFxIdle(ram, ram_size, 0x3A);
		}
		vm->last_result = PO_CONTACT_RESULT_WAIT;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	/* $B489-$B4D1: decode contact byte and force selector request $36=$02. */
	if(B457QueuedPayloadIsMissing(vm) != 0)
	{
		ClearB457PayloadAndRam(vm, ram, ram_size);
		vm->last_reason = PO_CONTACT_REASON_NONE;
		vm->last_hit_kind = 0xFF;
		vm->last_control_reason = PO_CONTROL_REASON_NONE;
		vm->last_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_B457_MISSING_PAYLOAD_CLEAR;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}
	if(B457QueuedPayloadIsKnown(vm) == 0)
	{
		ClearB457PayloadAndRam(vm, ram, ram_size);
		vm->last_reason = PO_CONTACT_REASON_NONE;
		vm->last_hit_kind = 0xFF;
		vm->last_control_reason = PO_CONTROL_REASON_NONE;
		vm->last_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_B457_BAD_PAYLOAD_CLEAR;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}
	if(B457QueuedMetadataIsCoherent(vm) == 0)
	{
		/* Preserve the malformed tuple in the drop sidecar before clearing it. */
		CaptureQueuedPayloadAsDrop(vm);
		ClearB457PayloadAndRam(vm, ram, ram_size);
		vm->last_reason = PO_CONTACT_REASON_NONE;
		vm->last_hit_kind = 0xFF;
		vm->last_control_reason = PO_CONTROL_REASON_NONE;
		vm->last_contact_byte = 0x00;
		vm->last_result = PO_CONTACT_RESULT_B457_BAD_METADATA_CLEAR;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	contact_byte = vm->queued_contact_byte;
	freeze = ContactFreezeFromByte(contact_byte);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_0322, freeze);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_0321, 0x00);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C5, (u8)((contact_byte >> 5) & 0x01));
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03CB, (u8)((contact_byte >> 6) & 0x01));
	/*
	 * A live opponent selector bridge would have been caught by the v79
	 * selector-busy hold above.  If ownership is still present at the final
	 * Mac-hit completion, it is stale; drop only the ownership sidecar before
	 * this path writes its own $36=$02 request.  Without this, a stale old
	 * hit-bridge sidecar with flags36=$02 can incorrectly claim the new
	 * Mac-hit selector request and later clear/release the wrong owner.
	 */
	DropStaleSelectorBridgeOwnership(vm, ram, ram_size);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_36, 0x02);
	WriteRam(ram, ram_size, PO_CONTACT_RAM_03C1,
		(u8)(ReadRam(ram, ram_size, PO_CONTACT_RAM_03C1) + 0x0A));

	/*
	 * $B4DC-$B52E: request code $48 immediately when $60 is idle. If an
	 * older one-shot FX event still owns the latch, preserve that event and
	 * defer this contact FX behind $03C3 bit 7, matching the ROM retry path.
	 */
	QueueOrDeferB457Fx(vm, ram, ram_size, PO_CONTACT_FX_CODE_MAC_HIT);

	vm->pending = 0;
	vm->last_reason = PO_CONTACT_REASON_ROM_B457;
	vm->last_hit_kind = vm->queued_hit_kind;
	vm->last_control_reason = vm->queued_control_reason;
	vm->last_contact_byte = contact_byte;
	vm->queued_contact_byte = 0x00;
	vm->queued_hit_kind = 0xFF;
	vm->queued_control_reason = PO_CONTROL_REASON_NONE;
	vm->last_result = PO_CONTACT_RESULT_WRITE36;
	Capture(vm, ram, ram_size);
	return vm->last_result;
}
