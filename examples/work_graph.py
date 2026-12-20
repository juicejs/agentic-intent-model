"""Work links, step continuations and State move references in AIM examples."""
import re
from collections import defaultdict


WORK = {'Operation', 'Process'}
# §5. Schema refs and holds are derived, never inline links from a work node.
CORE = {
    'invokes': (WORK, WORK),
    'reads': (WORK | {'Result'}, {'Record'}),
    'mutates': (WORK, {'Record'}),
    'consults': (WORK | {'Result'}, {'Knowledge'}),
    'emits': (WORK, {'Event'}),
    'subscribes': (WORK, {'Event'}),
    'triggers': ({'Trigger'}, WORK),
    'satisfies': (WORK | {'Trigger', 'Result'}, {'Requirements'}),
    'produces': (WORK, {'Result'}),
    'needs': (WORK, {'Result'}),
}
BLOCKS = {'Role', 'Access', 'Expects', 'Ensures', 'Decides', 'Steps', 'Fires', 'Display', 'Actions'}
INVERSES = {'triggered-by', 'emitted-by', 'satisfied-by', 'produced-by', 'needed-by'}


class ViewActions:
    """Local entry paths in software. Only a known version can relax assignment rules."""
    def __init__(self, version, version_parts):
        self.version = version
        self.optional_callers = version_parts(version) in ((1, 1), (1, 1, 0))
        self.offers = {}
        self.users = defaultdict(set)
        self.other_starts = set()

    def add(self, holder, source, block, verb, target, target_kind, path, line):
        if verb == 'exposes' and source == 'View' and block == 'Actions' and target_kind in WORK:
            self.offers[holder, target] = (path, line)
        elif verb == 'accesses' and source in ('Persona', 'Organisation') and block == 'Access':
            self.users[target].add(holder)
        elif verb in ('invokes', 'triggers') and target_kind in WORK:
            self.other_starts.add(target)

    def callers(self, view, work, assigned):
        if (view, work) not in self.offers:
            return set()
        callers = self.users.get(view, set()).copy()
        # accesses may also name the intent holding the View or one of its ancestors.
        scope = view.partition('#')[0]
        while scope:
            callers.update(self.users.get(scope, ()))
            scope = scope.rpartition('.')[0]
        if not self.optional_callers or assigned or work in self.other_starts:
            callers.intersection_update(assigned)
        return callers

    def report_unchecked(self, checker):
        if self.optional_callers:
            return
        for (_, work), (path, line) in self.offers.items():
            if work not in self.other_starts:
                checker.note(path, line, f'Optional View actions require software 1.1 '
                             f'(loaded version {self.version or "unknown"}). '
                             f'View access alone does not assign {work} to the caller.')


def check_work_graph(checker, canonical_address, token, item_start, version_parts):
    """Return local Record stores and, in 8.2, the applicable States for each work node."""
    model = checker.relations
    if checker.preview_82 and 'software' in model.packages:
        checker._view_actions = ViewActions(model.package_versions['software'], version_parts)
    names = set()
    imports, requires = set(), set()
    extensions = {qualified for kind, qualified in model.package_facets.items()
                  if not model.types[kind] and qualified.partition('.')[0] not in ('software', 'systems')}
    outcomes = defaultdict(set)
    indexed = set()
    mutations, states, state_refs, steps = set(), {}, [], []
    assignments = []
    stores = set()

    def origin(kind, graph=model):
        # Only the declaring model knows what its local spelling means.
        if graph.types[kind] or kind in graph.core_facets:
            return graph.types[kind] or kind
        qualified = graph.package_facets[kind]
        package, _, declared = qualified.partition('.')
        return declared if package in ('software', 'systems') else qualified

    def performer(address):
        prefix, slash, local = address.partition('/')
        graph = model.remote[prefix].relations if slash else model
        return graph.nodes.get(local if slash else address) in graph.performer_types

    def resolve(source, raw, path, line, *, role=False, strict=False):
        addr = canonical_address(raw)
        if '/' in addr and not checker.preview_82:
            return None
        project, local = checker.model_for(addr, path, line)
        if project is None:
            return None
        prefix = addr.removesuffix(local)
        if prefix not in indexed:
            index_targets(project, prefix)
        mismatch = False
        if not prefix and addr.startswith('#'):
            if not checker.preview_82:
                target = checker.local_address(source, addr)
                return (target, origin(model.nodes[target])) if target else None
            namespace = scope = source.partition('#')[0]
            kind, _, name = addr[1:].partition(':')
            provider = False
            while scope:
                target = scope + addr
                if target in model.nodes:
                    return target, origin(model.nodes[target])
                # An import takes precedence over a parent. Never guess its target.
                if (scope, name) in imports:
                    checker.note(path, line, f'Cannot verify the deprecated Imports alias {addr} in {scope}.')
                    return None
                provider |= kind == 'Capability' and (scope, name) in requires
                mismatch |= (scope, name) in names
                scope = scope.rpartition('.')[0]
            if provider:
                checker.note(path, line, f'Cannot verify the provider binding for Requires alias {addr}.')
                return None
            local = namespace + addr
        graph = project.relations
        if local in graph.nodes:
            return addr, origin(graph.nodes[local], graph)
        if role:
            checker.err(path, line, f'UNRESOLVED_ROLE: {addr} must name an actor.')
            return None
        namespace, _, rest = local.partition('#')
        req = re.fullmatch(r'Requirements\[([^]]+)\]', rest)
        if req:
            target = project.requirement_target(namespace, req[1])
            if target:
                return prefix + target, 'Requirements'
            checker.err(path, line, f'SATISFIES_UNRESOLVED: {addr}.')
            return None
        kind, _, name = rest.partition(':')
        if graph.unloaded and kind and kind not in graph.types and not prefix and not strict:
            if graph.strict_sections:
                checker.err(path, line, f'PACKAGE_UNAVAILABLE: cannot resolve facet type {kind} in {addr}.')
            return None
        if mismatch or (prefix + namespace, name) in names:
            checker.err(path, line, f'ADDRESS_TYPE_MISMATCH: {addr}.')
        else:
            checker.err(path, line, f'DANGLING_EDGE: {addr}.')
        return None

    def legal(source, verb, target):
        if verb in INVERSES or verb in ('refs', 'holds'):
            return False
        if checker.preview_82 and verb == 'plays' and 'Agent' in (source, target):
            return source == target
        if checker.preview_82 and source == 'Trigger' and verb == 'triggers':
            return target in WORK
        if source in extensions or target in extensions:
            return True  # Nonstandard standalone facets can add their own triples.
        if verb == 'plays':
            return source in model.actors and target == source
        if source in model.actors and verb in ('invokes', 'produces'):
            return target in CORE[verb][1]
        if verb in CORE and source in CORE[verb][0] and target in CORE[verb][1]:
            return True
        if 'systems' in model.packages:
            if verb == 'invokes' and target == 'Capability' and source in WORK | {'Result'}:
                return True
            if source == 'Service' and verb in ('invokes', 'produces'):
                return target in CORE[verb][1]
        if 'software' in model.packages:
            if source == 'Software' and verb in ('invokes', 'produces'):
                return target in CORE[verb][1]
            if source == 'View' and verb in ('invokes', 'reads', 'consults', 'needs', 'satisfies'):
                return target in CORE[verb][1]
            if verb == 'exposes':
                return source == 'View' and target in WORK
            if verb == 'navigates':
                return source == target == 'View'
            if verb == 'accesses':
                return source in {'Persona', 'Organisation'} and target in {'View', 'Subject', 'Software'}
        # A local declaration alone does not describe every package's extension rules.
        return verb not in CORE and (verb in model.verbs or bool(model.unloaded))

    def index_targets(project, prefix):
        indexed.add(prefix)
        names.update((prefix + address.partition('#')[0], address.partition(':')[2])
                     for address in project.relations.nodes if '#' in address)
        for holder, _, _, block, lines in project.relations.blocks:
            if not prefix and block in ('Imports', 'Requires'):
                aliases = imports if block == 'Imports' else requires
                declaration = r'`[^`]+`' if block == 'Imports' else r'\w+'
                for _, text, fenced in lines:
                    if not fenced and (alias := re.fullmatch(rf'\s*-\s+{declaration}\s+as\s+(\w+)\s*', text)):
                        aliases.add((holder, alias[1]))
            if block == 'Decides':
                for _, text, fenced in lines:
                    if not fenced and (label := re.match(r'^\s*-\s+\*\*(.+?)\*\*', text)):
                        outcomes[prefix + holder].add(label[1])

    index_targets(checker, '')
    for holder, kind, path, block, lines in model.blocks:
        source = origin(kind)
        if block not in BLOCKS and block not in ('Summary', 'Of', 'Moves', 'Only in', 'Authz', 'Schedule', 'Ends on'):
            continue
        if checker.preview_82 and block == 'Authz' and source in WORK:
            allowed = checker._authz.setdefault(holder, set())
            for line, text in checker.structured_bullets(path, block, lines):
                role = re.match(r'`([^`]+)`', text)
                if not role:
                    checker.err(path, line, 'UNRESOLVED_ROLE: expected a backticked actor address.')
                    continue
                result = resolve(holder, role[1], path, line, role=True)
                if result and performer(result[0]):
                    allowed.add(result[0])
                elif result:
                    checker.err(path, line, f'UNRESOLVED_ROLE: {role[1]} must name an actor.')
        for line, text, fenced in lines:
            if fenced or not text.strip():
                continue
            if checker.preview_82 and block in ('Schedule', 'Ends on'):
                # Cron and recurrence prose are not Event references.
                pattern = r'\b(?:after|unless)\s+\[([^\]]+)\]' if block == 'Schedule' else r'\[([^\]]+)\]'
                for event in re.findall(pattern, text):
                    result = resolve(holder, event, path, line, strict=True)
                    if result and result[1] != 'Event':
                        checker.err(path, line, f'ADDRESS_TYPE_MISMATCH: {event} must name an Event.')
            if checker.preview_82 and block in ('Authz', 'Access') and '/' in text:
                for record in re.findall(r'cross-owner\(([^()]+/[^()]+)\)', text):
                    result = resolve(holder, record, path, line)
                    if result and result[1] != 'Record':
                        checker.err(path, line, f'ADDRESS_TYPE_MISMATCH: {record} must name a Record.')
            if block == 'Of' and source == 'State':
                match = re.search(r'`([^`]+)`', text)
                if match:
                    ns, marker, field = match[1].partition('#')
                    record = match[1].rpartition('.')[0] if '.' in field else ns
                    if not marker:  # deprecated Record:Name.field
                        record = '#' + ns.rpartition('.')[0]
                    if checker.preview_82 and '/' in ns:
                        project, _ = checker.model_for(match[1], path, line)
                        if project is None:
                            continue
                        target = project.records.get(record.partition('/')[2])
                        if not target or field.rpartition('.')[2] not in target.fields:
                            checker.err(path, line, f'UNRESOLVED_REF_FIELD: {match[1]}.')
                            continue
                    states[holder] = resolve(holder, record, path, line)
            if source == 'State' and block in ('Moves', 'Only in') and text.lstrip().startswith('- '):
                # The deprecated “→ unchanged” is an Only in rule. It requires no write.
                move = block == 'Moves' and not re.search(r'(?:→|->)\s*unchanged\s*—', text)
                if move or checker.preview_82:
                    state_refs.append((holder, path, line, move, re.findall(r'\[([^]]+)\]', text)))
            if block not in BLOCKS and block != 'Summary':
                continue
            marked = (item_start(text.partition('\n')[0], block) if checker.preview_82
                      else re.match(r'^\s*(?:-|\d+\.)\s+', text))
            text = re.sub(r'(`+).+?\1', lambda m: '\n' * m[0].count('\n'), text, flags=re.S)
            if block != 'Summary' and not marked:
                if checker.preview_82 and token.search(text):
                    checker.err(path, line, f'Expected a work link in a list item in {block}.')
                continue
            calls, waits, unresolved = [], [], False
            for link in token.finditer(text):
                edge_line = line + text.count('\n', 0, link.start())
                verb, raw = link.groups()
                if block == 'Summary' and verb != 'subscribes':
                    continue
                if verb in model.names:
                    continue  # Relations.check reports misplaced relations.
                if checker.preview_82 and source == 'Agent' and (
                        (verb == 'plays' and block != 'Role') or
                        (verb in ('invokes', 'produces') and block != 'Access')):
                    checker.err(path, edge_line, f'ILLEGAL_EDGE: an Agent cannot declare {verb} in {block}.')
                    continue
                result = resolve(holder, raw, path, edge_line)
                if verb == 'subscribes' and source not in WORK:
                    checker.err(path, edge_line, f'ILLEGAL_EDGE: only an Operation or Process can declare subscribes ({holder}).')
                    continue
                if checker._view_actions and verb == 'subscribes' and block != 'Steps':
                    # Even an unchecked external Event can be a second entry point.
                    checker._view_actions.other_starts.add(holder)
                if not result:
                    unresolved |= verb in ('invokes', 'subscribes')
                    continue
                target, target_kind = result
                if not legal(source, verb, target_kind):
                    checker.err(path, edge_line, f'ILLEGAL_EDGE: {holder} {verb} {target}.')
                    continue
                if '/' not in target:
                    checker.inbound[target].add(holder)
                if checker._view_actions and '/' not in target:
                    checker._view_actions.add(holder, source, block, verb, target, target_kind, path, edge_line)
                if verb == 'satisfies' and target_kind == 'Requirements':
                    # Preserve each declaration for review, even on different steps of the same node.
                    checker.satisfied_by.setdefault(target, []).append((holder, path, edge_line))
                elif verb in ('reads', 'mutates'):
                    stores.add(target)
                    if verb == 'mutates':
                        mutations.add((holder, target))
                elif verb == 'invokes' and target_kind in WORK:
                    calls.append(target)
                    if checker.preview_82 and performer(holder) and block == 'Access' and '/' not in target:
                        assignments.append((holder, target, path, edge_line))
                elif verb == 'subscribes':
                    waits.append(target)
            if block == 'Steps' and not unresolved and (branch := re.search(r'—\s*continues:\s*(.*)$', text, re.S)):
                steps.append((path, line, calls, waits, branch[1]))

    if checker._view_actions:
        checker._view_actions.report_unchecked(checker)
    for actor, work, path, line in assignments:
        checker._performers.setdefault(work, set()).add(actor)
        if work in checker._authz and actor not in checker._authz[work]:
            checker.note(path, line, f'{actor} invokes {work} but its Authz excludes this performer.')

    for path, line, calls, waits, labels in steps:
        allowed = ({event.rpartition(':')[2] for event in waits} if waits else
                   {label for call in calls for label in outcomes[call]})
        for label in map(str.strip, labels.split(',')):
            if waits and checker.preview_82:
                if label in waits:  # Full address, including a promoted Event's namespace.
                    continue
                matches = {event for event in waits if event.rpartition(':')[2] == label}
                if len(matches) > 1:
                    checker.err(path, line, f'continues: {label} is ambiguous. Use one of {", ".join(sorted(matches))}.')
                    continue
            if label not in allowed:
                checker.err(path, line, f'continues: {label} is not an outcome or Event of this step.')

    by_work = defaultdict(set)
    for holder, path, line, move, operations in state_refs:
        record = states.get(holder)
        rule = 'A move' if move else 'An Only in rule'
        if not operations:
            checker.err(path, line, f'{rule} in {holder} must name an Operation or Process.')
        for raw in operations:
            op = resolve(holder, raw, path, line)
            if not op:
                continue
            if op[1] not in WORK:
                checker.err(path, line, f'{rule} in {holder} names {raw}, which is no Operation or Process.')
            elif move and record and (op[0], record[0]) not in mutations:
                checker.err(path, line, f'A move in {holder} names {raw}, which does not mutate {record[0]}.')
            elif checker.preview_82:
                by_work[op[0]].add(holder)

    stores.update(record[0] for record in states.values() if record)
    if checker.preview_82:
        # A writer must also respect fields it leaves unchanged and initial states.
        by_record = defaultdict(set)
        for state, record in states.items():
            if record and record[1] == 'Record':
                by_record[record[0]].add(state)
        for work, record in mutations:
            if record in by_record:
                by_work[work].update(by_record[record])
    return stores, by_work
