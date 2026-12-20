"""Compare confirmed, explicitly shared AIM requirements and their local dependencies."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Impact:
    declaration: Optional[str]
    reusers: set[str]
    contributors: set[str]
    nodes: set[str]
    bindings: set[tuple[str, str, bool]]


def _snapshot(model, address, declaration):
    """Follow inbound work edges in one revision only, including cycles just once."""
    reusers = set(model.reusers.get(address, ()))
    contributors = {node for node, _, _ in model.satisfied_by.get(address, ())}
    nodes = reusers | contributors
    pending = list(nodes)
    while pending:
        for node in model.inbound.get(pending.pop(), ()):
            if node not in nodes:
                nodes.add(node)
                pending.append(node)
    bindings = {(node, locator, inferred) for node in nodes
                for locator, inferred in model.bindings.get(node, ())}
    return Impact(declaration, reusers, contributors, nodes, bindings)


def compare_shared(previous, current):
    """A reference keeps the original address. Never copy a declaration into the child."""
    changes = {}
    for address in sorted(previous.reusers.keys() | current.reusers.keys()):
        before = previous.confirmed_requirement(address)
        after = current.confirmed_requirement(address)
        if before != after:
            changes[address] = (_snapshot(previous, address, before), _snapshot(current, address, after))
    return changes


def _details(old, new):
    for item in sorted(old | new):
        state = ' (previous only)' if item not in new else ' (current only)' if item not in old else ''
        yield item, state


def print_impact(changes, details):
    """Group by declaration. A locator identifies a site to inspect, never a verified result."""
    print('Shared requirement impact (local model, both revisions)')
    for address, (before, after) in changes.items():
        users = before.reusers | after.reusers
        contributors = before.contributors | after.contributors
        nodes = before.nodes | after.nodes
        sites = {locator for _, locator, _ in before.bindings | after.bindings}
        print(f'  {address}')
        print('    Before  ' + (before.declaration or 'No confirmed declaration'))
        print('    After   ' + (after.declaration or 'No confirmed declaration'))
        counts = ((len(users), 'reusing intent'), (len(contributors), 'contributing node'),
                  (len(nodes - users - contributors), 'other dependent node'), (len(sites), 'bound site'))
        print('    ' + ', '.join(f'{n} {label}' + ('' if n == 1 else 's') for n, label in counts))
        unbound = after.contributors - {node for node, _, _ in after.bindings}
        if not after.contributors:
            print('    No current contribution declared.')
        elif unbound:
            print(f'    Current contributors without bindings: {len(unbound)}')
        if details:
            for label, old, new in (('Reuses', before.reusers, after.reusers),
                                    ('Contributes', before.contributors, after.contributors),
                                    ('Depends on work', before.nodes - before.reusers - before.contributors,
                                     after.nodes - after.reusers - after.contributors)):
                for node, state in _details(old, new):
                    gap = ' (unbound)' if label == 'Contributes' and node in unbound else ''
                    print(f'    {label}  {node}{state}{gap}')
            for (node, locator, inferred), state in _details(before.bindings, after.bindings):
                mark = ' (inferred)' if inferred else ''
                print(f'    Site  {node} → {locator}{mark}{state}')
    print('  Declared local links and bindings only. Realizations have not been verified.')
    if not details:
        print('  Use --details to list affected nodes and sites.')
