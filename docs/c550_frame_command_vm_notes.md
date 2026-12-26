# $C550 frame-command dispatch table

| high nibble | handler | modeled meaning |
|---:|---:|---|
| `$0` | `$C58D` | set $92=low, load $A1, set $A0=$80 |
| `$1` | `$C59B` | set $92=low, load $A1/$B0/$B1, set $A0=$80 |
| `$2` | `$C5B3` | set $92=low; nonzero low loads $B0/$B1 |
| `$3` | `$C5B7` | conditional branch through $AEAB |
| `$4` | `$C5C8` | set $A2=1 then handler 0 |
| `$5` | `$C5CE` | set $A2=1 then handler 1 |
| `$6` | `$C5D4` | set $92=low, step/load $B0, set $A0=1 |
| `$7` | `$C5E6` | repeat-count wrapper then handler 6 |
| `$8` | `$C5F9` | load immediate delay byte into $92 |
| `$9` | `$C600` | copy low bytes into RAM destination |
| `$A` | `$C61E` | move $B0/$B1 toward $04D0/$04D1 using $04D2/$04D3 |
| `$B` | `$C670` | $B?-$E? stream/control subdispatch |
| `$C` | `$C670` | $B?-$E? stream/control subdispatch |
| `$D` | `$C670` | $B?-$E? stream/control subdispatch |
| `$E` | `$C670` | $B?-$E? stream/control subdispatch |
| `$F` | `$C720` | secondary subdispatch |

## `$B?-$E?` secondary subdispatch

| low nibble | handler | modeled meaning |
|---:|---:|---|
| `$0` | `$C68E` | call-like stream switch; save $94/$95/$93 in $9E/$9F/$9D |
| `$1` | `$C6AA` | return from call-like stream switch |
| `$4` | `$C6BD` | load $92 from $0581 |
| `$5` | `$C6C3` | clear $97 and continue |
| `$6` | `$C6CA` | clear bit 5 of $10, set $80=$08 |
| `$7` | `$C6D7` | set bit 5 of $10, set $80=$10 |
| `$8` | `$C6DF` | absolute RAM compare and branch |
| `$9` | `$C6EA` | clock enable/temp-stop update through $0300/$0301/$0306 |
| `$C` | `$C70C` | score digit/control write to $F0+(operand&3) |

## `$F?` secondary subdispatch

| low nibble | handler | modeled meaning |
|---:|---:|---|
| `$0` | `$C744` | $98 branch-list wait/select; holds command when not ready |
| `$1` | `$C770` | stream switch: low, high, pc |
| `$2` | `$C784` | zero-page RAM compare and branch |
| `$3` | `$C7A7` | decrement $96 loop counter and branch |
| `$4` | `$C7B6` | force $90=$81 |
| `$5` | `$C7BB` | load $96 loop counter |
| `$6` | `$C7C2` | load $B4/$B5 pair |
| `$7` | `$C7D1` | load four bytes into $B6-$B9 |
| `$8` | `$C7E1` | increment $53 twice, set $52 |
| `$9` | `$C7EA` | set $97=1 and continue |
| `$A` | `$C7F1` | store immediate byte through zero-page pointer |
| `$B` | `$C806` | copy $0585 to $4A |
| `$C` | `$C80C` | wait on $4A |
| `$D` | `$C816` | load $5A |
| `$E` | `$C81D` | set $91=$82 |
| `$F` | `$C821` | set $91=$83 and hold PC |

## v17 integration notes

v17 replaces the rough v16 `$B?-$E?` and `$F?` subdispatch models with handler-specific behavior from the fixed-bank disassembly:

- `$B0/$C0/$D0/$E0`: call-like stream switch, saving `$94/$95/$93` in `$9E/$9F/$9D`.
- `$B1/$C1/$D1/$E1`: return from the saved stream.
- `$B4-$B9/$C4-$C9/$D4-$D9/$E4-$E9`: scheduler/control side effects for `$92`, `$97`, `$10`, `$80`, absolute RAM compare, and clock control.
- `$BC/$CC/$DC/$EC`: score/control byte write into `$F0+(operand&3)`.
- `$F0-$FF`: corrected to match the actual `$C724` table. v16 had several low-nibble meanings shifted by one.

This still does not claim full frame-command parity. The VM now has more faithful side effects, but stream extents and some high-level renderer meaning are still research targets.
