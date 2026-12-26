/* Private persistent-field row coordinator helper, not a C ABI entry.
 * Inputs Y=unchanged45/60B row frame, r6:7=work, r13=field/public mode,
 * r24=checked current latch, frame1=new viewport, frame38=current Y80..223.
 * Output24=1 if classes/key origins reused, else0; clobbers r18..20,25,Z.
 * Always commits viewport36/latch35. Only a field fineY1..7 with equal
 * viewport/latch may reuse frame29..34 and key341..347. Sequential Visit
 * already completed the previous row; fineY0 always refreshes classes.
 * OAM, shadow/image, banks and field epoch remain immutable under Visit's
 * original checked contract. Every per-row decode/draw/admission still runs.
 * No new state/frame; public mode never reads old class/key or writes work.
 */
.section .native_fg_key,"ax",@progbits
.global PO_NativeFightRows_ClassReuse
.hidden PO_NativeFightRows_ClassReuse
.type PO_NativeFightRows_ClassReuse,@function
PO_NativeFightRows_ClassReuse:
 ldd r18,Y+1
 ldd r19,Y+38
 andi r19,7
 clr r25
 tst r13
 breq .Lclass_reuse_store
 tst r19
 breq .Lclass_reuse_store
 ldd r20,Y+36
 cp r18,r20
 brne .Lclass_reuse_store
 ldd r20,Y+35
 cp r24,r20
 brne .Lclass_reuse_store
 movw r30,r6
 subi r30,lo8(-345)
 sbci r31,hi8(-345)
 st Z,r19
 ldi r25,1
.Lclass_reuse_store:
 std Y+36,r18
 std Y+35,r24
 mov r24,r25
 ret
.size PO_NativeFightRows_ClassReuse,.-PO_NativeFightRows_ClassReuse
