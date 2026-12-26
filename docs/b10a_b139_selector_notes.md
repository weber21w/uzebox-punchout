# `$B10A/$B139` selector notes, v7

v7 adds a C model of the fixed-bank selector path between the profile loader and the pattern-stream VM.

## `$B10A` gate

The selector only runs when:

```text
($90 & $7F) == $01
$36 bit 7 is clear
```

Then it chooses an action-set number like this:

```text
if $36 == 0:
    use $37 only if bit 7 is set, selected = $37 & 7
else if $36 bit 0: selected = 1
else if $36 bit 1: selected = 7
else if $36 bit 2: selected = 6
else if $36 bit 3: selected = 2
else no selection
```

The profile VM leaves `$37` negative for the initial select, which picks action set `0` for bank-0 matches.

## `$B139` select

`$B139` maps the selected action set to a scheduler row in `$0500`:

```text
selected = A & 7
base = (selected & 6) << 4     ; 00, 20, 40, or 60
pair = (selected & 1) << 1     ; first or second stream pointer in row
$3B/$3C = word[$0500 + base + pair]
$3A = 0
$37 = 0
$39 = 1
$0584 = $0504 + base
$0580/$0581 = $0505 + base
$0582 = ($0506 + base) & 7
$0583 = (($0506 + base) & $F8) >> 3
$0585-$058C = $0507+$base through $050E+$base
$36 = $80
```

The selected stream pointer is now passed to `PO_PatternVM_SelectStream()`.

## Why this matters

Earlier builds used only two stream windows per bank-0 matchup. The real selector can pick additional stream starts such as `$9496`, `$94B9`, `$978F`, `$97BC`, and `$97CB`. v7 includes all of those small windows so `F0` reselects no longer collapse to a fake slot bit.

## Remaining risk

The selector model is much stronger than the previous v6 slot switch, but `$B196` itself still has provisional low-opcode decoding. Exact Glass Joe timing now depends mostly on finishing those low command families.
