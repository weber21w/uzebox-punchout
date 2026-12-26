"""Symbolic-color catalog helpers, independent of physical palette aliases."""
from native_independent_codec import decode
from native_independent_payloads import payloads

FIXED = {16: 0, 17: 114, 18: 255, 19: 183, 20: 23}


def source_cases(root, gfx, bind, symbols):
    import json
    proof = json.loads(bind(gfx / 'validation.json'));assert proof['passed']
    recipes = set()
    for item in proof['image_cases']:
        image = bind(gfx / f'fight-{item["match"]:02}.bin', item['sha256'])
        layout = json.loads(bind(gfx / f'fight-{item["match"]:02}.json'))
        seg = layout['native_row_lookup']['segments'][0]
        stream = image[seg['address']:seg['address'] + seg['bytes']]
        recipes.add(((int.from_bytes(stream[16:18], 'little'), 0),))
        for at, size, count in payloads(stream):
            for row in decode(stream[20 + at:20 + at + size], count):
                if row['draws']:recipes.add(tuple((pc, (x + 8) & 255) for pc, x in row['draws']))
    assert len(recipes) == 1530
    cases = []
    for recipe in sorted(recipes):
        geom = {28: recipe[0][1] & 255, 29: 9 + (recipe[0][1] >> 8)}
        if len(recipe) > 1:geom.update({24: recipe[1][0] & 255, 25: recipe[1][0] >> 8, 23: recipe[1][1]})
        cases.append(dict(kind='legacy', key=[list(v) for v in recipe], pc=recipe[0][0] * 2, registers=geom))
    relocation = json.loads(bind(gfx / 'relocations.json'))
    choices = json.loads(bind(root / 'build/native-solo-mac-font-v71/choices.json'))
    for i, choice in enumerate(choices):
        pc = choice['pc'] if choice['dual'] else relocation[str(choice['pc'])]
        geom = {28: choice['x'] & 255, 29: 9 + (choice['x'] >> 8)}
        if choice['dual']:geom.update({24: pc & 255, 25: pc >> 8, 23: choice['x']})
        cases.append(dict(kind='Mac', key=i, pc=symbols['PO_NativeSoloMac_Entry'] if choice['dual'] else pc * 2, registers=geom))
    for i, function in enumerate(json.loads(bind(root / 'build/native-fight-edge-font-v74/functions.json'))):
        cases.append(dict(kind='edge', key=i, pc=function['pc'] * 2, registers={28: 0, 29: 9}))
    choices = json.loads(bind(root / 'build/native-referee-font-v76/choices.json'))
    models = json.loads(bind(root / 'build/native-referee-representation-audit-v74/models.json'))
    for i, (choice, model) in enumerate(zip(choices, models)):
        if choice['spi']:continue
        geom = {28: choice['x'], 29: 9, 24: choice['value'] & 255, 25: choice['value'] >> 8}
        cases.append(dict(kind='referee', key=i, pc=symbols['po_native_referee_a_0'], registers=geom,
                          referee_choice=choice, referee_model=model))
    assert len(cases) == 3671
    return cases


def clipped_referee(case, limit, symbols):
    c, m = case['referee_choice'], case['referee_model']
    skipped = sum(x - m['left'] >= limit for x, _ in m['points'])
    pc = c['value'] + skipped
    regs = dict(case['registers']);regs.update({24: pc & 255, 25: pc >> 8})
    if skipped >= 3:regs[23] = 2 * (skipped - 3)
    return (symbols[f'po_native_referee_a_{skipped}'] if skipped < 3 else symbols['po_native_referee_a_generic']), regs


def tag_inputs(mode):
    if mode == 0:return bytes(range(256)), {r: i for i, r in enumerate(FIXED)}
    if mode == 1:return bytes(256), dict.fromkeys(FIXED, 1)
    assert mode == 2
    return bytes([1]) * 256, dict.fromkeys(FIXED, 2)


def classify(values):
    a, b, c = values
    if b == 0 and c == 1:return 0, a  # Original LUT byte, never a fixed register.
    if b == 1 and c == 2 and 0 <= a < 5:return 1, tuple(FIXED)[a]
    if a == b == c:return 2, a  # Truly immediate, palette-independent DAC value.
    raise AssertionError(('unrepresented color computation', values))


def colors(mode, rng):
    if mode < 2:
        fixed = dict(FIXED)
        if mode:fixed[16] = 134
        return bytes(range(256)), fixed
    return rng.randbytes(256), {r: rng.randrange(256) for r in FIXED}


def color(role, lut, fixed):
    kind, value = role
    return lut[value] if kind == 0 else fixed[value] if kind == 1 else value


def encode_record(points):
    """Hybrid runs/literals. Global IDs1..15 are opaque, zero is a hole."""
    if not points:return b'\0'
    assert min(x for x, _ in points) == 0
    span = max(x for x, _ in points) + 1
    assert span <= 224 and all(1 <= r <= 15 for _, r in points)
    tokens = bytearray(span)
    for x, r in points:tokens[x] = r
    best = [b''] * (span + 1)
    for at in range(span - 1, -1, -1):
        options = []
        for n in range(1, min(16, span - at) + 1):
            if tokens[at] <= 12 and all(v == tokens[at] for v in tokens[at:at + n]) and not(tokens[at] == 0 and n == 16):
                options.append(bytes((tokens[at] << 4 | n - 1,)) + best[at + n])
            if n >= 2 or tokens[at] >= 13:
                values = list(tokens[at:at + n]);values += [0] * (len(values) % 2)
                options.append(bytes((0xd0 | n - 1, *(values[i] | values[i + 1] << 4 for i in range(0, len(values), 2)))) + best[at + n])
        zeros = 0
        while at + zeros < span and not tokens[at + zeros]:zeros += 1
        if zeros >= 16:options.append(bytes((15, zeros - 16)) + best[at + zeros])
        best[at] = min(options, key=lambda b: (len(b), b))
    return bytes((span,)) + best[0]
