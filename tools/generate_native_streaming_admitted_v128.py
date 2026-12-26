"""Pair internal row continuation with the validated full and partial runners."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def coordinator(text):
    old = '.Lss_group:\n'
    assert text.count(old) == 1
    return text.replace(old, '.global PO_NativeStreamingForeground_GroupAdmitted\n'
                        '.hidden PO_NativeStreamingForeground_GroupAdmitted\n'
                        'PO_NativeStreamingForeground_GroupAdmitted:\n' + old)


def generate(out, sources, bind):
    selected, result = set(), []
    for source in sources:
        if source.name in ('NativeStreamingFullFight.c', 'NativeStreamingSnapshotVisit.s'):
            name = source.name
            text = bind(source).decode()
            old = 'PO_NativeStreamingForeground_Row'
            assert text.count(old) == 1, name
            text = text.replace(old, old + 'Admitted')
            if source.suffix == '.c':
                text = ('#include "NativeStreamingForeground.h"\n'
                        'extern u8 PO_NativeStreamingForeground_RowAdmitted(PO_NativeImmutableStream*,u8,PO_NativeDirectRow*);\n' + text)
            replacement = out / name.replace('Streaming', 'StreamingAdmitted')
            replacement.write_text(text)
            bind(replacement)
            result.append(replacement)
            selected.add(name)
        elif source == ROOT / 'src/NativeStreamingCoordinator.s':
            replacement = out / 'NativeStreamingGroupedCoordinator.s'
            replacement.write_text(coordinator(bind(source).decode()))
            bind(replacement)
            result.append(replacement)
            selected.add(source.name)
        else:
            result.append(source)
    assert selected == {'NativeStreamingFullFight.c', 'NativeStreamingSnapshotVisit.s', 'NativeStreamingCoordinator.s'}, selected
    assembly = ROOT / 'src/NativeStreamingAdmittedRow.s'
    bind(assembly)
    bind(Path(__file__))
    return result + [assembly]
