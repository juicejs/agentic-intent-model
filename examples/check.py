#!/usr/bin/env python3
"""Checks the AIM example models in this directory.

    python3 examples/check.py [dir ...]     check the examples (default: the seven models in §2)
    python3 examples/check.py --against OLD NEW   review shared requirements and citations (8.2)
    python3 examples/check.py --against OLD NEW --details   include affected nodes and bound sites
    python3 examples/check.py --self-test   break the examples in memory and expect each error

It reads `<aim_root>/**/*.aim` of an example and checks Record and Record-origin facet Schemas
(types, `key`, `rough`, `unit`), stated rows, `### Period`, `### Replaces`,
`### Complete`, a requirement's strength, precedence and source, and every Entries file with
its values, texts, typed links, origin trailers, files and fingerprints. It also checks explicit
relations, facet section names in 8.1 and 8.2, local package declarations and selected work links
(local endpoints, step continuations and State moves).
Reviewers judge which row the Process identifies when several could apply.
It does not establish full AIM conformance.
Checker.satisfied_by lists contribution sites for review, without judging fulfillment.
In 8.2 the offline checker resolves declared local models for supported references.
It always reports unchecked external targets (MODEL_UNVERIFIABLE) and any use of
package fallback (PACKAGE_FALLBACK). It does not award Level 2.
The checker supports 8.1 and the 8.2 preview. It reports unsupported version declarations.
Declaring 8.2 previews field type, reference target, Record key, period, modelref and Trigger rules.
Literal references are checked against known typed values. Incomplete stated rows can
leave a match undecided until the missing values are supplied.
For direct requirement reuse it checks ancestry and confirmation status. Review judges applicability.
specification_for_edit() demonstrates version selection before editing. These read-only
example checks use the project declaration and never fetch a specification.
Checker.state_context() returns the applicable local State addresses visible to a reader.
Checker.eligible_performers() previews assignments and Authz in 8.2, plus optional
View actions with software 1.1. An older or unknown package cannot add callers.
For a staged promotion, follow_modelrefs() updates typed entry links in memory.
Python 3, standard library only.
"""
import hashlib
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from difflib import get_close_matches
from typing import NamedTuple
from urllib.parse import unquote

if __package__:
    from .aim_frontmatter import FrontmatterError, frontmatter, frontmatter_scalar
    from .requirement_impact import compare_shared, print_impact
    from .work_graph import BLOCKS, check_work_graph
else:
    from aim_frontmatter import FrontmatterError, frontmatter, frontmatter_scalar
    from requirement_impact import compare_shared, print_impact
    from work_graph import BLOCKS, check_work_graph

ID = r'[A-Za-z0-9][A-Za-z0-9_-]*'
NAME = r'[A-Za-z][A-Za-z0-9_]*'
INTENT = r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*'
MODEL = r'(?:[a-z][a-z0-9-]*/)?'
RECORD = INTENT + '#' + NAME + ':' + NAME  # a Record or a package facet with Record origin
ROW_ADDRESS = re.compile(r'(' + MODEL + r'(?:' + RECORD + '|' + INTENT + r'))\[(.+)\]')
REQ_ADDRESS = re.compile(r'(' + INTENT + r')#Requirements\[(.+)\]')
FACET_ADDRESS = re.compile(r'(' + INTENT + r')#(' + NAME + r'):(' + NAME + r')')
LINK = re.compile(r'\[(.*)\]\(aim:([^)]+)\)')
TRAILER = re.compile(r'(?:^|[ \t])— from(?=:|[ \t]*\[)')
AT = re.compile(r'\s+at\s+(#' + ID + r'|"(?:[^"\\]|\\.)*"|page \d+|\d{1,2}:\d{2}(?::\d{2})?)')
PROPOSED = re.compile(r'proposed(?: by (\S(?:.*\S)?), (\d{4}-\d{2}-\d{2}))?')
REQUIREMENT_HISTORY = re.compile(r'(?:(\S(?:.*?\S)?), (\d{4}-\d{2}-\d{2}), )?' + PROPOSED.pattern)
BARE = re.compile(r'[A-Za-z0-9._-]+')
NUMBER = re.compile(r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?')
DATETIME = re.compile(r'(\d{4}-\d\d-\d\dT\d\d:\d\d)(?::(\d\d)(\.\d+)?)?(Z|[+-]\d\d:\d\d)')
ROUGH = re.compile(r'(?:\d{4}-\d\d-\d\d|\d{4}-\d\d|\d{4}|\d{1,3}X{1,3})[~?]?')
DURATION = re.compile(r'(\d+) (minutes|hours|days|business-days|weeks|months|years)')
POSITION = re.compile(r'(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)')
FINGERPRINT = re.compile(r'([a-z0-9]+):([0-9a-f]+)')
SCALARS = {'string', 'number', 'integer', 'decimal', 'boolean', 'date', 'datetime', 'email', 'url',
           'phone', 'file', 'duration', 'position'}
SCALAR_ALIASES = {'int': 'integer', 'float': 'decimal', 'bool': 'boolean', 'text': 'string', 'uuid': 'string'}
LEGACY_FACETS = {'Flow': 'Process', 'Contract': 'Operation', 'Output': 'Result', 'Schema': 'Record'}
EXAMPLES = ['diary', 'board', 'scheduling', 'claims', 'incidents', 'legal', 'nasa']


class Instant(NamedTuple):
    """Compare offset-aware whole seconds first, then the exact decimal fraction."""
    second: datetime
    fraction: Decimal


class Field:
    def __init__(self, name, line):
        self.name, self.line = name, line
        self.kind = 'scalar'      # scalar, enum, ref, reflist, modelref, fingerprint, other
        self.scalar = 'string'
        self.values = []          # enum values
        self.target = None        # (Record address, field) of a ref or a reference list
        self.reference = None     # written field or Record reference, including any model prefix
        self.target_field = None  # resolved type used to parse literal references
        self.arg = None           # modelref type, or the file field a fingerprint names
        self.mods = set()
        self.min = self.max = self.default = None
        self.units = []

    def value_field(self):
        """Follow references to the field that supplies the type, stopping at an unresolved target."""
        field, seen = self, set()
        while field.kind == 'ref' and field.target_field is not None:
            if field in seen:
                raise ValueError('A reference cycle has no underlying scalar type.')
            seen.add(field)
            field = field.target_field
        return field

    def source_value(self, value):
        """Retain the type and selected unit of a parsed value, excluding bounds and unused choices."""
        field = self.value_field()
        unit = None
        if field.kind == 'scalar' and field.scalar in ('integer', 'number', 'decimal'):
            if len(field.units) == 1:
                unit = field.units[0]
            elif field.units:
                value, unit = value
        return (field.kind, field.scalar if field.kind == 'scalar' else field.arg, unit, value)


class Record:
    def __init__(self, intent, kind, name, path, line):
        self.intent, self.name, self.path, self.line = intent, name, path, line
        self.address = f'{intent}#{kind}:{name}' if name else intent
        self.fields = {}
        self.key = None
        self.rows = {}            # typed key -> Row, stated rows and entries alike
        self.stated = False       # has a ### Rows block
        self.entries = False      # has a list or appears in a document
        self.list_path = None
        self.period = None        # (start, end, one at a time, per field)
        self.replaces = None
        self.immutable = set()

    @property
    def list_filename(self):
        prefix = f'{self.intent}.{self.name}' if self.name else self.intent
        return f'{prefix}.entries.aim'


class Row:
    def __init__(self, record, key, keytext, path, line, entry):
        self.record, self.key, self.keytext, self.path, self.line, self.entry = record, key, keytext, path, line, entry
        self.address = f'{record.address}[{keytext}]'
        self.values = {}          # field -> (value, line, origin)
        self.links = []           # dicts: field, address, line, origin, at, model
        self.list_origins = {}    # A list bullet has its own mark even when the list is empty.
        self.references = defaultdict(list)  # field -> resolved Rows, from either literals or links
        self.texts = {}           # field -> [(language, text, line, origin)]
        self.origin = None
        self.words = ''

    def literal_value(self, name):
        """Only the first Text block is the field value. Later blocks are translations."""
        if name in self.texts:
            _, lines, line, origin = self.texts[name][0]
            return ('\n'.join(lines).strip('\n'), line, origin)
        return self.values.get(name)


def tokens(text):
    """Split a schema line's right side on spaces outside brackets and quotes."""
    out, depth, quote, cur = [], 0, False, ''
    for ch in text:
        if ch == '"':
            quote = not quote
        if not quote:
            depth += ch == '('
            depth -= ch == ')'
        if ch in ' \t' and not depth and not quote:
            if cur:
                out.append(cur)
            cur = ''
        else:
            cur += ch
    return out + ([cur] if cur else [])


def call(token, word):
    return token[len(word) + 1:-1] if token.startswith(word + '(') and token.endswith(')') else None


def schema_targets(token):
    """Walk a type, keeping bare list items for Record lookup before rejecting unknown types."""
    if (target := call(token, 'ref')) is not None:
        yield 'ref', target
    elif (target := call(token, 'part')) is not None:
        yield 'part', target
    elif (inner := call(token, 'list')) is not None:
        inner = inner.strip()
        if '(' in inner:
            yield from schema_targets(inner)
        elif inner not in SCALARS and inner not in SCALAR_ALIASES:
            yield 'list', inner
    elif (inner := call(token, 'map')) is not None:
        # A two-argument map always starts with a ref key.
        pair = re.fullmatch(r'\s*ref\(([^()]*)\)\s*,\s*(.+)', inner)
        if pair:
            yield 'ref', pair[1]
            inner = pair[2]
        yield from schema_targets(inner.strip())
    elif (token not in SCALARS and token not in SCALAR_ALIASES and
          all(call(token, name) is None for name in ('enum', 'modelref', 'fingerprint'))):
        yield 'unknown', token


class SectionBlocks(dict):
    """Keep heading locations even for empty sub-blocks."""
    def __init__(self):
        super().__init__()
        self.headings = {}


ITEM_BLOCKS = BLOCKS | {'Requirements', 'Authz', 'Relations', 'Bindings', 'Moves', 'Only in', 'Schedule', 'Ends on',
                        'Period', 'Replaces', 'Complete', 'Immutable'}
STEP_START = re.compile(r' {0,3}[0-9]{1,9}\.(?:[ \t]+|$)')


def markdown_heading(line):
    """Read an ATX heading outside fences, leaving hashes inside addresses intact."""
    match = re.fullmatch(r' {0,3}(#{1,6})(?=[ \t]|$)(.*)', line)
    if not match:
        return 0, ''
    title = re.sub(r'[ \t]+#+[ \t]*$', '', match[2]).strip(' \t')
    return len(match[1]), re.sub(r'^(\S+:)[ \t]+', r'\1 ', title)


def fence_start(line):
    match = re.match(r' {0,3}(`{3,}|~{3,})', line)
    if match and (match[1][0] != '`' or '`' not in line[match.end():]):
        return match[1]


def fence_end(line, marker):
    return bool(re.fullmatch(r' {0,3}' + marker + marker[0] + r'*[ \t]*', line))


def markdown_bullet(line):
    """Return marker and content columns plus the body of an AIM dash bullet, including nested bullets."""
    match = re.match(r'([ \t]*)-(?:[ \t]+|$)', line)
    if match:
        indent = len(match[1].expandtabs(4))
        column = len(match[0].expandtabs(4))
        body = line[match.end():]
        # Five or more columns of padding introduce indented code, not a structured value.
        if not body or column <= indent + 5:
            return indent, column if body else indent + 2, body


def item_start(text, block):
    """Return the content column and a canonical marker, or None for a non-item."""
    bullet = markdown_bullet(text)
    if bullet and bullet[0] <= 3:
        return bullet[1], '- ' + bullet[2]
    if block == 'Steps' and (marker := STEP_START.match(text)):
        return len(marker[0].expandtabs(4)), text


def logical_items(lines, block):
    """Keep Markdown continuations with their bullet. A fence or new item ends it."""
    i = 0
    while i < len(lines):
        no, text, fenced = lines[i]
        i += 1
        if fenced or not (item := item_start(text, block)):
            yield no, text, fenced
            continue
        indent, text = item
        parts = [text.rstrip()]
        while i < len(lines):
            at, more, code = lines[i]
            if code or at != no + len(parts):
                break
            if not more.strip():
                # A further paragraph must be indented under this list item.
                parts.append('')
                i += 1
                continue
            # Only Steps has numbered items. A wrapped deadline can itself end in "5.".
            nested = more.expandtabs(4).startswith(' ' * indent)
            if not nested and (not parts[-1] or block == 'Steps' and STEP_START.match(more)):
                break
            if re.match(r'^[ \t]*(?:#{1,6}(?:[ \t]|$)|[-*+](?:[ \t]|$)|>)', more):
                break
            parts.append(more.strip())
            i += 1
        # Work links retain their physical source line for diagnostics.
        text = '\n'.join(parts).rstrip() if block in BLOCKS else ' '.join(filter(None, parts))
        yield no, text, fenced


def sections(lines, start, *, join_items=False):
    """-> [(h2 title, h2 line, {h3 title or None: [(line number, line, in fence)]})]"""
    out, fence = [], None
    cur = None
    h3 = None
    for i in range(start, len(lines)):
        line, no = lines[i], i + 1
        if fence:
            if fence_end(line, fence):
                fence = None
            elif cur:
                cur[2].setdefault(h3, []).append((no, line, True))
            continue
        if fence := fence_start(line):
            continue
        level, title = markdown_heading(line)
        if level == 2:
            cur, h3 = (title, no, SectionBlocks()), None
            out.append(cur)
        elif level == 3 and cur:
            h3 = title
            cur[2].headings[h3] = no
            cur[2].setdefault(h3, [])
        elif cur:
            cur[2].setdefault(h3, []).append((no, line, False))
    if join_items:
        for title, _, blocks in out:
            for heading, lines in blocks.items():
                block = heading or title
                if block in ITEM_BLOCKS:
                    blocks[heading] = list(logical_items(lines, block))
    return out


def parse_date(text):
    return date.fromisoformat(text)


# Relations use the same parsed headings and source trailers as the existing example checks.
OPERATION_BLOCKS = {'Input', 'Authz', 'Expects', 'Ensures', 'Returns', 'Decides', 'Criteria'}
CORE_BLOCKS = {
    'Subject': set(),
    'Record': {'Schema', 'Constraints', 'Immutable', 'Rows', 'Period', 'Replaces', 'Complete'},
    'Operation': OPERATION_BLOCKS,
    'Process': OPERATION_BLOCKS | {'Steps', 'Ends on', 'On Error'},
    'Persona': {'Role', 'Access'},
    'Organisation': {'Role', 'Access'},
    'Agent': {'Role', 'Access'},
    'Event': {'Payload'},
    'Trigger': {'Kind', 'Schedule', 'Fires', 'Ends'},
    'State': {'Of', 'States', 'Moves', 'Only in'},
    'Knowledge': {'Source'},
    'Result': {'Input', 'Contains', 'Constraints', 'Format', 'Ensures', 'Layout'},
}
COMMON_BLOCKS = {'Label', 'Summary', 'Relations', 'Bindings'}
ACTORS = {'Persona', 'Organisation'}
INTENT_SECTIONS = {'Summary', 'Requirements', 'Tests', 'Children', 'Dependencies', 'Bindings', 'Relations',
                   'Subintents', 'Subcomponents'}  # last two are deprecated spellings of Children
CORE_RELATIONS = {
    'responsible-for': (ACTORS, 'Result'),
    'acts-for': (ACTORS, ACTORS),
    'member-of': (ACTORS, {'Organisation'}),
    'about': ({'Knowledge', 'Result', 'Record'}, None),
    'same-as': ('Persona', 'Persona'),
    'related-to': (None, None),
}
CORE_INVERSES = dict(zip(CORE_RELATIONS, ('answered for by', 'represented by', 'has member',
                                         'described in', 'same as', 'related to')))
WORK_NAMES = set('invokes reads mutates consults emits subscribes plays triggers refs holds satisfies '
                 'produces needs triggered-by emitted-by satisfied-by produced-by needed-by'.split())
RELATION_NAME = r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*'
RELATION_ADDRESS = re.compile(MODEL + INTENT + rf'(?:#{NAME}:{NAME})?')
RELATION_TOKEN = re.compile(r'\[(' + RELATION_NAME + r')\]\(aim:([^()\s]+)\)')
CATALOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'packages')


def kebab(name):
    return re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '-', name).lower()


def canonical_address(address):
    head, _, tail = address.partition('#')
    kind, colon, name = tail.partition(':')
    if colon and kind in LEGACY_FACETS:
        return f'{head}#{LEGACY_FACETS[kind]}:{name}'
    return address


def version_parts(version):
    """Compare the original version components without turning 8.10 into 8.1."""
    if not re.fullmatch(r'[0-9]+\.[0-9]+(?:\.[0-9]+)?', version):
        return ()
    try:
        return tuple(int(part) for part in version.split('.'))
    except ValueError:
        return ()  # Beyond the interpreter's integer conversion limit.


def model_config(base, text=None):
    """Read project and package declarations with the same reader used for model files."""
    if text is None:
        path = os.path.join(base, 'AGENTS.md')
        try:
            with open(path, encoding='utf-8') as handle:
                text = handle.read()
        except FileNotFoundError:
            return {}
        except (OSError, UnicodeError) as error:
            raise FrontmatterError(1, f'cannot read AGENTS.md ({error})') from error
    meta, _, _ = frontmatter(text)
    result = {}
    for key, (value, line) in (meta or {}).items():
        if key in ('aim_version', 'aim_root', 'spec'):
            if not isinstance(value, str) or (key != 'aim_version' and not value) or '\n' in value:
                raise FrontmatterError(line, f'{key!r} requires a single scalar')
            result[key] = value
        elif key in ('packages', 'includes', 'models', 'aliases', 'origins'):
            packages = key in ('packages', 'includes')
            if packages and isinstance(value, list):
                if not all(isinstance(item, str) for item in value):
                    raise FrontmatterError(line, f'expected package names in {key!r}')
                if len(set(value)) != len(value):
                    raise FrontmatterError(line, f'duplicate package in {key!r}')
                value = dict.fromkeys(value, '')
            if not isinstance(value, dict):
                raise FrontmatterError(line, f'expected a mapping for {key!r}')
            for name, source in value.items():
                if not isinstance(source, str) or '\n' in source or (not packages and not source):
                    raise FrontmatterError(line, f'expected a scalar for {key}.{name}')
                if packages and not re.fullmatch(RELATION_NAME, name):
                    raise FrontmatterError(line, f'invalid package name {name!r}')
                if key in ('aliases', 'origins') and not re.fullmatch(f'{NAME}|{RELATION_NAME}', name):
                    raise FrontmatterError(line, f'invalid declaration name {name!r} in {key!r}')
                if key == 'aliases' and not re.fullmatch(rf'{RELATION_NAME}\.(?:{NAME}|{RELATION_NAME})', source):
                    raise FrontmatterError(line, f'expected a package-qualified name for aliases.{name}')
            if key == 'aliases' and len(set(value.values())) != len(value):
                raise FrontmatterError(line, 'more than one alias for the same package declaration')
            result[key] = value
    return result


def specification_for_edit(base, *, fetch=None):
    """8.2 bootstrap. The caller can supply fetch(spec_url, declared_version) for published text."""
    config = model_config(base)
    declared = config.get('aim_version', '')
    wanted = version_parts(declared)
    if not wanted:
        raise ValueError('Pause model edits: missing or invalid aim_version in AGENTS.md.')
    cache = os.path.join(base, config.get('aim_root', './aim'), 'specs', 'spec.md')
    found = []
    for location in ('cache', 'published'):
        try:
            if location == 'cache':
                with open(cache, encoding='utf-8-sig') as source:
                    text = source.read()
            else:
                text = fetch(config['spec'], declared) if fetch and config.get('spec') else None
        except (OSError, UnicodeError):
            text = None
        if not text:
            found.append(f'{location} unavailable')
            continue
        title = text.partition('\n')[0].strip()
        match = re.fullmatch(r'# .+ \(AIM\) v([0-9.]+)( \(working draft\))?', title)
        if match and not match[2] and version_parts(match[1]) == wanted:
            return text
        found.append(f"{location} {match[1]}{match[2] or ''}" if match else f'{location} version unknown')
    raise ValueError(f'Pause model edits: project declares AIM {declared}, found {", ".join(found)}.')


def package_sources(checker):
    """Resolve local paths from the declaring file. Bare names and URLs use the project cache."""
    from graphlib import CycleError, TopologicalSorter

    base, files = checker.base, checker.files
    declared = checker.config.get('packages', {})
    aim_root = checker.config.get('aim_root', 'aim')

    def requests(path, packages):
        for name, source in packages.items():
            if source and '://' not in source:
                source = os.path.relpath(os.path.join(base, os.path.dirname(path), source), base)
            yield name, source

    def read(name, source, errors):
        if source and '://' not in source:
            candidates = [source]
        else:
            candidates = [os.path.normpath(os.path.join(aim_root, 'specs', 'packages', f'{name}.aim'))]
            if not source or source == f'https://intentmodel.org/packages/{name}.aim':
                candidates.append(os.path.relpath(os.path.join(CATALOG, f'{name}.aim'), base))
        for path in candidates:
            text = files.get(path)
            candidate = os.path.abspath(os.path.join(base, path))
            if text is None and not os.path.isfile(candidate):
                continue
            try:
                if text is None:
                    with open(candidate, encoding='utf-8') as handle:
                        text = handle.read()
                meta, lines, start = frontmatter(text)
                includes = model_config(base, text).get('includes', {})
            except (OSError, UnicodeError) as error:
                errors.append((path, 1, f'Cannot read package {name}: {error}'))
                return
            except FrontmatterError as error:
                errors.append((path, error.line, str(error)))
                return
            if not meta or meta.get('kind', ('',))[0] != 'package' or meta.get('aim', ('',))[0] != name:
                errors.append((path, 1, f'Expected a package header for {name}.'))
                return
            location = path, meta.get('includes', ('', 1))[1]
            return list(sections(lines, start)), meta.get('version', ('',))[0], dict(requests(path, includes)), location

    # A later include can supply the path for a name already read from the cache.
    # Revisit the roots in that case, dropping obsolete dependencies and diagnostics.
    preferred, seen, cyclic = {}, set(), set()
    while True:
        pending = list(requests('AGENTS.md', declared))
        sources, selected, dependencies, locations = defaultdict(set), {}, {}, {}
        available, versions, errors = {}, {}, []
        while pending:
            name, source = pending.pop()
            if source:
                sources[name].add(source)
            if name in selected:
                continue
            selected[name] = preferred.get(name, source)
            if name in cyclic or selected[name] is None:  # Conflicting paths cannot authorize either version.
                continue
            package = read(name, selected[name], errors)
            if package:
                available[name], versions[name], dependencies[name], locations[name] = package
                pending.extend(dependencies[name].items())

        preferred = {}
        for name in selected:
            choices = sources[name]
            if len(choices) > 1:
                preferred[name] = None
                errors.append(('AGENTS.md', 1, f'Conflicting sources for package {name}: {", ".join(sorted(choices))}.'))
            else:
                preferred[name] = next(iter(choices), '')
        if selected == preferred:
            try:
                TopologicalSorter(dependencies).prepare()
            except CycleError as error:
                cycle = error.args[1][::-1]  # Report in includes order, from package to dependency.
                checker.err(*locations[cycle[0]], 'PACKAGE_CYCLE: ' + ' -> '.join(cycle) + '.')
                cyclic.update(cycle)
                seen.clear()
                continue  # Keep independent roots. Drop packages reached only through this cycle.
            for error in errors:
                checker.err(*error)
            return available, versions, cyclic | (selected.keys() - available.keys())
        state = frozenset(preferred.items())
        if state in seen:
            checker.err('AGENTS.md', 1, 'PACKAGE_CYCLE: Cannot resolve conflicting package sources through cyclic includes.')
            return {}, {}, cyclic | set(selected)
        seen.add(state)


def block_text(blocks, name):
    parts = []
    for _, text, fenced in blocks.get(name, []):
        if not fenced and text.strip():
            bullet = markdown_bullet(text)
            parts.append(('- ' + bullet[2] if bullet and bullet[0] <= 3 else text).strip())
    return '\n'.join(parts)


class Relations:
    def __init__(self, checker, parsed):
        self.checker = checker
        self.config = checker.config
        self.packages, self.package_versions, self.unloaded = package_sources(checker)
        self.strict_sections = version_parts(self.config.get('aim_version', ''))[:2] in ((8, 1), (8, 2))
        self.core_facets = set(CORE_BLOCKS)
        if not checker.preview_82:
            self.core_facets.remove('Agent')
        self.actors = ACTORS | {'Agent'} if checker.preview_82 else ACTORS
        self.core_relations = dict(CORE_RELATIONS)
        if checker.preview_82:
            self.core_relations['acts-for'] = (self.actors, ACTORS)
        self.types = dict.fromkeys(self.core_facets)
        self.package_facets = {}  # local spelling -> package-qualified declaration
        self.file_kinds = {'entries', 'binding', 'package'}
        self.verbs = set(WORK_NAMES)
        self.names = dict(self.core_relations)
        self.statements, self.confirmed = {}, set()
        self.inferred = {path for path, meta, _, _ in parsed if meta.get('provenance', ('',))[0] == 'inferred'}
        self.remote = {}
        self.remote_issues = {}
        collisions = set()
        package_performers = set()
        self.aliases = {qualified: name for name, qualified in self.config.get('aliases', {}).items()}
        # A local alias reserves the name even when its package is offline.
        # Never reinterpret a project role as a newly introduced Core actor.
        for name, qualified in self.config.get('aliases', {}).items():
            if name in self.core_facets or name in LEGACY_FACETS:
                collisions.add(name)
                checker.err('AGENTS.md', 1, f'PACKAGE_FACET_COLLISION: alias {name} for {qualified} conflicts with Core.')
        for package, declarations in self.packages.items():
            for title, line, blocks in declarations:
                if title == 'File Kinds':
                    self.file_kinds.update(re.findall(r'^- `([a-z][a-z0-9-]*)`', block_text(blocks, None), re.M))
                if title.startswith('Facet: '):
                    name = self.aliases.get(f'{package}.{title[7:]}', title[7:])
                    if name in collisions:
                        continue
                    if name in self.types or name in LEGACY_FACETS:
                        collisions.add(name)
                        checker.err(f'packages/{package}.aim', line, f'PACKAGE_FACET_COLLISION: {name}.')
                        continue
                    self.types[name] = block_text(blocks, 'Origin').strip('- `') or None
                    self.package_facets[name] = f'{package}.{title[7:]}'
                    if (package, title[7:]) in (('systems', 'Service'), ('software', 'Software')):
                        package_performers.add(name)
                if title.startswith('Verb: '):
                    self.verbs.add(title[6:])
                    inverse = block_text(blocks, 'Inverse')
                    if inverse:
                        self.verbs.add(inverse.strip('- `'))
        self.fallback = {}
        if self.unloaded:
            for name, origin in self.config.get('origins', {}).items():
                if name in self.core_facets and name not in collisions:
                    collisions.add(name)
                    checker.err('AGENTS.md', 1, f'PACKAGE_FACET_COLLISION: cached {name} conflicts with Core.')
                elif origin in self.core_facets and name not in self.types:
                    self.fallback[name] = origin
        self.types.update(self.fallback)
        # Performing work does not grant a package actor Core plays or acts-for edges.
        self.performer_types = (package_performers | {name for name, origin in self.types.items()
                                                     if (origin or name) in self.actors}) - collisions
        self.allowed_blocks = self.section_names()
        self.by_nature = {kebab(kind): kind for kind in self.types}
        self.by_nature.update({kebab(old): kind for old, kind in LEGACY_FACETS.items()})
        # Index declarations before reading any Schema, including forward references.
        self.record_names = {}
        self.blocks = list(self.model_blocks(parsed))
        self.nodes = {holder: kind for holder, kind, _, _, _ in self.blocks}

    def endpoint_matches(self, actual, allowed, provider=None):
        """Check a provider's declaration against types named in this model."""
        if allowed is None:
            return True
        provider = provider or self
        origin = provider.types.get(actual)
        core = actual if actual in provider.core_facets else origin
        # A string is one excluded Core origin. This admits standalone extension types.
        if isinstance(allowed, str):
            return core != allowed
        if core in self.core_facets and core in allowed:
            return True
        if provider is self:
            return actual in allowed
        # A package restriction is narrower than its Core origin. Local aliases
        # can differ across projects or name entirely different declarations.
        declared = provider.package_facets.get(actual)
        return declared is not None and any(self.package_facets.get(kind) == declared
                                            and self.types[kind] == origin for kind in allowed)

    def read_packages(self):
        reserved = self.verbs | CORE_RELATIONS.keys() | {'relation', 'relations'}
        for package, blocks in self.packages.items():
            local_types = self.core_facets | {title[7:] for title, _, _ in blocks if title.startswith('Facet: ')}
            for title, line, properties in blocks:
                if not title.startswith('Relation: '):
                    continue
                path = f'packages/{package}.aim'
                declared = title[10:]
                name = kebab(self.aliases.get(f'{package}.{declared}', declared))
                origin = re.fullmatch(r'- `(' + RELATION_NAME + r')`( reversed)?', block_text(properties, 'Origin'))
                endpoints = []
                for heading in ('From', 'To'):
                    words = block_text(properties, heading)
                    valid = re.fullmatch(r'- `'+ NAME + r'`(?:\s*\|\s*`' + NAME + r'`)*', words)
                    endpoints.append(set(re.findall(r'`(' + NAME + r')`', words)) if valid else set())
                if (not re.fullmatch(r'[A-Z][A-Za-z0-9]*', declared) or kebab(declared) in reserved
                        or name in reserved or not re.fullmatch(RELATION_NAME, name) or not origin or origin[1] not in CORE_RELATIONS
                        or not block_text(properties, 'Summary') or any(not types or not types <= local_types for types in endpoints)):
                    self.checker.err(path, line, f'RELATION_DECLARATION_INVALID: {title}.')
                    continue
                endpoints = [{self.aliases.get(f'{package}.{t}', t) for t in types} for types in endpoints]
                core = self.core_relations[origin[1]]
                if origin[2]:
                    core = core[::-1]
                if any(not self.endpoint_matches(t, limit) for types, limit in zip(endpoints, core) for t in types):
                    self.checker.err(path, line, f'RELATION_ORIGIN_WIDENED: {title}.')
                elif name in self.names:
                    self.checker.err(path, line, f'PACKAGE_RELATION_COLLISION: {name}.')
                else:
                    self.names[name] = tuple(endpoints)

    def section_names(self):
        """Combine §4's Core grammar with the loaded packages, including transitive includes."""
        additions = defaultdict(set)
        self.added_schemas = set()
        self.envelope_blocks = defaultdict(set)
        self.envelope_blocks['Dependencies'].add('Imports')  # deprecated, still readable
        for package, declarations in self.packages.items():
            for title, _, blocks in declarations:
                if title.startswith('Facet: '):
                    name = self.aliases.get(f'{package}.{title[7:]}', title[7:])
                    for line in block_text(blocks, 'Adds').splitlines():
                        if match := re.match(r'- `([^`]+)` \((?:required|optional),\s*(\w+)?', line):
                            additions[name].add(match[1])
                            if match[2] == 'schema':
                                self.added_schemas.add((name, match[1]))
                elif title == 'Core Extensions':
                    for line in block_text(blocks, None).splitlines():
                        match = re.match(r'- `(\w+)`(?: \(`## ([^`]+)`\))? — adds `### ([^`]+)`', line)
                        if match and match[1] == 'Intent' and match[2]:
                            self.envelope_blocks[match[2]].add(match[3])
                        elif match:
                            additions[match[1]].add(match[3])
        allowed = {}
        for name, origin in self.types.items():
            base = origin or name
            core = CORE_BLOCKS[base] if base in self.core_facets else set()
            allowed[name] = COMMON_BLOCKS | core | additions[base] | additions[name]
        return allowed

    def valid_section(self, holder, kind, title, allowed, path, line):
        if not self.strict_sections or title in allowed:
            return True
        if kind in self.fallback:
            self.checker.note(path, line, f'PACKAGE_FALLBACK: cannot check {title} on {holder} without its package.')
        else:
            matches = get_close_matches(title, sorted(allowed), n=1, cutoff=0.75)
            hint = f' Did you mean {matches[0]}?' if matches else ''
            self.checker.err(path, line, f'NATURE_SECTION_INVALID: {holder} cannot have {title}.{hint}')
        return False

    def model_blocks(self, parsed):
        declarations = {}
        unknown = 'PACKAGE_UNAVAILABLE' if self.unloaded else 'UNKNOWN_FACET_TYPE'
        for path, meta, lines, start in parsed:
            namespace, kind = meta['aim'][0], meta['kind'][0]
            nature, nature_line = meta.get('nature', ('', 0))
            if 'Agent' not in self.types and (kind == 'agent' or nature == 'agent'):
                self.checker.err(path, nature_line or meta['kind'][1], f'{unknown}: Agent requires AIM 8.2 or a package.')
                continue
            if kind != 'intent' and kind not in self.by_nature:
                if self.strict_sections and kind not in self.file_kinds:
                    self.checker.err(path, meta['kind'][1], f'{unknown}: cannot resolve file kind {kind}.')
                continue
            holder_type = self.by_nature.get(nature)
            if self.strict_sections and kind == 'intent' and nature and not holder_type:
                self.checker.err(path, nature_line, f'{unknown}: cannot resolve nature {nature}.')
            if holder_type and kind == 'intent':
                if holder_type in self.fallback:
                    self.checker.note(path, nature_line, f'PACKAGE_FALLBACK: {holder_type} as {self.fallback[holder_type]}.')
                yield namespace, holder_type, path, None, []
            for title, line, blocks in sections(lines, start, join_items=self.checker.preview_82):
                facet = re.fullmatch(f'({NAME}): ({NAME})', title)
                if facet and facet[1] == 'Agent' and 'Agent' not in self.types:
                    self.checker.err(path, line, f'{unknown}: Agent requires AIM 8.2 or a package.')
                    continue
                if facet and (facet[1] in self.types or facet[1] in LEGACY_FACETS):
                    facet_type = LEGACY_FACETS.get(facet[1], facet[1])
                    if facet_type in self.fallback:
                        self.checker.note(path, line, f'PACKAGE_FALLBACK: {facet_type} as {self.fallback[facet_type]}.')
                    holder = f'{namespace}#{facet_type}:{facet[2]}'
                    key = (namespace, self.types[facet_type] or facet_type, facet[2])
                    if key in declarations:
                        self.checker.err(path, line, f'{holder} duplicates {declarations[key]} under the same origin.')
                    declarations[key] = holder
                    if self.endpoint_matches(facet_type, {'Record'}):
                        self.record_names[f'{namespace}#{facet[2]}'] = holder
                    yield holder, facet_type, path, None, []
                    for block, content in blocks.items():
                        if block and not self.valid_section(holder, facet_type, block, self.allowed_blocks[facet_type],
                                                            path, blocks.headings[block]):
                            continue
                        yield holder, facet_type, path, block, content
                elif facet and self.strict_sections:
                    self.checker.err(path, line, f'{unknown}: cannot resolve facet type {facet[1]}.')
                elif holder_type and kind == 'intent':
                    allowed = INTENT_SECTIONS | (self.allowed_blocks[holder_type] - {'Label'})
                    if not self.valid_section(namespace, holder_type, title, allowed, path, line):
                        continue
                    if title == 'Authz' and not blocks:
                        yield namespace, holder_type, path, title, []
                    for block, content in blocks.items():
                        if block and not self.valid_section(namespace, None, block, self.envelope_blocks[title],
                                                            path, blocks.headings[block]):
                            continue
                        yield namespace, holder_type, path, block or title, content

    def relation_type(self, name, path, line):
        if name in self.names:
            return self.names[name]
        if not self.unloaded:
            self.checker.err(path, line, f'UNKNOWN_RELATION: {name}.')
            return None
        origins = self.config.get('origins', {})
        origin = origins.get(name, origins.get(self.pascal(name), '')).split()
        if origin and origin[0] in CORE_RELATIONS:
            core = origin[0]
            reverse = origin[1:] == ['reversed']
            reading = CORE_INVERSES[core] if reverse else core.replace('-', ' ')
            self.checker.note(path, line, f'PACKAGE_FALLBACK: {reading} — {name}.')
            return self.core_relations[core][::-1] if reverse else self.core_relations[core]
        self.checker.note(path, line, f'PACKAGE_FALLBACK: related to — {name}.')
        return CORE_RELATIONS['related-to']

    @staticmethod
    def pascal(name):
        return ''.join(word.capitalize() for word in name.split('-'))

    def resolve_target(self, target, path, line, record_reference):
        if '/' in target and target.partition('/')[0] not in self.config.get('models', {}):
            return target, None, None
        other, address = self.checker.model_for(target, path, line)
        if other is None:
            return target, None, ''  # Keep the declared relation while its target is unavailable.
        if record_reference:
            # Only the provider can expand a schema shorthand to its declared facet.
            prefix = target.removesuffix(address)
            address = other.relations.record_address(address)
            target = prefix + address
        return target, other.relations, other.relations.nodes.get(address)

    def add(self, holder, holder_type, name, target, words, origin, path, line, record_reference=False):
        target = canonical_address(target)
        endpoints = self.relation_type(name, path, line)
        if endpoints is None:
            return
        target, provider, actual = self.resolve_target(target, path, line, record_reference)
        if actual is None:
            self.checker.err(path, line, f'DANGLING_RELATION: {target}.')
        elif (not self.endpoint_matches(holder_type, endpoints[0]) or
              (actual and (not self.endpoint_matches(actual, endpoints[1], provider) or
                           (record_reference and not self.endpoint_matches(actual, {'Record'}, provider))))):
            self.checker.err(path, line, f'RELATION_ENDPOINT_MISMATCH: {holder} {name} {target}.')
        else:
            identity = (holder, name, target, words)
            if identity in self.statements:
                self.checker.note(path, line, f'RELATION_RESTATES_LINK: {holder} {name} {target}.')
            self.statements.setdefault(identity, []).append(origin)
            proposed = bool(origin and origin.get('proposed'))
            self.checker.proposed += proposed
            if not proposed and path not in self.inferred:
                self.confirmed.add(identity)

    def read_bullets(self, holder, kind, path, lines):
        for line, text, fenced in lines:
            if not text.strip():
                continue
            body = text.strip().removeprefix('- ')
            matches = list(RELATION_TOKEN.finditer(body))
            if len(matches) == 1:
                token = matches[0]
                words, rest = body[:token.start()].strip(), body[token.end():].strip()
                if (text.lstrip().startswith('- ') and not fenced and body.count('](aim:') == 1
                        and (not words or words.endswith(' —')) and (words or token[1] != 'related-to')
                        and token[1] not in self.verbs and RELATION_ADDRESS.fullmatch(token[2])):
                    origin = self.checker.origin(rest, path, line)
                    if not rest or origin is not None:
                        if origin and 'address' in origin:
                            self.checker.req_sources.append((path, line, origin['address'], None))
                        self.add(holder, kind, token[1], token[2], words.removesuffix(' —'), origin, path, line)
                        continue
            self.checker.err(path, line, 'RELATION_MALFORMED: expected one relation bullet with a target and optional source trailer.')

    def read_modifier(self, holder, kind, path, block, line, text):
        field, _, value = text.partition(':')
        modifiers = tokens(value)
        relation = [call(item, 'relation') for item in modifiers if call(item, 'relation') is not None]
        if not relation:
            if any('relation(' in item and call(item, 'label') is None for item in modifiers):
                self.checker.err(path, line, 'RELATION_MISPLACED: place the modifier on the field itself.')
            return
        references = [call(item, 'ref') for item in modifiers if call(item, 'ref') is not None]
        lists = [call(item, 'list') for item in modifiers if call(item, 'list') is not None]
        target = None
        if references or lists:
            reference = references[0] if references else call(lists[0], 'ref')
            if reference is None:
                target = lists[0]
            elif match := re.fullmatch(rf'({MODEL}{INTENT})#(?:({NAME})\.)?{NAME}', reference):
                if match[2]:
                    target = f'{match[1]}#{match[2]}'
                elif self.checker.preview_82:
                    target = match[1]
        if (len(relation) != 1 or not re.fullmatch(RELATION_NAME, relation[0]) or block != 'Schema' or not self.endpoint_matches(kind, {'Record'}) or not target
                or any(call(item, 'modelref') is not None or call(item, 'map') is not None for item in modifiers)):
            self.checker.err(path, line, 'RELATION_MISPLACED: use one relation modifier on a Record reference field.')
        else:
            label = next((call(item, 'label') for item in modifiers if call(item, 'label') is not None), None)
            words = (label.strip('"') if label else field.strip()) if relation[0] == 'related-to' else ''
            self.add(holder, kind, relation[0], target, words, None, path, line, record_reference=True)

    def record_address(self, address):
        """Expand only a Schema or heading shorthand. A fully typed address must match exactly."""
        namespace, marker, name = address.partition('#')
        if marker and ':' not in name:
            return self.record_names.get(address, f'{namespace}#Record:{name}')
        return address or None

    def check(self):
        self.read_packages()
        for holder, kind, path, block, lines in self.blocks:
            if block == 'Relations':
                self.read_bullets(holder, kind, path, lines)
            else:
                for line, text, fenced in lines:
                    if fenced and block in ('Schema', 'Input', 'Payload', 'Contains', 'Returns') and 'relation(' in text:
                        self.read_modifier(holder, kind, path, block, line, text)
                    elif not fenced:
                        for token in RELATION_TOKEN.finditer(text):
                            if token[1] in self.names:
                                self.checker.err(path, line, f'ILLEGAL_EDGE: write {token[1]} in a Relations block.')

    def outbound(self, holder):
        return [statement for statement in self.statements if statement[0] == holder and statement in self.confirmed]


class Checker:
    def __init__(self, base, files):
        # Keep the original lines available even when the caller stages edits in the same dict.
        self.base, self.files = base, dict(files)
        self.errors, self.notes = [], []
        try:
            self.config = model_config(base, files.get('AGENTS.md'))
        except FrontmatterError as error:
            self.err('AGENTS.md', error.line, str(error))
            self.config = {}
        declared = self.config.get('aim_version')
        version = version_parts(declared or '')[:2]
        self.preview_82 = version == (8, 2)
        if declared is not None and version not in ((8, 1), (8, 2)):
            self.err('AGENTS.md', 1, f'Unsupported aim_version {declared!r}. This checker supports AIM 8.1 and the 8.2 preview.')
        self.intents, self.records, self.reqs = set(), {}, {}
        self.requirement_positions = defaultdict(dict)  # intent -> legacy position -> label or position
        self.parents = {}  # child namespace -> declared parent
        self.satisfied_by = {}  # requirement address -> [(declaring node, path, line)]
        self.inbound = defaultdict(set)  # resolved local work links, target -> holders
        self.schema_refs = defaultdict(set)  # (holder, block, field) -> resolved field or Record addresses
        self.bindings = defaultdict(set)  # holder -> {(locator, inferred)}
        self.reusers = defaultdict(set)  # original requirement -> valid explicit reusers
        self.requirement_impact = {}  # changes grouped by original address, when comparing snapshots
        self._performers = {}  # local work address -> explicitly invoking actors
        self._actor_collisions = set()  # unchanged actor addresses reinterpreted by Core or a package
        self._view_actions = None  # populated only for the 8.2 software package
        self._authz = {}       # missing block and empty allow-list are distinct
        self.reused_requirements = {}  # intent -> [(original requirement address, path, line)]
        self.unlabelled_requirements = set()  # legacy bullets cannot identify an approved change
        self.documents = []       # (path, line, subject address, [rows])
        self.entry_sources = []   # (path, line, address) from Entries only
        self.req_sources = []     # (path, line, address, citing intent or None for a relation)
        self.proposed = 0

    def err(self, path, line, message):
        self.errors.append((path, line, message))

    def note(self, path, line, message):
        self.notes.append((path, line, message))

    def model_for(self, target, path, line):
        """Resolve a model prefix offline, preserving the location of every unchecked use."""
        alias, slash, address = target.partition('/')
        if not slash:
            return self, target
        sources = self.relations.config.get('models', {})
        if alias not in sources or not re.fullmatch(INTENT, re.split(r'[#\[]', address, maxsplit=1)[0]) or '/' in address:
            self.err(path, line, f'DANGLING_EDGE: {target} needs a declared model and a target address.')
            return None, address
        cache = self.relations.remote
        if alias not in cache:
            source = sources[alias]
            base = os.path.join(self.base, source)
            cache[alias] = None
            if source and '://' not in source:
                try:
                    other = Checker(base, load(base, strict=True))
                    if not other.errors and 'aim_version' not in other.config:
                        other.err('AGENTS.md', 1, 'Missing aim_version in the referenced model.')
                    if not other.errors:
                        other.index_model(dependency=True)  # Do not follow a dependency cycle.
                    if other.errors:
                        file, at, problem = other.errors[0]
                        self.relations.remote_issues[alias] = f'{file}:{at}: {problem}'
                    else:
                        cache[alias] = other
                        for file, at, notice in other.notes:
                            if notice.startswith('PACKAGE_FALLBACK:'):
                                self.note(f'{alias}/{file}', at, notice)
                except (OSError, UnicodeError):
                    pass  # The declared model is inaccessible to this reader.
        if cache[alias] is None:
            reason = self.relations.remote_issues.get(alias, '')
            self.note(path, line, f'MODEL_UNVERIFIABLE: {target}. {reason}'.rstrip())
        return cache[alias], address

    # ---- literals -------------------------------------------------------------------------

    def text(self, raw, pattern=BARE):
        if raw.startswith('"'):
            try:
                value = json.loads(raw)
            except ValueError:
                raise ValueError(f'{raw} is not a quoted text.')
            if not isinstance(value, str):
                raise ValueError(f'{raw} is not a text.')
            return value
        if not pattern.fullmatch(raw):
            raise ValueError(f'{raw!r} is neither a quoted text nor a bare token.')
        return raw

    def literal(self, field, raw):
        """The typed value of a literal for this field. Raises ValueError with the reason."""
        raw = raw.strip()
        if raw in ('', 'null'):
            raise ValueError('A blank value or a bare null states nothing.')
        if field.kind == 'ref':
            field = field.value_field()
            if field.kind == 'ref':
                # The target check reports missing or unavailable declarations.
                return raw if '/' in field.target[0] else self.text(raw)
        if self.preview_82 and 'key' in field.mods and raw == '""':
            raise ValueError('A key cannot be empty in AIM 8.2.')
        if field.kind == 'enum':
            value = self.text(raw)
            if value not in field.values:
                raise ValueError(f"'{value}' is not one of {', '.join(field.values)}.")
            return value
        if field.kind == 'fingerprint':
            if not FINGERPRINT.fullmatch(raw):
                raise ValueError('A fingerprint is written <algorithm>:<hex digits>.')
            return raw
        kind = field.scalar
        if kind in ('integer', 'number', 'decimal'):
            number, unit = raw, None
            if len(field.units) > 1:
                number, _, unit = raw.partition(' ')
                if unit not in field.units:
                    raise ValueError(f"The value names its unit, one of {', '.join(field.units)}.")
            if not NUMBER.fullmatch(number) or (kind == 'integer' and not re.fullmatch(r'-?\d+', number)):
                raise ValueError(f'{raw!r} is not {"an integer" if kind == "integer" else "a number"}'
                                 + (' with its unit.' if field.units else '.'))
            try:
                value = Decimal(number)
            except InvalidOperation:
                raise ValueError(f'{raw!r} is not a number.')
            if field.min is not None and value < field.min:
                raise ValueError(f'{raw} is below min({field.min}).')
            if field.max is not None and value > field.max:
                raise ValueError(f'{raw} is above max({field.max}).')
            return (value, unit) if unit else value
        if kind == 'boolean':
            if raw not in ('true', 'false'):
                raise ValueError('A boolean is true or false.')
            return raw == 'true'
        if kind == 'date':
            if 'rough' in field.mods:
                if not ROUGH.fullmatch(raw) or len(raw.rstrip('~?')) not in (4, 7, 10):
                    raise ValueError(f'{raw!r} is not a date in the spelling of ISO 8601-2.')
                if len(raw.rstrip('~?')) < 10 or raw[-1] in '~?':
                    return raw
            try:
                return parse_date(raw.rstrip('~?')) if 'rough' in field.mods else parse_date(raw)
            except ValueError:
                raise ValueError(f'{raw!r} is not a calendar date.')
        if kind == 'datetime':
            moment = DATETIME.fullmatch(raw)
            if not moment:
                raise ValueError(f'{raw!r} is not a moment with a time zone or offset.')
            try:
                # fromisoformat rejects or truncates long fractions depending on Python version.
                minute, second, fraction, zone = moment.groups()
                whole = minute + ':' + (second or '00')
                return Instant(datetime.fromisoformat(whole + zone.replace('Z', '+00:00')),
                               Decimal(fraction or '0'))
            except ValueError:
                raise ValueError(f'{raw!r} is not a moment.')
        if kind == 'duration':
            m = DURATION.fullmatch(raw)
            if not m:
                raise ValueError(f'{raw!r} is not a length of time: a whole number and a unit.')
            count, unit = int(m.group(1)), m.group(2)
            if self.preview_82:
                # Comparable durations use minutes or months. Business days stay separate.
                if unit in ('hours', 'days', 'weeks'):
                    return (count * {'hours': 60, 'days': 1440, 'weeks': 10080}[unit], 'minutes')
                if unit == 'years':
                    return (count * 12, 'months')
            return (count, unit)
        if kind == 'position':
            m = POSITION.fullmatch(raw)
            if not m or not -90 <= Decimal(m[1]) <= 90 or not -180 <= Decimal(m[2]) <= 180:
                raise ValueError(f'{raw!r} is not a position: latitude, then longitude.')
            return (Decimal(m[1]), Decimal(m[2])) if self.preview_82 else m.groups()
        if kind == 'file':
            return self.text(raw, re.compile(r'[A-Za-z0-9._/-]+'))
        value = self.text(raw)
        if kind == 'url' and not re.match(r'https?://\S+$', value):
            raise ValueError(f'{value!r} is not an absolute web address.')
        if kind == 'email' and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', value):
            raise ValueError(f'{value!r} is not an e-mail address.')
        if kind == 'email' and self.preview_82:
            local, domain = value.split('@')
            value = local + '@' + domain.casefold()
        if kind == 'phone':
            if self.preview_82 and value.startswith('+'):
                value = re.sub(r'[ ().-]', '', value)
            pattern = r'\+[0-9]{7,15}' if self.preview_82 else r'\+[\d ().-]{7,}'
            if not re.fullmatch(pattern, value):
                raise ValueError(f'{value!r} is not a telephone number in international form.')
        if field.min is not None and len(value) < field.min:
            raise ValueError(f'The text is shorter than min({field.min}).')
        if field.max is not None and len(value) > field.max:
            raise ValueError(f'The text is longer than max({field.max}).')
        return value

    def to_key(self, record, keytext):
        """The typed key a row address names. A text key stands without quotes."""
        key = record.key
        if self.preview_82 and key.scalar in ('email', 'phone'):
            keytext = json.dumps(keytext)
        elif key.kind != 'scalar' or key.scalar not in ('integer', 'number', 'decimal', 'boolean', 'date',
                                                       'datetime', 'duration', 'position'):
            return keytext
        try:
            return self.literal(key, keytext)
        except ValueError:
            return None

    def find_row(self, address):
        m = ROW_ADDRESS.fullmatch(address)
        record = self.records.get(m.group(1)) if m else None
        if not record or not record.key:
            return None
        return record.rows.get(self.to_key(record, unquote(m.group(2))))

    def local_address(self, holder, address):
        """Resolve a short facet name in the holder's intent, then its enclosing scopes."""
        address = canonical_address(address)
        if not address.startswith('#'):
            return address
        scope = holder.partition('#')[0]
        while scope:
            if scope + address in self.relations.nodes:
                return scope + address
            scope = scope.rpartition('.')[0]
        return None

    def requirement_target(self, intent, key):
        """Use a declaration's label where available, including for a legacy satisfies link."""
        if key.isdecimal():
            key = self.requirement_positions.get(intent, {}).get(key.lstrip('0'))
            if key is None:
                return None
        elif (intent, key) not in self.reqs:
            return None
        return f'{intent}#Requirements[{key}]'

    def resolve(self, address):
        """-> 'row', 'requirement', 'positional', 'facet:<Type>', 'intent', 'unverifiable' or None"""
        address = canonical_address(address)
        if re.match(r'[a-z][a-z0-9-]*/', address):
            return 'unverifiable'
        if ROW_ADDRESS.fullmatch(address):
            return 'row' if self.find_row(address) else None
        m = REQ_ADDRESS.fullmatch(address)
        if m:
            if m.group(2).isdigit():
                return 'positional'
            return 'requirement' if (m.group(1), m.group(2)) in self.reqs else None
        m = FACET_ADDRESS.fullmatch(address)
        if m:
            return f'facet:{m.group(2)}' if address in self.relations.nodes else None
        return 'intent' if address in self.intents else None

    # ---- the model: Records and Requirements ----------------------------------------------

    def read_schema(self, record, lines):
        for no, line, fenced in lines:
            if not fenced or not line.strip():
                continue
            m = re.match(r'\s*(' + NAME + r'):\s*(\S.*)$', line)
            if not m:
                self.err(record.path, no, 'Expected <name>: <type> <modifier>*.')
                continue
            field = Field(m.group(1), no)
            if field.name in record.fields:
                self.err(record.path, no, f"Field '{field.name}' is declared twice.")
            record.fields[field.name] = field
            first, *rest = tokens(m.group(2))
            self.read_type(record, field, first, no)
            for token in rest:
                if token in ('required', 'optional', 'unique', 'key', 'rough', 'owner', '!owner'):
                    field.mods.add(token)
                elif call(token, 'min') is not None or call(token, 'max') is not None:
                    try:
                        setattr(field, token[:3], Decimal(token[4:-1]))
                    except InvalidOperation:
                        self.err(record.path, no, f'{token} needs a number.')
                elif call(token, 'default') is not None:
                    field.default = call(token, 'default')
                elif call(token, 'label') is not None or call(token, 'relation') is not None:
                    pass
                elif call(token, 'unit') is not None:
                    field.units = [unit.strip() for unit in call(token, 'unit').split(',') if unit.strip()]
                    numeric = field.scalar in ('number', 'integer', 'decimal')
                    if not field.units or not numeric or not (field.kind == 'scalar' or
                                                              self.preview_82 and field.kind == 'ref'):
                        self.err(record.path, no, 'unit(...) names what a number field measures.')
                elif call(token, 'ref') is not None or call(token, 'enum') is not None or call(token, 'list') is not None:
                    self.read_type(record, field, token, no)
                else:
                    self.err(record.path, no, f"Unknown modifier '{token}'.")
            if 'rough' in field.mods and not (field.kind == 'scalar' and field.scalar == 'date'):
                self.err(record.path, no, "'rough' stands on a date field.")
            if {'required', 'optional'} <= field.mods:
                self.err(record.path, no, "'required' together with 'optional'.")
        keys = [field for field in record.fields.values() if 'key' in field.mods]
        for field in keys[1:]:
            self.err(record.path, field.line, f'{record.address} has more than one key field.')
        if keys:
            key = keys[0]
            plain = key.kind == 'enum' or (key.kind == 'scalar' and key.scalar != 'file')
            if not plain or not {'required', 'unique'} <= key.mods:
                self.err(record.path, key.line, "The key is a 'required unique' enum or non-file scalar field.")
            else:
                record.key = key
                if self.preview_82 and key.default == '""':
                    self.err(record.path, key.line, 'A key cannot have an empty default in AIM 8.2.')
        for field in record.fields.values():
            if field.kind == 'fingerprint':
                named = record.fields.get(field.arg)
                if not named or named.kind != 'scalar' or named.scalar != 'file':
                    self.err(record.path, field.line, f"fingerprint({field.arg}) names no file field of {record.address}.")

    def read_type(self, record, field, token, no):
        token = SCALAR_ALIASES.get(token, token)
        namespace = MODEL + INTENT if self.preview_82 else INTENT
        if token in SCALARS:
            field.kind, field.scalar = 'scalar', token
        elif call(token, 'enum') is not None:
            field.kind = 'enum'
            field.values = [re.sub(r'\s*".*"$', '', value.strip()) for value in re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', call(token, 'enum'))]
        elif call(token, 'ref') is not None:
            field.reference = call(token, 'ref')
            m = re.fullmatch(r'(' + namespace + r')#(' + NAME + r')\.(' + NAME + r')', field.reference)
            promoted = self.preview_82 and re.fullmatch(r'(' + namespace + r')#(' + NAME + r')', field.reference)
            if promoted:
                field.kind, field.target = 'ref', (promoted[1], promoted[2])
            elif not m:
                self.note(record.path, no, f'{token} is not a reference to a Record facet and is not checked.')
                field.kind = 'other'
            else:
                field.kind, field.target = 'ref', (self.relations.record_address(f'{m[1]}#{m[2]}'), m[3])
        elif call(token, 'list') is not None:
            inner = call(token, 'list')
            m = re.fullmatch(r'(' + namespace + r')#(' + NAME + r')', inner) or re.fullmatch(
                r'ref\((' + namespace + r')#(' + NAME + r')\.(?P<field>' + NAME + r')\)', inner)
            promoted = self.preview_82 and re.fullmatch(r'ref\((' + namespace + r')#(' + NAME + r')\)', inner)
            if m:
                field.kind = 'reflist'
                field.reference = call(inner, 'ref') or inner
                field.target = (self.relations.record_address(f'{m[1]}#{m[2]}'), m.groupdict().get('field'))
            elif promoted:
                field.kind, field.target = 'reflist', (promoted[1], promoted[2])
            elif (self.preview_82 and re.fullmatch(namespace, inner)
                  and inner not in SCALARS and inner not in SCALAR_ALIASES):
                field.kind, field.target = 'reflist', (inner, None)
            else:
                field.kind = 'other'
        elif call(token, 'part') is not None or call(token, 'map') is not None:
            field.kind = 'other'
        elif call(token, 'modelref') is not None:
            target = call(token, 'modelref')
            field.kind, field.arg = 'modelref', LEGACY_FACETS.get(target, target)
            if field.arg in self.relations.fallback:
                self.note(record.path, no, f'PACKAGE_FALLBACK: {token} as modelref({self.relations.fallback[field.arg]}).')
                field.arg = self.relations.fallback[field.arg]
            if field.arg != 'Requirement' and field.arg not in self.relations.types:
                self.err(record.path, no, f'modelref({field.arg}) names neither Requirement nor a facet type.')
        elif call(token, 'fingerprint') is not None:
            field.kind, field.arg = 'fingerprint', call(token, 'fingerprint')
        else:
            self.unknown_field_type(record.intent, record.path, no, token)

    def unknown_field_type(self, namespace, path, line, token):
        if token in ('object', 'array', 'json', 'dict'):
            hint = 'Use part(...), list(part(...)) or map(...) for structured data.'
        elif f'{namespace}#{token}' in self.relations.record_names:
            hint = f'Use ref({namespace}#{token}.<field>) or part({namespace}#{token}).'
        else:
            nearest = get_close_matches(token, sorted(SCALARS), n=1, cutoff=0.5)
            hint = f"Did you mean '{nearest[0]}'?" if nearest else "Use 'string' for text."
        if self.preview_82:
            self.err(path, line, f"UNKNOWN_FIELD_TYPE: '{token}' is not a defined type. {hint}")
        else:
            self.note(path, line, f"UNKNOWN_FIELD_TYPE: '{token}' is read as string. {hint}")

    def schema_record(self, namespace, target):
        """Resolve a part or row list to a Record, including promoted and legacy forms."""
        if '#' in target:
            return self.relations.record_address(target)
        if target in self.records:
            return target
        while namespace:
            address = self.relations.record_names.get(f'{namespace}#{target}')
            if address:
                return address
            namespace = namespace.rpartition('.')[0]

    def schema_uses(self, stores):
        """Yield references and parts from every schema block, including promoted facets."""
        for holder, kind, path, block, lines in self.relations.blocks:
            if block == 'Bindings' and any(site.startswith('rows-json:') for site, _ in self.bindings.get(holder, ())):
                stores.add(holder)
            if (block not in ('Schema', 'Input', 'Returns', 'Payload', 'Contains') and
                    (kind, block) not in self.relations.added_schemas):
                continue
            namespace = holder.partition('#')[0]
            for line, text, fenced in lines:
                if not fenced or ':' not in text:
                    continue
                name, _, declaration = text.partition(':')
                parts = tokens(declaration)
                if not parts:
                    continue
                first = SCALAR_ALIASES.get(parts[0], parts[0])
                units = {unit.strip() for token in parts[1:] if (choices := call(token, 'unit'))
                         for unit in choices.split(',') if unit.strip()}
                for index, part in enumerate(parts):
                    if index and not part.startswith(('ref(', 'list(')):
                        continue  # Labels and defaults can contain text that looks like a type.
                    scalar = first if first in SCALARS and call(part, 'ref') is not None else None
                    for use, target in schema_targets(part):
                        if use == 'unknown':
                            if holder not in self.records or block != 'Schema' or part != target:
                                self.unknown_field_type(namespace, path, line, target)
                        else:
                            yield (holder, block, name.strip()), path, line, use, target, scalar, units

    def check_reference_targets(self, stores):
        """Derive refs and exempt only Records used exclusively as parts."""
        embedded = set()
        for source, path, line, use, target, scalar, units in self.schema_uses(stores):
            project, address = self.model_for(target, path, line)
            if project is None:
                continue
            prefix = target.removesuffix(address)
            namespace = source[0].partition('#')[0] if project is self else ''
            if use in ('part', 'list'):
                record = project.schema_record(namespace, address)
                if record not in project.records:
                    if use == 'list' and not prefix and re.fullmatch(NAME, target):
                        self.unknown_field_type(namespace, path, line, target)
                    else:
                        self.err(path, line, f'UNRESOLVED_REF_FIELD: {use}({target}) names no Record.')
                    continue
                if use == 'list':
                    self.schema_refs[source].add(prefix + record)
                if project is self:
                    (embedded if use == 'part' else stores).add(record)
                continue
            fields = project.schema_fields
            if project is self and '#' not in target:  # Deprecated local short form.
                while namespace:
                    address = f'{namespace}#{target}'
                    if address in fields:
                        break
                    namespace = namespace.rpartition('.')[0]
            if address not in fields:
                self.err(path, line, f'UNRESOLVED_REF_FIELD: ref({target}) names no Record field.')
                continue
            self.schema_refs[source].add(prefix + address)
            holder, field = fields[address]
            if project is self:
                stores.add(holder)
            if 'unique' not in field.mods:
                self.err(path, line, f"ref({target}) must target a field declared 'unique' in AIM 8.2.")
            if scalar:
                try:
                    field = field.value_field()
                except ValueError as error:
                    self.err(path, line, f'REF_TYPE_MISMATCH: {error}')
                    continue
                if field.kind == 'ref':
                    continue  # The underlying type could not be resolved.
                actual = field.scalar if field.kind == 'scalar' else field.kind
                if scalar != actual:
                    self.err(path, line, f"REF_TYPE_MISMATCH: '{scalar}' before ref({target}) "
                                         f"does not match the target type '{actual}'.")
                elif units and units != set(field.units):
                    expected = f"unit({', '.join(field.units)})" if field.units else 'no unit'
                    self.err(path, line, f"REF_TYPE_MISMATCH: unit({', '.join(sorted(units))}) on ref({target}) "
                                         f"does not match the target field with {expected}.")

        part_only = embedded - stores
        for record in self.records.values():
            if record.stated or any('key' in f.mods for f in record.fields.values()):
                continue  # Rows and explicitly declared keys have their own diagnostics.
            if record.entries or record.address not in part_only:
                self.err(record.path, record.line, f"{record.address} must declare a 'key' field in AIM 8.2.")

    def check_trigger(self, path, line, address, blocks):
        """Check required 8.2 blocks. The work graph resolves the actual Fires targets."""
        kind = block_text(blocks, 'Kind').removeprefix('-').strip().strip('`')
        if not kind:
            self.err(path, line, f'{address} must state its Kind.')
        schedule = block_text(blocks, 'Schedule').removeprefix('-').strip()
        if kind in ('deadline', 'schedule') and not schedule:
            self.err(path, line, f'{address} needs a Schedule for Kind {kind}.')
        elif kind == 'deadline':
            event = r'\[[^\[\]\s]+\]'
            anchor = re.search(rf'\bafter\s+{event}', schedule)
            if not anchor:
                self.err(path, line, f'{address} needs a deadline anchor after [<Event>].')
            elif not re.fullmatch(rf'(?:\s+—\s+unless\s+{event})?', schedule[anchor.end():]):
                self.err(path, line, f'{address} Schedule must end at the deadline anchor or with '
                                     '“— unless [<Event>]” with exactly one address after unless.')
        for _, text, fenced in blocks.get('Fires', []):
            if fenced or not re.match(r'^\s*-\s+', text):
                continue
            text = re.sub(r'(`+).+?\1', '', text, flags=re.S)
            if any(link[1] == 'triggers' for link in RELATION_TOKEN.finditer(text)):
                return
        self.err(path, line, f'{address} needs a Fires bullet with a triggers link to an Operation or Process.')

    def read_intent(self, path, meta, lines, start):
        intent = meta['aim'][0]
        todo = []
        parsed = sections(lines, start, join_items=self.preview_82)
        if self.preview_82 and meta['kind'][0] == 'intent' and 'nature' in meta:
            nature, line = meta['nature']
            kind = self.relations.by_nature.get(nature)
            if self.relations.endpoint_matches(kind, {'Trigger', 'Record'}):
                # Promotion lifts each facet block to H2 without changing its rules.
                blocks = {title: contents.get(None, []) for title, _, contents in parsed}
                if self.relations.endpoint_matches(kind, {'Trigger'}):
                    self.check_trigger(path, line, intent, blocks)
                else:
                    record = Record(intent, kind, None, path, line)
                    self.records[intent] = record
                    self.read_schema(record, blocks.get('Schema', []))
                    todo.append((record, blocks))
        for title, line, blocks in parsed:
            m = re.fullmatch(r'(' + NAME + r'): (.+)', title)
            if self.preview_82 and (title == 'Decides' or 'Decides' in blocks):
                items = blocks.get('Decides', blocks.get(None, []))
                outcomes = {label[1] for _, text, fenced in items if not fenced
                            and (label := re.match(r'^\s*-\s+\*\*(' + NAME + r')\*\*', text))}
                if len(outcomes) < 2:
                    self.err(path, blocks.headings.get('Decides', line), 'Decides requires at least two distinct outcomes.')
            if title == 'Requirements':
                self.read_requirements(path, intent, blocks.get(None, []))
            elif m:
                kind = LEGACY_FACETS.get(m[1], m[1])
                if self.preview_82 and self.relations.endpoint_matches(kind, {'Trigger'}):
                    self.check_trigger(path, line, f'{intent}#{kind}:{m[2]}', blocks)
                if self.relations.endpoint_matches(kind, {'Record'}):
                    record = Record(intent, kind, m[2], path, line)
                    self.records[record.address] = record
                    self.read_schema(record, blocks.get('Schema', []))
                    todo.append((record, blocks))
        return todo

    def requirement_history(self, words, path, no):
        """Recognize the §6 proposal and confirmation marks without interpreting ordinary sources."""
        if not words.startswith('proposed') and not re.search(r', proposed(?: by\b|$)', words):
            return None
        mark = REQUIREMENT_HISTORY.fullmatch(words)
        if not mark or TRAILER.search(words) or (mark[1] and words.startswith('proposed')):
            self.err(path, no, 'Expected a proposal, optionally preceded by the approver name and date.')
            return {}  # Invalid attribution must never make this requirement reusable.
        approver, approved, proposer, proposed = mark.groups()
        for day in (proposed, approved):
            if day:
                try:
                    parse_date(day)
                except ValueError:
                    self.err(path, no, f'Invalid requirement history date: {day}.')
                    return {}
        return {'proposed_by': proposer, 'proposed_on': proposed,
                'approved_by': approver, 'approved_on': approved}

    def structured_bullets(self, path, name, lines):
        """Read a flat list, preserving source locations and rejecting unparsed commitments."""
        for no, line, fenced in lines:
            if fenced or not line.strip():
                continue
            bullet = markdown_bullet(line)
            if bullet and bullet[0] <= 3 and bullet[2].strip():
                yield no, bullet[2].strip()
            elif self.preview_82:
                self.err(path, no, f'Expected a dash bullet in {name}.')

    def read_requirements(self, path, intent, lines):
        for no, body in self.structured_bullets(path, 'Requirements', lines):
            line = '- ' + body
            if re.match(r'`[^`]*#Requirements\[', body):
                if not self.preview_82:
                    self.err(path, no, 'Reusing a requirement by address requires AIM 8.2.')
                elif reuse := re.fullmatch(r'`([^`]+#Requirements\[[^]]+\])`', body):
                    self.reused_requirements.setdefault(intent, []).append((reuse[1], path, no))
                else:
                    self.err(path, no, 'INVALID_REQUIREMENT_REUSE: write only the address in backticks.')
                continue
            m = re.match(r'\*\*(.+?)\*\*\s*', body)
            label = m.group(1) if m else None
            # A reference to an ancestor above introduces no local label or position.
            positions = self.requirement_positions[intent]
            position = str(len(positions) + 1)
            positions[position] = label or position
            body = body[m.end():] if m else body
            should = body.startswith('(should)')
            if should and not label:
                self.err(path, no, 'The mark (should) needs a requirement with a label.')
            # Read trailers from the right. Only 8.2 allows citations and attribution together.
            origin, sources = '', ()
            attribution = re.search(r'\s—\s+from:\s*(.+)$', body)
            if attribution:
                body, origin = body[:attribution.start()], attribution[1]
            if self.preview_82 or not attribution:
                citation = re.search(r'\s—\s+from\s*\[(.*)\]$', body)
                if citation:
                    body = body[:citation.start()]
                    # A comma inside a row key belongs to that address.
                    sources = tuple(a.strip() for a in re.split(r',(?![^\[\]]*\])', citation[1]))
                    self.req_sources.extend((path, no, address, intent) for address in sources)
            if self.preview_82 and (TRAILER.search(body) or TRAILER.search(origin)):
                self.err(path, no, 'Write one source list before the optional attribution.')
            over = re.search(r'\s—\s+over\s*\[(.+)\]$', body)
            names = re.split(r',\s*', over.group(1)) if over else []
            history = self.requirement_history(origin, path, no) if self.preview_82 else None
            proposed = not history.get('approved_by') if history is not None else origin.startswith('proposed')
            if self.preview_82 and proposed:
                self.proposed += 1
            if label:
                if (intent, label) in self.reqs:
                    self.err(path, no, f"Duplicate requirement label '{label}'.")
                self.reqs[(intent, label)] = {'should': should, 'over': names, 'path': path, 'line': no,
                                              'bullet': line, 'proposed': proposed, 'history': history,
                                              'sources': sources}
            else:
                self.unlabelled_requirements.add(intent)
                if over:
                    self.err(path, no, "'over' stands on a requirement with a label.")

    def confirmed_requirement(self, address):
        """Return the original declaration, including strength and source, if confirmed."""
        match = REQ_ADDRESS.fullmatch(address)
        if not match or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', match[2]):
            return None
        req = self.reqs.get(match.groups())
        if not req or req['proposed']:
            return None
        if req['path'] not in self.relations.inferred or (req['history'] or {}).get('approved_by'):
            return req['bullet']

    def declared_ancestors(self, intent):
        """Follow actual parent links, stopping at the first missing or mismatched step (§17)."""
        while parent := self.parents.get(intent):
            if parent not in self.intents or parent != intent.rpartition('.')[0]:
                break
            yield parent
            intent = parent

    def check_requirements(self):
        for intent, references in self.reused_requirements.items():
            ancestors = set(self.declared_ancestors(intent))
            for address, path, no in references:
                if address.partition('#')[0] not in ancestors or not self.confirmed_requirement(address):
                    self.err(path, no, f'INVALID_REQUIREMENT_REUSE: expected a confirmed requirement '
                                      f'declared by an ancestor of {intent}, got {address}.')
                else:
                    self.reusers[address].add(intent)
        for (intent, label), req in self.reqs.items():
            for address in req['over']:
                project, local = (self.model_for(address, req['path'], req['line'])
                                  if self.preview_82 else (self, address))
                m = REQ_ADDRESS.fullmatch(local)
                other = project.reqs.get(m.groups()) if project and m else None
                if not req['should']:
                    self.err(req['path'], req['line'], f"'over' stands on a \"must\". Only \"should\" requirements are ranked.")
                elif project is None:
                    continue
                elif not other:
                    self.err(req['path'], req['line'], f"'over' names {address}, which is no labelled requirement.")
                elif not other['should']:
                    self.err(req['path'], req['line'], f"'over' names {address}, which is a \"must\". A \"must\" never gives way.")
            seen, stack = set(), [(intent, label)]
            while stack:
                for address in self.reqs.get(stack.pop(), {}).get('over', []):
                    m = REQ_ADDRESS.fullmatch(address)
                    node = (m.group(1), m.group(2)) if m else None
                    if node == (intent, label):
                        self.err(req['path'], req['line'], f"'over' closes a circle at {label}.")
                        stack = []
                        break
                    if node and node not in seen:
                        seen.add(node)
                        stack.append(node)
        for path, no, address, intent in self.req_sources:
            project, local = self.model_for(address, path, no) if self.preview_82 else (self, address)
            if project is None:
                continue
            kind = project.resolve(local)
            if kind == 'unverifiable':
                self.note(path, no, f'The source {address} lies in another model and is not checked here.')
            elif (self.preview_82 and intent is not None and kind == 'requirement'
                  and (project is not self or local.partition('#')[0] not in self.declared_ancestors(intent))):
                self.err(path, no, f'FROM_NOT_A_SOURCE: {address} is not a requirement of an ancestor of {intent}.')
            elif kind not in ('row', 'requirement') and not project.relations.endpoint_matches(
                    project.relations.nodes.get(local), {'Knowledge', 'Event'}):
                self.err(path, no, f'The source {address} does not resolve to a Knowledge facet, a requirement, an Event or a row.')

    def source_values(self, addresses, *, row_ids=None):
        """Snapshot cited content and confirmation, excluding paths and line numbers. Never reload an old model."""
        values, blocks, emitters = {}, defaultdict(dict), defaultdict(set)
        projects = {'': self, **{alias: project for alias, project in self.relations.remote.items() if project}}
        for alias, project in projects.items():
            prefix = alias + '/' if alias else ''
            for holder, kind, path, block, lines in project.relations.blocks:
                address = prefix + holder
                confirmed = path not in project.relations.inferred
                if address in addresses and project.relations.endpoint_matches(kind, {'Knowledge', 'Event'}):
                    content = tuple((text.rstrip(), fenced) for _, text, fenced in lines if text.strip())
                    blocks[address][block] = (confirmed, content)
                if not project.relations.endpoint_matches(kind, {'Operation', 'Process'}):
                    continue
                if block not in ('Ensures', 'Decides', 'Steps'):
                    continue
                for _, text, fenced in lines:
                    if not fenced and '[emits]' in text and re.match(r'^\s*(?:-|\d+\.)\s+', text):
                        for verb, event in RELATION_TOKEN.findall(re.sub(r'(`+).+?\1', '', text, flags=re.S)):
                            if verb == 'emits':
                                target = project.local_address(holder, event)
                                if target:
                                    emitters[prefix + target].add((address, confirmed))
        for address, content in blocks.items():
            values[address] = (content, emitters[address])
        for address in addresses:
            alias, _, local = address.rpartition('/')
            project = projects.get(alias)
            if project is None:
                continue  # Unavailable references stay unchecked, never presumed changed.
            if (ref := REQ_ADDRESS.fullmatch(local)) and ref.groups() in project.reqs:
                # Individual approval can confirm a requirement in an otherwise inferred file.
                values[address] = (project.reqs[ref.groups()]['bullet'], project.confirmed_requirement(local) is not None)
            elif (row := project.find_row(canonical_address(local))) is not None:
                if row_ids is not None:
                    # Match the address independently of evidence such as a changed implicit unit.
                    # An explicit unit is already part of the parsed key. Keep True distinct from 1.
                    raw = ROW_ADDRESS.fullmatch(canonical_address(local)).group(2)
                    row_ids[address] = ((alias, row.record.address, unquote(raw)),
                                        (alias, row.record.address, type(row.key), row.key))
                fields = {k: (row.record.fields[k].target, row.record.fields[k].source_value(v), origin)
                          for k, (v, _, origin) in row.values.items()}
                texts = {k: [(lang, '\n'.join(lines).strip(), origin) for lang, lines, _, origin in parts]
                         for k, parts in row.texts.items()}
                links = []
                for link in row.links:
                    content = {k: v for k, v in link.items() if k != 'line'}
                    field = row.record.fields[link['field']]
                    content['type'] = (field.kind, field.arg)
                    if not link.get('model'):
                        # A link carries the target's typed key, not the rest of the target row.
                        model, _, local = link['address'].rpartition('/')
                        owner = project.relations.remote.get(model) if model else project
                        target = owner.find_row(local) if owner else None
                        if target:
                            content['address'] = (model, target.record.address, target.record.key.source_value(target.key))
                    links.append(content)
                values[address] = (row.path not in project.relations.inferred, row.words, row.origin,
                                   fields, texts, links, row.list_origins)
        return values

    def review_sources(self, previous=None, changed_sources=()):
        """Flag changed citations without editing requirements. Supply known external changes by address."""
        changed = set(changed_sources)
        if previous is not None:
            old_ids, new_ids = {}, {}
            old = previous.source_values({a for req in previous.reqs.values() for a in req['sources']}, row_ids=old_ids)
            new = self.source_values({a for req in self.reqs.values() for a in req['sources']}, row_ids=new_ids)
        for (intent, label), req in self.reqs.items():
            affected = changed.intersection(req['sources'])
            if previous is not None and (intent, label) in previous.reqs:
                # Match only this requirement's prior citations. A different spelling may still
                # resolve to the same typed key. An unchanged address also catches key type changes.
                prior = previous.reqs[intent, label]['sources']
                rows = {key: a for a in prior for key in old_ids.get(a, ())}
                for address in req['sources']:
                    earlier = address if address in prior else next(
                        (rows[key] for key in new_ids.get(address, ()) if key in rows), None)
                    if earlier in old and address in new and old[earlier] != new[address]:
                        affected.add(address)
            if affected:
                self.note(req['path'], req['line'],
                          f'STALE_SOURCE: review {intent}#Requirements[{label}]. Changed: {", ".join(sorted(affected))}.')

    # ---- blocks of a Record ----------------------------------------------------------------

    def read_blocks(self, record, blocks):
        path = record.path

        def bullets(name):
            return list(self.structured_bullets(path, name, blocks.get(name, [])))

        for no, text in bullets('Immutable'):
            m = re.match(r'`(' + NAME + r')`', text)
            if m:
                record.immutable.add(m.group(1))
        if 'Period' in blocks:
            start = end = per = None
            one = False
            for no, text in bullets('Period'):
                m = re.fullmatch(r'from\s+`(' + NAME + r')`\s+until\s+`(' + NAME + r')`', text)
                p = re.fullmatch(r'one\s+at\s+a\s+time(?:\s+per\s+`(' + NAME + r')`)?', text)
                if m:
                    start, end = record.fields.get(m.group(1)), record.fields.get(m.group(2))
                    kinds = {field.scalar if field and field.kind == 'scalar' else None for field in (start, end)}
                    if kinds not in ({'date'}, {'datetime'}):
                        self.err(path, no, 'A period names two date or two datetime fields of the Record.')
                        start = end = None
                elif p:
                    one, per = True, p.group(1)
                    if per and per not in record.fields:
                        self.err(path, no, f"'{per}' is no field of {record.address}.")
                else:
                    self.err(path, no, "Expected - from `<start>` until `<end>` or - one at a time [per `<field>`].")
            if start:
                record.period = (start.name, end.name, one, per)
            elif not self.errors or self.errors[-1][0] != path:
                self.err(path, record.line, 'The Period block names no start and end.')
        if 'Replaces' in blocks:
            items = bullets('Replaces')
            m = re.fullmatch(r'`(' + NAME + r')`', items[0][1]) if len(items) == 1 else None
            field = record.fields.get(m.group(1)) if m else None
            if (not field or field.kind not in ('ref', 'reflist') or field.target[0] != record.address
                    or not record.key or field.target[1] not in (None, record.key.name)):
                self.err(path, items[0][0] if items else record.line, "The Replaces block names one field that references the Record's own key.")
            else:
                record.replaces = field.name
        for no, text in bullets('Complete'):
            m = re.fullmatch(r'`(' + NAME + r')`', text)
            field = record.fields.get(m.group(1)) if m else None
            if text != 'the collection' and not (field and (field.kind == 'reflist' or field.kind == 'other')):
                self.err(path, no, 'A Complete bullet is `the collection` or a list field of the Record.')
        if 'Rows' in blocks:
            record.stated = True
            if not record.key:
                self.err(path, record.line, f"{record.address} has Rows and needs exactly one Schema field with the 'key' modifier.")
            else:
                self.read_rows(record, blocks['Rows'])

    def read_rows(self, record, lines):
        path, row = record.path, None
        for no, line, fenced in lines:
            if fenced or not line.strip():
                continue
            bullet = markdown_bullet(line)
            if bullet and bullet[0] <= 3 and bullet[2].startswith('**'):
                row = None
                _, column, body = bullet
                if body.startswith('**"'):
                    try:
                        _, end = json.JSONDecoder().raw_decode(body[2:])
                    except ValueError:
                        end = -1
                    keytext, rest = body[2:2 + end], body[2 + end:]
                    ok = end > 0 and rest.startswith('**')
                    rest = rest[2:]
                else:
                    m = re.match(r'\*\*(.+?)\*\*', body)
                    ok = bool(m)
                    keytext, rest = (m.group(1), body[m.end():]) if m else ('', '')
                words = re.fullmatch(r'(?:\s+—\s+(.*))?\s*', rest)
                if not ok or not words:
                    self.err(path, no, 'Expected - **<key>** or - **<key>** — <words>.')
                    continue
                try:
                    key = self.literal(record.key, keytext)
                except ValueError as e:
                    self.err(path, no, f'Invalid key: {e}')
                    continue
                shown = json.loads(keytext) if keytext.startswith('"') else keytext
                if key in record.rows:
                    self.err(path, no, f'Duplicate stated key {record.address}[{shown}].')
                    continue
                row = record.rows[key] = Row(record, key, shown, path, no, False)
                row.words = words.group(1) or ''
                row.values[record.key.name] = (key, no, None)
                continue
            if not row or not line.expandtabs(4).startswith(' ' * column):
                self.err(path, no, 'Malformed row.')
            elif not bullet and not re.match(r'\s*[-+*](?:\s|$)', line):
                row.words += '\n' + line.strip()
            elif not bullet or not (m := re.fullmatch(r'(' + NAME + r'):\s*(.*)', bullet[2])):
                self.err(path, no, 'Expected a nested - <field>: <value> bullet.')
            else:
                name, raw = m.group(1), m.group(2)
                field = record.fields.get(name)
                if not field:
                    self.err(path, no, f"'{name}' is no Schema field of {record.address}.")
                elif name in row.values or any(link['field'] == name for link in row.links):
                    self.err(path, no, f"'{name}' is stated twice in this row." if field is not record.key else 'A value bullet repeats the key.')
                elif field.kind not in ('scalar', 'enum', 'ref') or (field.kind == 'scalar' and field.scalar == 'file'):
                    self.err(path, no, f"'{name}' has a type that Rows do not state.")
                elif field.kind == 'ref' and LINK.fullmatch(raw.strip()):
                    row.links.append({'field': name, 'address': LINK.fullmatch(raw.strip()).group(2), 'line': no, 'origin': None, 'at': None})
                else:
                    try:
                        row.values[name] = (self.literal(field, raw), no, None)
                    except ValueError as e:
                        self.err(path, no, f"'{name}': {e}")

    # ---- Entries files ---------------------------------------------------------------------

    def origin(self, rest, path, no):
        rest = rest.strip()
        if not rest:
            return None
        m = re.fullmatch(r'— from:\s*(\S.*)', rest)
        a = re.fullmatch(r'— from\s*\[(.+)\]', rest)
        if m and not TRAILER.search(' ' + m.group(1)):
            words = m.group(1).strip()
            if words.startswith('proposed'):
                p = PROPOSED.fullmatch(words)
                if not p:
                    self.err(path, no, 'A suggestion is marked "proposed" or "proposed by <name>, <YYYY-MM-DD>".')
                    return None
                return {'proposed': True, 'text': words, 'by': p.group(1), 'date': p.group(2)}
            return {'proposed': False, 'text': words}
        if a and not m:
            return {'proposed': False, 'address': a.group(1).strip()}
        self.err(path, no, 'Expected one origin trailer, "— from: <words>" or "— from [<address>]".')
        return None

    def entry_origin(self, rest, path, no):
        """Entry sources have narrower targets than relation and requirement sources."""
        mark = self.origin(rest, path, no)
        if mark and 'address' in mark:
            self.entry_sources.append((path, no, mark['address']))
        return mark

    def split(self, text, path, no):
        """-> (value, where a link points inside, origin)"""
        s, at = text.strip(), None
        if s.startswith('"'):
            try:
                _, end = json.JSONDecoder().raw_decode(s)
            except ValueError:
                end = len(s)
            value, rest = s[:end], s[end:]
        elif s.startswith('[') and '](aim:' in s:
            end = s.find(')', s.index('](aim:'))
            end = len(s) - 1 if end < 0 else end
            value, rest = s[:end + 1], s[end + 1:]
            m = AT.match(rest)
            if m:
                at, rest = m.group(1), rest[m.end():]
        else:
            m = TRAILER.search(s)
            value, rest = (s[:m.start()], s[m.start():]) if m else (s, '')
        return value.strip(), at, self.entry_origin(rest, path, no)

    def read_entries(self, path, meta, lines, start):
        intent = meta['aim'][0]
        name = os.path.basename(path)
        if intent not in self.intents:
            return self.err(path, meta['aim'][1], f"'aim' names {intent}, which is no intent of this model.")
        if 'key' in meta:
            return self.err(path, meta['key'][1], "The key is declared in the Record's Schema with the 'key' modifier. Remove 'key' from the frontmatter.")
        if ('record' in meta) == ('subject' in meta):
            return self.err(path, 1, "Expected either 'record', for a list, or 'subject', for a document.")
        listed = subject = None
        if 'record' in meta:
            listed = self.records.get(meta['record'][0])
            if not listed:
                facet = FACET_ADDRESS.fullmatch(meta['record'][0])
                actual = self.relations.record_names.get(f'{facet[1]}#{facet[3]}') if facet else None
                if actual:
                    return self.err(path, meta['record'][1], f"ADDRESS_TYPE_MISMATCH: expected {actual}, got {meta['record'][0]}.")
                return self.err(path, meta['record'][1], f"'record' names {meta['record'][0]}, which is no Record of the model.")
            if listed.list_path:
                return self.err(path, meta['record'][1], f'{listed.address} already has a list.')
            listed.list_path, listed.entries = path, True
            if name != listed.list_filename or listed.intent != intent:
                self.err(path, 1, f'Expected the list of {listed.address} in {listed.list_filename} '
                                  f'with aim: {listed.intent}.')
        else:
            subject = meta['subject'][0]
            m = ROW_ADDRESS.fullmatch(subject)
            if not m or m.group(1) not in self.records:
                return self.err(path, meta['subject'][1], f"'subject' names {subject}, which is no row address of the model.")
            if not re.fullmatch(re.escape(intent) + r'\.' + ID + r'\.entries\.aim', name):
                self.err(path, 1, f'Expected a document named {intent}.<label>.entries.aim.')
        rows, row, text, fence, listing = [], None, None, None, None
        for i in range(start, len(lines)):
            line, no = lines[i], i + 1
            stripped = line.strip()
            if fence:
                if fence_end(line, fence):
                    fence = None
                if text:
                    text[1].append(line)
                continue
            if text and (fence := fence_start(line)):
                text[1].append(line)
                continue
            level, title = markdown_heading(line)
            bullet = markdown_bullet(line)
            if level in (2, 3):
                t = TRAILER.search(title)
                head = title[:t.start()] if t else title
                origin = self.entry_origin(title[t.start():], path, no) if t else None
            if level == 2:
                row = text = listing = None
                m = re.fullmatch(r'(?:(' + RECORD + r')|(' + NAME + '|' + INTENT + r')): (\S+)', head.strip())
                if not m:
                    self.err(path, no, 'Expected ## <Record>: <ID>.')
                    continue
                if m[1]:
                    record = self.records.get(m[1])
                elif listed and listed.name is None and m[2] == 'Entry':
                    record = listed
                else:
                    record = self.records.get(self.relations.record_address(f'{intent}#{m[2]}'))
                    # In a mixed document the full address of a promoted Record is its namespace.
                    if not listed and m[2] in self.records:
                        if record:
                            self.err(path, no, f"Ambiguous Record '{m[2]}'. Use {record.address} for the local Record.")
                            continue
                        record = self.records[m[2]]
                if not record:
                    self.err(path, no, f"No Record '{m.group(1) or m.group(2)}' in the model.")
                elif listed and record is not listed:
                    self.err(path, no, f'This file is the list of {listed.address}. Expected ## {listed.name or "Entry"}: <ID>.')
                elif not re.fullmatch(ID, m.group(3)):
                    self.err(path, no, f"Invalid ID '{m.group(3)}'.")
                elif not record.key or record.key.kind != 'scalar' or record.key.scalar != 'string':
                    self.err(path, no, f"{record.address} needs exactly one Schema field with the 'key' modifier, a string, to have Entries.")
                elif m.group(3) in record.rows:
                    self.err(path, no, f'Duplicate entry {record.address}[{m.group(3)}].' if record.rows[m.group(3)].entry
                             else f'{record.address} has Rows and takes no Entries.')
                else:
                    record.entries = True
                    row = record.rows[m.group(3)] = Row(record, m.group(3), m.group(3), path, no, True)
                    row.origin = origin
                    row.values[record.key.name] = (m.group(3), no, None)
                    rows.append(row)
            elif level == 3:
                text = listing = None
                if not row:
                    continue
                m = re.fullmatch(r'Text: (' + NAME + r')(?: \(([A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*)\))?', head.strip())
                field = row.record.fields.get(m.group(1)) if m else None
                if not m:
                    self.err(path, no, 'Expected ### Text: <field> or ### Text: <field> (<language>).')
                elif not field or field.kind != 'scalar' or field.scalar != 'string' or field is row.record.key:
                    self.err(path, no, f"'{m.group(1)}' is no string field of {row.record.address}.")
                elif field.name in row.values:
                    self.err(path, no, f"'{field.name}' is given as a value and as a text.")
                else:
                    blocks = row.texts.setdefault(field.name, [])
                    if any(language == m.group(2) for language, *_ in blocks):
                        self.err(path, no, f"'{field.name}' has two texts" + (f' in {m.group(2)}.' if m.group(2) else ' and names no language.'))
                    elif blocks and (m.group(2) is None or blocks[0][0] is None):
                        self.err(path, no, f"'{field.name}' has several texts, and one names no language.")
                    else:
                        text = (field.name, [])
                        blocks.append((m.group(2), text[1], no, origin))
            elif text:
                text[1].append(line)
            elif not stripped or not row:
                if stripped and level != 1:
                    self.err(path, no, 'Expected an entry heading, ## <Record>: <ID>.')
            elif listing and bullet and bullet[0] >= listing[2]:
                value, at, origin = self.split(bullet[2], path, no)
                self.read_link(row, listing[0], value, at, origin or listing[1], path, no)
            else:
                listing = None
                m = re.match(r'(' + NAME + r'):(.*)$', bullet[2]) if bullet and bullet[0] <= 3 else None
                field = row.record.fields.get(m.group(1)) if m else None
                if not m:
                    self.err(path, no, 'Expected - <field>: <value>.')
                elif not field:
                    self.err(path, no, f"'{m.group(1)}' is no Schema field of {row.record.address}.")
                elif field is row.record.key:
                    self.err(path, no, 'The key comes from the heading and is not assigned again.')
                elif field.name in row.values or field.name in row.texts or any(link['field'] == field.name for link in row.links) or field.name in row.list_origins:
                    self.err(path, no, f"'{field.name}' occurs twice in this entry.")
                else:
                    value, at, origin = self.split(m.group(2), path, no)
                    target_key = field.kind == 'ref' and (self.is_key(field) or
                                 ('/' in field.target[0] and LINK.fullmatch(value)))
                    if field.kind == 'reflist':
                        row.list_origins[field.name] = origin
                        if value == '':
                            listing = (field, origin, bullet[1])
                        elif value != '[]':
                            self.err(path, no, f"'{field.name}' is a reference list: one nested link per line, or [].")
                    elif field.kind == 'modelref' or target_key:
                        self.read_link(row, field, value, at, origin, path, no)
                    elif field.kind == 'other':
                        self.err(path, no, f"'{field.name}' has a type with no source form in an entry.")
                    elif at:
                        self.err(path, no, "'at' follows a link.")
                    else:
                        try:
                            row.values[field.name] = (self.literal(field, value), no, origin)
                        except ValueError as e:
                            self.err(path, no, f"'{field.name}': {e}")
        if subject:
            self.documents.append((path, meta['subject'][1], subject, rows))

    def is_key(self, field):
        return field.target_field is not None and 'key' in field.target_field.mods

    def read_link(self, row, field, value, at, origin, path, no):
        m = LINK.fullmatch(value)
        if not m:
            return self.err(path, no, f"'{field.name}' is written as a link, [<label>](aim:<address>).")
        row.links.append({'field': field.name, 'address': m.group(2), 'line': no, 'origin': origin, 'at': at,
                          'model': field.kind == 'modelref'})

    # ---- the collection as a whole ---------------------------------------------------------

    def apply_entry_defaults(self):
        """Complete Entries before another Record or model compares reference values."""
        for record in self.records.values():
            if not record.entries:
                continue
            for row in record.rows.values():
                if not row.entry:
                    continue
                given = set(row.values) | set(row.texts) | {link['field'] for link in row.links} | set(row.list_origins)
                for field in record.fields.values():
                    if field.name in given:
                        continue
                    if field.default is not None:
                        try:
                            row.values[field.name] = (self.literal(field, field.default), row.line, None)
                        except ValueError as error:
                            self.err(record.path, field.line, f"Invalid default for '{field.name}': {error}")
                    elif 'required' in field.mods:
                        self.err(row.path, row.line, f"{row.address} lacks the required field '{field.name}'.")

    def check_rows(self):
        entries = links = stated = 0
        indexes = {}
        for record in self.records.values():
            if record.stated and record.entries:
                self.err(record.list_path or record.path, 1, f'{record.address} has Rows and takes no Entries.')
            seen = {}
            for row in record.rows.values():
                entries += row.entry
                stated += not row.entry
                if row.entry:
                    for name, blocks in row.texts.items():
                        field = record.fields[name]
                        body = row.literal_value(name)[0]
                        if field.min is not None and len(body) < field.min:
                            self.err(row.path, blocks[0][2], f"'{name}': the text is shorter than min({field.min}).")
                    # The key is the authored heading. Defaults share its line but add no written lines.
                    marked = [value for name, value in row.values.items()
                              if name == record.key.name or value[1] != row.line]
                    for *_, origin in marked + [block[1:] for blocks in row.texts.values() for block in blocks]:
                        self.proposed += bool((origin or row.origin or {}).get('proposed'))
                    for origin in row.list_origins.values():
                        self.proposed += bool((origin or row.origin or {}).get('proposed'))
                # Keep the authored forms, but compare a scalar key link as its typed key.
                values = {name: row.literal_value(name) for name in (*row.values, *row.texts)}
                for link in row.links:
                    links += row.entry
                    self.proposed += row.entry and bool((link['origin'] or row.origin or {}).get('proposed'))
                    field = record.fields[link['field']]
                    target = self.check_link(row, field, link)
                    if target is not None:
                        row.references[field.name].append(target)
                        if field.kind == 'ref':
                            values[field.name] = (target.key, link['line'], link['origin'])
                for name, (value, line, _) in values.items():
                    field = record.fields[name]
                    if 'unique' in field.mods and field is not record.key and not (self.preview_82 and value == ''):
                        if (name, value) in seen:
                            self.err(row.path, line, f"'{name}' is unique, and {seen[(name, value)]} already holds this value.")
                        seen[(name, value)] = row.address
                    if field.kind == 'ref' and name in row.values:
                        target = self.check_literal_ref(row, field, value, line, indexes)
                        if target is not None:
                            row.references[name].append(target)
                self.check_files(row)
            self.check_time(record)
        return entries, stated, links

    def check_literal_ref(self, row, field, value, line, indexes):
        project, local = self.model_for(field.target[0], row.path, line)
        target = project.records.get(local) if project else None
        if not target or not (target.stated or target.entries) or (not self.preview_82 and not target.rows):
            return
        name = field.target[1]
        if target.key and target.key.name == name:
            if value not in target.rows:
                self.err(row.path, line, f"'{field.name}' points to missing {target.address}[{value}].")
            return target.rows.get(value)
        if name not in target.fields:
            return
        if (target, name) not in indexes:
            # Keep the matching row for document membership. Empty text can match several.
            matches = defaultdict(list)
            complete = True
            for other in target.rows.values():
                literal = other.literal_value(name)
                if literal is not None:
                    matches[literal[0]].append(other)
                elif link := next((link for link in other.links if link['field'] == name), None):
                    linked = project.find_row(link['address'])
                    if linked:
                        matches[linked.key].append(other)
                    else:
                        complete = False
                elif target.stated:
                    complete = False  # May still be supplied during row assembly.
            indexes[target, name] = matches, complete
        matches, complete = indexes[target, name]
        found = matches.get(value, ())
        if not self.preview_82 and (row.entry or not target.stated):
            # Resolve membership without imposing 8.2's additional literal checks on Entries.
            return found[0] if len(found) == 1 else None
        if self.preview_82 and len(found) > 1:
            self.err(row.path, line, f"'{field.name}' matches multiple rows of {target.address} by '{name}'.")
        elif not found and complete:
            self.err(row.path, line, f"'{field.name}' matches no row of {target.address}.")
        elif self.preview_82 and not complete and (not found or value == ''):
            self.note(row.path, line, f"Check '{field.name}' when {target.address}.{name} values are complete.")
        elif len(found) == 1:
            return found[0]

    def check_link(self, row, field, link):
        path, line, address = row.path, link['line'], link['address']
        if not self.preview_82 and re.match(r'[a-z][a-z0-9-]*/', address):
            return self.note(path, line, f'{address} lies in another model and is not checked here.')
        project, local = self.model_for(address, path, line)
        if project is None:
            return
        if link.get('model'):
            kind = project.resolve(local)
            if kind == 'positional':
                self.err(path, line, f"'{field.name}' addresses a requirement by position. An authored model reference needs a label.")
            elif kind is None:
                self.err(path, line, f"'{field.name}' points to missing {address}.")
            elif field.arg == 'Requirement':
                if kind != 'requirement':
                    self.err(path, line, f"'{field.name}' must link to a Requirement, got {address}.")
            else:
                actual = project.relations.nodes.get(canonical_address(local))
                if (kind == 'intent' and not self.preview_82) or not self.relations.endpoint_matches(
                        actual, {field.arg}, project.relations):
                    self.err(path, line, f"'{field.name}' must link to a facet of type {field.arg}, got {address}.")
            return
        m = ROW_ADDRESS.fullmatch(address)
        if not m:
            return self.err(path, line, f"'{field.name}' is a link to a row, <Record address>[<key>].")
        if m.group(1) != field.target[0]:
            return self.err(path, line, f"'{field.name}' must link to {field.target[0]}, got {m.group(1)}.")
        if self.preview_82 and field.kind == 'ref' and field.target_field and not self.is_key(field):
            return self.err(path, line, f"'{field.name}' references a non-key field. Write its literal value.")
        target = project.find_row(local)
        if not target:
            return self.err(path, line, f"'{field.name}' points to missing {address}.")
        if link['at']:
            self.check_inside(row, field, link, target)
        return target

    def read_file(self, relative):
        try:
            with open(os.path.join(self.base, relative), 'rb') as handle:
                return handle.read()
        except OSError:
            return None

    def fingerprinted(self, row):
        """-> [(file field, path, fingerprint or None)] for the file fields of a row"""
        out = []
        for field in row.record.fields.values():
            if field.kind == 'scalar' and field.scalar == 'file' and field.name in row.values:
                mark = next((other.name for other in row.record.fields.values() if other.kind == 'fingerprint' and other.arg == field.name), None)
                out.append((field.name, row.values[field.name][0], row.values.get(mark, (None,))[0] if mark else None))
        return out

    def check_files(self, row):
        for name, relative, fingerprint in self.fingerprinted(row):
            line = row.values[name][1]
            content = self.read_file(relative)
            if content is None:
                self.err(row.path, line, f"'{name}': the file {relative} is missing.")
            elif fingerprint:
                algorithm, digest = fingerprint.split(':', 1)
                if algorithm not in hashlib.algorithms_available:
                    self.note(row.path, line, f'The fingerprint algorithm {algorithm} is not available here.')
                elif hashlib.new(algorithm, content).hexdigest() != digest:
                    self.err(row.path, line, f"'{name}': the file {relative} no longer fits its fingerprint.")

    def check_inside(self, row, field, link, target):
        path, line, at = row.path, link['line'], link['at']
        texts = {name: '\n'.join(blocks[0][1]) for name, blocks in target.texts.items()}
        texts.update({name: value for name, (value, *_) in target.values.items() if isinstance(value, str) and target.record.fields[name].kind == 'scalar' and target.record.fields[name].scalar == 'string'})
        files = [(relative, self.read_file(relative)) for _, relative, fingerprint in self.fingerprinted(target) if fingerprint]
        if at.startswith('#'):
            if not any(re.search(r'\{' + re.escape(at) + r'\}\s*$', body, re.M) for blocks in target.texts.values() for _, body_lines, *_ in blocks for body in ['\n'.join(body_lines)]):
                self.err(path, line, f"'{field.name}' names the anchor {at}, which is not in the text of {target.address}.")
        elif at.startswith('"'):
            words = json.loads(at)
            fixed = [body for name, body in texts.items() if name in target.record.immutable]
            fixed += [content.decode('utf-8', 'replace') for _, content in files if content is not None]
            if not fixed:
                self.err(path, line, f"'{field.name}' points at words in {target.address}, whose text can change. Point at an anchor.")
            elif not any(words in body for body in fixed):
                self.err(path, line, f"'{field.name}': the quoted words are not in {target.address}.")
        elif not files:
            self.err(path, line, f"'{field.name}' points at {at} in {target.address}, which holds no file with a fingerprint.")
        else:
            self.note(path, line, f"'{field.name}' at {at}: not checkable here.")

    def period_contains(self, start, end, when):
        """Compare date fields as calendar days and offset-aware datetimes as instants."""
        if when < start:
            return False
        if end is None:
            return True
        if self.preview_82 and isinstance(start, (datetime, Instant)):
            return when < end
        return when <= end

    def check_time(self, record):
        rows = list(record.rows.values())
        if record.replaces:
            older = {row: row.references.get(record.replaces, ()) for row in rows}
            replaced = defaultdict(set)
            for newer, targets in older.items():
                for target in targets:
                    replaced[target].add(newer)
            for row in rows:
                seen, stack = set(), list(older[row])
                while stack:
                    prior = stack.pop()
                    if prior is row:
                        self.err(row.path, row.line, f'{row.address} replaces itself through a chain.')
                        break
                    if prior not in seen:
                        seen.add(prior)
                        stack.extend(older[prior])
                if len(replaced.get(row, ())) > 1:
                    self.note(row.path, row.line, f'{row.address} is replaced by several rows and may have been split.')
        if record.period and record.period[2]:
            start, end, _, per = record.period
            groups = {}
            for row in rows:
                if per in row.references:
                    group = tuple(row.references[per])
                else:
                    literal = row.literal_value(per) if per else None
                    group = literal[0] if literal else None
                    if per and group is None:
                        group = next((link['address'] for link in row.links if link['field'] == per), None)
                first = row.values.get(start, (None,))[0]
                if isinstance(first, (date, Instant)):
                    groups.setdefault(group, []).append((first, row))
            for group in groups.values():
                group.sort(key=lambda pair: pair[0])
                for (a, older_row), (b, newer_row) in zip(group, group[1:]):
                    last = older_row.values.get(end, (None,))[0]
                    if a == b:
                        boundary = 'at the same instant' if isinstance(a, Instant) else 'on the same day'
                        self.err(newer_row.path, newer_row.line, f'PERIOD_OVERLAP: {newer_row.address} and {older_row.address} start {boundary}, and only one at a time may.')
                    elif isinstance(last, (date, Instant)) and self.period_contains(a, last, b):
                        if self.preview_82:
                            self.err(older_row.path, older_row.line, f'PERIOD_OVERLAP: {older_row.address} overlaps {newer_row.address} under one at a time.')
                        else:
                            self.note(older_row.path, older_row.line, f'The written end of {older_row.address} disagrees with the start of {newer_row.address}.')

    def check_documents(self):
        for path, line, subject, rows in self.documents:
            subject_row = self.find_row(subject)
            if subject_row not in rows:
                self.err(path, line, f'Expected the subject {subject} as an entry of this document.')
            for row in rows:
                if row is not subject_row and not any(subject_row in targets for targets in row.references.values()):
                    self.err(path, row.line, f'{row.address} does not belong to this document. None of its references names {subject}.')

    def eligible_performers(self, work, *, optional_action_on=None):
        """Local candidates after the 8.2 Authz role check. Default to explicit assignments.

        Supply a View address only for an action known to be optional in the intent.
        This static check cannot establish caller identity, row ownership or runtime access.
        """
        if not self.preview_82:
            raise ValueError('Performer checks require the AIM 8.2 preview.')
        work = canonical_address(work)
        assigned = self._performers.get(work, set())
        if optional_action_on is not None:
            if self._view_actions is None:
                return set()
            assigned = self._view_actions.callers(canonical_address(optional_action_on), work, assigned)
        return assigned.intersection(self._authz.get(work, assigned)) - self._actor_collisions

    def state_context(self, work, *, can_read):
        """Return (visible local State addresses, any access denied) for §10.

        The caller supplies its access check for model nodes. This grants no row access.
        """
        work = canonical_address(work)
        if not self.preview_82:
            return (), False
        if not can_read(work):
            return (), True
        states = self._states_by_work.get(work, ())
        visible = tuple(sorted(state for state in states if can_read(state)))
        return visible, len(visible) != len(states)

    def index_bindings(self, holder, path, lines):
        """Record declared locators only. A comparison does not inspect the realization."""
        sites, inferred = set(), False
        for no, text in self.structured_bullets(path, 'Bindings', lines):
            if match := re.match(r'binds:\s+`([^`]+)`', text):
                sites.add(match[1])
            elif re.fullmatch(r'provenance:\s+inferred', text):
                inferred = True
            elif self.preview_82:
                self.err(path, no, 'Expected binds: `<locator>` or provenance: inferred.')
        for site in sites:
            self.bindings[holder].add((site, inferred))

    def index_model(self, *, dependency=False):
        """Index nodes, fields, requirements and rows before checking outgoing references."""
        parsed = []
        specs = os.path.normpath(os.path.join(self.config.get('aim_root', 'aim'), 'specs')) + os.sep
        for path in sorted(self.files):
            if not path.endswith('.aim') or os.path.normpath(path).startswith(specs):
                continue
            try:
                meta, lines, start = frontmatter(self.files[path])
            except FrontmatterError as error:
                self.err(path, error.line, str(error))
                continue
            if meta is None or 'aim' not in meta or 'kind' not in meta:
                self.err(path, 1, "Missing frontmatter with 'aim' and 'kind'.")
            else:
                parsed.append((path, meta, lines, start))
                if meta['kind'][0] == 'intent':
                    self.intents.add(meta['aim'][0])
                    if 'parent' in meta:
                        self.parents[meta['aim'][0]] = meta['parent'][0]
        self.relations = Relations(self, parsed)
        for holder, _, path, block, lines in self.relations.blocks:
            if block == 'Bindings':
                self.index_bindings(holder, path, lines)
        todo = []
        for path, meta, lines, start in parsed:
            if meta['kind'][0] == 'intent' or meta['kind'][0] in self.relations.by_nature:
                todo += self.read_intent(path, meta, lines, start)
            elif meta['kind'][0] == 'binding':
                for title, _, blocks in sections(lines, start):
                    if title.startswith('Bind: '):
                        holder = canonical_address(meta['aim'][0] + '#' + title[6:])
                        self.index_bindings(holder, path, logical_items(blocks.get(None, []), 'Bindings'))
        self.schema_fields = {}
        for record in self.records.values():
            prefix = record.name + '.' if record.name else ''
            for name, field in record.fields.items():
                self.schema_fields[f'{record.intent}#{prefix}{name}'] = (record.address, field)
        # Resolve types before reading any values, including forward references.
        for record in self.records.values():
            for field in record.fields.values():
                if field.kind not in ('ref', 'reflist') or not field.reference:
                    continue
                address, name = field.target
                if '/' in address:
                    if dependency:
                        continue
                    project, local = self.model_for(field.reference, record.path, field.line)
                    if project is None:
                        continue
                    if name is None:
                        resolved = project.schema_record('', local)
                    elif local in project.schema_fields:
                        resolved = project.schema_fields[local][0]
                    else:
                        continue
                    if resolved not in project.records:
                        continue
                    field.target = (address.partition('/')[0] + '/' + resolved, name)
                    target = project.records[resolved]
                else:
                    target = self.records.get(address)
                if target and field.kind == 'ref':
                    field.target_field = target.fields.get(name)
        for record, blocks in todo:
            self.read_blocks(record, blocks)
        for path, meta, lines, start in parsed:
            if meta['kind'][0] == 'entries':
                self.read_entries(path, meta, lines, start)
        self.apply_entry_defaults()

    def check_actor_upgrade(self, previous):
        """A package or Core change must not silently transfer an existing role to an Agent."""
        old, new = previous.relations, self.relations
        introduced = (new.core_facets - old.core_facets) & new.actors
        used = set().union(*self._performers.values(), *self._authz.values())
        for address, kind in new.nodes.items():
            prior = old.nodes.get(address)
            if prior is None:
                continue
            if prior == kind and kind in introduced:
                # This also catches a standalone package facet with no Core origin.
                source = old.package_facets.get(kind, kind)
                origin = old.types.get(kind) or 'standalone'
                detail = (f'was {source} ({origin}) before the upgrade. '
                          f'Resolve the name conflict with Core {kind} explicitly.')
            elif (address in used and old.endpoint_matches(prior, {'Persona'})
                  and new.endpoint_matches(kind, {'Agent'})):
                detail = ('changed from Persona to Agent. Cannot assume these permissions transfer. '
                          'Review the assignment and Authz.')
            else:
                continue
            self._actor_collisions.add(address)
            self.err('AGENTS.md', 1, f'PACKAGE_FACET_COLLISION: {address} {detail}')

    def run(self, *, previous=None):
        self.index_model()
        counts = self.check_rows()
        self.check_documents()
        self.relations.check()
        self.check_requirements()
        stores, self._states_by_work = check_work_graph(self, canonical_address, RELATION_TOKEN, item_start,
                                                       version_parts)
        if self.preview_82 and previous is not None:
            self.check_actor_upgrade(previous)
        if self.preview_82:
            self.check_reference_targets(stores)
        for path, line, address in self.entry_sources:
            project, local = self.model_for(address, path, line) if self.preview_82 else (self, address)
            if project is None:
                continue
            kind = project.resolve(local)
            if kind == 'unverifiable':
                self.note(path, line, f'The origin {address} lies in another model and is not checked here.')
            elif kind != 'row' and not project.relations.endpoint_matches(
                    project.relations.nodes.get(local), {'Knowledge'}):
                self.err(path, line, f'ORIGIN_UNRESOLVED: {address} does not resolve to a row or Knowledge facet.')
        self.errors = sorted(set(self.errors), key=lambda e: (e[0], e[1]))
        self.notes = list(dict.fromkeys(self.notes))
        return counts


def load(base, *, strict=False):
    def unreadable(error):
        if strict:
            raise error  # An incomplete index cannot establish that an external target is missing.

    files = {}
    try:
        config = model_config(base)
    except FrontmatterError:
        return files  # Checker reports the source line. Never guess a default root.
    root = os.path.normpath(os.path.join(base, config.get('aim_root', 'aim')))
    for folder, children, names in os.walk(root, onerror=unreadable):
        if folder == root and 'specs' in children:
            children.remove('specs')  # Package caches are read separately, never as project nodes.
        for name in names:
            if name.endswith('.aim'):
                full = os.path.join(folder, name)
                try:
                    with open(full, encoding='utf-8') as handle:
                        files[os.path.relpath(full, base)] = handle.read()
                except UnicodeError as error:
                    raise OSError(f'Cannot read {full} as UTF-8: {error}') from error
    return files


def check(base, files=None, *, previous=None, changed_sources=()):
    if files is None:
        try:
            checker = Checker(base, load(base, strict=True))
        except OSError as error:
            checker = Checker(base, {})
            checker.err('AGENTS.md', 1, f'Cannot read the complete model: {error}')
        if not checker.errors and 'aim_version' not in checker.config:
            checker.err('AGENTS.md', 1, 'Missing aim_version. Declare the project version before checking it.')
    else:
        checker = Checker(base, files)
    counts = checker.run(previous=previous)
    if checker.preview_82 and (previous is not None or changed_sources):
        checker.review_sources(previous, changed_sources)
        if previous is not None:
            checker.requirement_impact = compare_shared(previous, checker)
    return checker, counts


def follow_modelrefs(before, staged_files, promotions, *, approved_requirements=None, approved_version=None):
    """Return a copy with typed entry links updated for explicit facet-to-intent moves.

    Pass the original Checker, the project with the other edits already staged, and
    a map of old facet addresses to new namespaces. Never infer moves from names.
    A Record move must retain the linked row's typed key. The helper checks the
    affected links and their history. Review other staged edits separately,
    including changes to proposal marks on target rows. Prose is never scanned.
    For new commitments the caller supplies the exact owner-approved bullets by
    address. A simultaneous upgrade needs the owner-approved target version.
    The checker compares these declarations, but cannot authenticate the approver.
    """
    target = model_config(before.base, staged_files.get('AGENTS.md')).get('aim_version', '')
    current = before.config.get('aim_version', '')
    if version_parts(target) != version_parts(current) and version_parts(target) != version_parts(approved_version or ''):
        raise ValueError(f'Changing aim_version from {current} to {target} requires explicit owner approval.')
    staged, _ = check(before.base, staged_files)
    if not staged.preview_82:
        raise ValueError('Following modelrefs to promoted intents requires AIM 8.2.')
    moves = {canonical_address(old): new for old, new in promotions.items()}
    if len(moves) != len(promotions) or len(set(moves.values())) != len(moves):
        raise ValueError('Each promotion must identify one distinct source and destination.')

    def preserve_confirmation(old, new, source, destination):
        if source not in before.relations.inferred and destination in staged.relations.inferred:
            raise ValueError(f'Cannot move confirmed {old} to inferred {new}.')

    # A sibling facet carries the provenance of its own file, independently of its parent.
    sources = {node: path for node, _, path, _, _ in before.relations.blocks if node in moves}
    destinations = {node: path for node, _, path, _, _ in staged.relations.blocks if node in staged.intents}
    for old, new in moves.items():
        old_type = before.relations.nodes.get(old)
        if (not FACET_ADDRESS.fullmatch(old) or not old_type or old in staged.relations.nodes
                or new in before.intents or new not in staged.intents
                or staged.relations.nodes.get(new) != old_type
                or (old_type in before.relations.core_facets) != (old_type in staged.relations.core_facets)
                or before.relations.package_facets.get(old_type) != staged.relations.package_facets.get(old_type)
                or before.relations.types[old_type] != staged.relations.types[old_type]):
            raise ValueError(f'Cannot verify a same-type promotion from {old} to {new}.')
        preserve_confirmation(old, new, sources[old], destinations[new])
        reused = staged.reused_requirements.get(new, [])
        local = [f'{new}#Requirements[{label}]' for intent, label in staged.reqs if intent == new]
        if new in staged.unlabelled_requirements:
            raise ValueError(f'New requirements in {new} need labels for owner approval.')
        if not reused and not local:
            raise ValueError(f'{new} needs an applicable existing requirement or owner approval for a new one.')
        for address, _, _ in reused:
            original = before.confirmed_requirement(address)
            if not original or original != staged.confirmed_requirement(address):
                raise ValueError(f'Cannot reuse {address} without an unchanged, confirmed source.')
        for address in local:
            bullet = staged.confirmed_requirement(address)
            if not bullet or (approved_requirements or {}).get(address) != bullet:
                raise ValueError(f'Owner approval required for {address}.')

    def affected_links(project):
        # Match the containing entry, field and list position independently of paths and line numbers.
        affected = set(moves) | set(moves.values())
        for record in project.records.values():
            holder = moves.get(record.address, record.address)
            for row in record.rows.values():
                if not row.entry:
                    continue
                positions = defaultdict(int)
                for link in row.links:
                    field, address = link['field'], link['address']
                    if link['model'] and record.fields[field].arg == 'Requirement':
                        continue  # A requirement address never names a promoted facet.
                    positions[field] += 1
                    target = ROW_ADDRESS.fullmatch(address)
                    node = target[1] if target else canonical_address(address)
                    if node in affected:
                        new = moves.get(node, node) + (f'[{target[2]}]' if target else '')
                        yield (holder, row.key, field, positions[field]), (row, link, new)

    pending = dict(affected_links(before))
    originals, edits = {}, {}
    for location, (row, link, new) in affected_links(staged):
        if location not in pending:
            raise ValueError(f'Unexpected typed link at {row.address}.{link["field"]}.')
        source, prior, expected = pending.pop(location)
        address = prior['address']
        preserve_confirmation(source.address, row.address, source.path, row.path)
        if source.path not in originals:
            originals[source.path] = before.files[source.path].split('\n')
        if row.path not in edits:
            edits[row.path] = staged_files[row.path].split('\n')
        original_line = originals[source.path][prior['line'] - 1]
        updated = original_line.replace(f'](aim:{address})', f'](aim:{expected})', 1)
        index = link['line'] - 1
        if (new != expected or link['model'] != prior['model']
                or edits[row.path][index] not in (original_line, updated)
                or row.origin != source.origin
                or row.list_origins.get(link['field']) != source.list_origins.get(prior['field'])):
            raise ValueError(f'Changed typed link or origin at {source.address}.{prior["field"]}.')
        if not prior['model']:
            original, moved = before.find_row(address), staged.find_row(expected)
            if not original or not moved:
                raise ValueError(f'Cannot verify the same row for {address} and {expected}.')
            preserve_confirmation(address, expected, original.path, moved.path)
            old_key, new_key = original.record.key, moved.record.key
            if (old_key.name != new_key.name
                    or old_key.source_value(original.key) != new_key.source_value(moved.key)):
                raise ValueError(f'The key of {address} changed during promotion.')
        edits[row.path][index] = updated
    if pending:
        source, prior, _ = next(iter(pending.values()))
        raise ValueError(f'Missing typed link at {source.address}.{prior["field"]}.')

    result = dict(staged_files)
    result.update({path: '\n'.join(lines) for path, lines in edits.items()})
    checked, _ = check(before.base, result, previous=before)
    if checked.errors:
        raise ValueError(f'Invalid promotion: {checked.errors[0][2]}')
    return result


def report_notes(checker, notes, side=''):
    label = f' ({side})' if side else ''
    for path, line, message in checker.notes:
        if notes or message.startswith('UNKNOWN_FIELD_TYPE:') or (
                checker.preview_82 and message.startswith(('MODEL_UNVERIFIABLE:', 'PACKAGE_FALLBACK:', 'STALE_SOURCE:',
                                                           'Cannot verify the deprecated Imports alias',
                                                           'Cannot verify the provider binding for Requires alias',
                                                           'Optional View actions require software'))):
            print(f'  note{label} {path}:{line}: {message}')


def report(base, notes, *, previous=None, details=False):
    checker, (entries, stated, links) = check(base, previous=previous)
    name = os.path.basename(os.path.normpath(base))
    if previous is not None and not checker.preview_82 and not checker.errors:
        print(f'{name}: --against requires an AIM 8.2 target model.', file=sys.stderr)
        return False
    if not checker.files and not checker.errors:
        print(f'{name}: no .aim files under {os.path.join(base, checker.config.get("aim_root", "aim"))}')
        return False
    for path, line, message in checker.errors:
        print(f'{os.path.join(base, path)}:{line}: {message}')
    if not checker.errors:
        counts = ((entries, 'entry', 'entries'), (stated, 'stated row', 'stated rows'),
                  (links, 'typed link', 'typed links'), (len(checker.relations.statements), 'relation', 'relations'),
                  (checker.proposed, 'proposed line', 'proposed lines'))
        if checker.preview_82:
            unchecked = sum(msg.startswith('MODEL_UNVERIFIABLE:') for _, _, msg in checker.notes)
            if unchecked:
                counts += ((unchecked, 'unchecked external reference', 'unchecked external references'),)
            fallbacks = sum(msg.startswith('PACKAGE_FALLBACK:') for _, _, msg in checker.notes)
            if fallbacks:
                counts += ((fallbacks, 'package fallback notice', 'package fallback notices'),)
        print(f'{name}: data, requirement, relation and selected work-link checks passed. '
              + ', '.join(f'{n} {one if n == 1 else many}' for n, one, many in counts) + '.')
    if checker.requirement_impact:
        print_impact(checker.requirement_impact, details)
    if previous is not None:
        report_notes(previous, notes, 'previous')
    report_notes(checker, notes, 'current' if previous is not None else '')
    return not checker.errors


# ---- self-test: break the examples in memory and expect each error ---------------------------

def self_test(root):
    def sub(path, old, new, count=1):
        def change(files):
            assert old in files[path], f'{old!r} not in {path}'
            files[path] = files[path].replace(old, new, count)
        return change

    def add(path, content):
        return lambda files: files.__setitem__(path, content)

    def drop_entry(path, heading):
        def change(files):
            before, _, after = files[path].partition(heading)
            assert after, heading
            nxt = after.find('\n## ')
            files[path] = before + (after[nxt + 1:] if nxt >= 0 else '')
        return change

    def both(*changes):
        return lambda files: [change(files) for change in changes]

    journal = 'aim/diary/diary.DiaryEntry.entries.aim'
    minutes = 'aim/board/board.2026-11-28.entries.aim'
    notes = 'aim/scheduling/scheduling.ContextNote.entries.aim'
    incident = 'aim/incidents/incidents.2026-11-17-checkout.entries.aim'
    december = ('---\naim: board\nkind: entries\nsubject: "board#Record:Meeting[2026-12-12]"\n---\n\n# Board meeting, 12 December 2026\n\n'
                '## Meeting: 2026-12-12\n\n- date: 2026-12-12\n- chair: [Anna](aim:board#Record:Person[Anna])\n')
    decision = '## Decision: 2026-11-28-1\n\n- meeting: [28 November](aim:board#Record:Meeting[2026-11-28])\n\n### Text: body\n\nThe launch moves to 1 March.\n\n'
    pair = ''.join(f'\n## Decision: x{a}\n\n- meeting: [12 December](aim:board#Record:Meeting[2026-12-12])\n- replaces: [other](aim:board#Record:Decision[x{b}])\n\n### Text: body\n\nNames only the other.\n'
                   for a, b in ((1, 2), (2, 1)))
    cases = [
        ('diary', 'the mood link replaced by the link to Anna', sub(journal, '[Calm](aim:diary#Record:Mood[calm])', '[Anna](aim:diary#Record:Person[Anna])'),
         "'mood' must link to diary#Record:Mood, got diary#Record:Person."),
        ('diary', 'an entry deleted while another links to it', drop_entry(journal, '## DiaryEntry: 2026-11-21'),
         "'followsUpOn' points to missing diary#Record:DiaryEntry[2026-11-21]."),
        ('diary', 'a proposed mention confirmed', sub(journal, 'Person[Anna]) — from: proposed by Claude, 2026-11-28', 'Person[Anna]) — from: Mia, 2026-12-01, proposed by Claude, 2026-11-28'),
         ('valid', 1)),
        ('diary', 'a link to a missing stated row', sub(journal, 'Mood[calm]', 'Mood[sad]'), "'mood' points to missing diary#Record:Mood[sad]."),
        ('diary', 'a duplicate stated key', sub('aim/diary/diary.aim', '- **restless**', '- **calm**'), 'Duplicate stated key diary#Record:Mood[calm].'),
        ('diary', 'the retired key line in the header', sub(journal, 'kind: entries\n', 'kind: entries\nkey: id\n'), "Remove 'key' from the frontmatter."),
        ('diary', 'a second trailer on one line', sub(journal, '— from: proposed by Claude, 2026-11-28', '— from: Mia — from: proposed'), 'Expected one origin trailer'),
        ('diary', 'Rows together with Entries', add('aim/diary/diary.Mood.entries.aim', '---\naim: diary\nkind: entries\nrecord: "diary#Record:Mood"\n---\n\n# Moods\n\n## Mood: glad\n\n- label: Glad\n- order: 3\n'),
         'diary#Record:Mood has Rows and takes no Entries.'),
        ('board', 'an action of another meeting that follows a decision here', both(add('aim/board/board.2026-12-12.entries.aim', december),
            sub(minutes, '## Action: 2026-11-28-a1 — from: proposed by Claude, 2026-11-28\n\n- meeting: [28 November](aim:board#Record:Meeting[2026-11-28])',
                '## Action: 2026-12-12-a1\n\n- meeting: [12 December](aim:board#Record:Meeting[2026-12-12])')),
         'board#Record:Action[2026-12-12-a1] does not belong to this document.'),
        ('board', 'two entries that name only each other', both(add('aim/board/board.2026-12-12.entries.aim', december), lambda files: files.__setitem__(minutes, files[minutes] + pair)),
         ['board#Record:Decision[x1] does not belong to this document.', 'board#Record:Decision[x2] does not belong to this document.', 'replaces itself through a chain']),
        ('board', 'the decision moved into a list', both(sub(minutes, decision, ''), add('aim/board/board.Decision.entries.aim', '---\naim: board\nkind: entries\nrecord: "board#Record:Decision"\n---\n\n# Decisions\n\n' + decision)),
         ('valid', 0)),
        ('scheduling', 'a cited entry deleted', both(drop_entry(notes, '## ContextNote: OvernightShift'),),
         'The source scheduling#Record:ContextNote[OvernightShift] does not resolve'),
        ('scheduling', 'an Operation address in explainsRequirement', sub(notes, 'aim:scheduling#Requirements[OVERNIGHT-DATE]', 'aim:scheduling#Operation:ListShiftsForDate'),
         "'explainsRequirement' must link to a Requirement"),
        ('scheduling', 'a requirement addressed by position', sub(notes, 'Requirements[OVERNIGHT-DATE]', 'Requirements[1]'), 'needs a label'),
        ('incidents', 'a tampered fingerprint', lambda files: files.__setitem__(incident, re.sub(r'sha256:[0-9a-f]{4}', 'sha256:0000', files[incident])), 'no longer fits its fingerprint'),
        ('incidents', 'quoted words that are not there', sub(incident, 'at "The pool is full"', 'at "The pool was empty"'), 'the quoted words are not in incidents#Record:Observation[checkout-2].'),
        ('incidents', 'quoted words that are not in the file', sub(incident, 'at "remaining connection slots are reserved"', 'at "out of memory"'), 'the quoted words are not in incidents#Record:Exhibit[db-log].'),
        ('incidents', 'a length of time without a known unit', sub('aim/incidents/incidents.aim', 'answerWithin: 15 minutes', 'answerWithin: 15 moments'), 'is not a length of time'),
        ('incidents', 'a (should) without a label', sub('aim/incidents/incidents.aim', '- **POOL-ALERT** (should)', '- (should)'), 'The mark (should) needs a requirement with a label.'),
        ('incidents', 'a source row that does not exist', sub('aim/incidents/incidents.aim', 'Incident[2026-11-17-checkout]]', 'Incident[2026-11-18-search]]'), 'does not resolve to a Knowledge facet, a requirement, an Event or a row.'),
        ('claims', "an 'over' that names a must", sub('aim/claims/claims.aim', 'Every line of a claim has a receipt.', 'Every line of a claim has a receipt — over [claims#Requirements[FAIR]]'),
         'A "must" never gives way.'),
        ('claims', "an 'over' on a must", sub('aim/claims/claims.aim', 'is the sum of its lines.', 'is the sum of its lines — over [claims#Requirements[RECEIPTS]]', 1), 'Only "should" requirements are ranked.'),
    ]
    failed = 0
    for name, what, change, expected in cases:
        base = os.path.join(root, name)
        files = load(base)
        before, _ = check(base, dict(files))
        change(files)
        checker, _ = check(base, files)
        messages = [message for _, _, message in checker.errors]
        if isinstance(expected, tuple):
            ok = not messages and before.proposed - checker.proposed == expected[1]
        else:
            ok = all(any(want in message for message in messages) for want in ([expected] if isinstance(expected, str) else expected))
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {what}")
        if not ok:
            print(f'     expected {expected!r}, got {messages!r}')
    print(f'{len(cases) - failed} of {len(cases)} self-tests passed.')
    return not failed


def facet_self_test(root):
    """Exercise the data checks without relying on exhibit files or a downloaded package."""
    bootstrap = '---\npackages: [archive]\norigins:\n  Evidence: Record\n---\n'
    package = ('---\naim: archive\nkind: package\n---\n## Facet: Evidence\n### Origin\n- `Record`\n'
               '### Summary\nA recorded exhibit.\n')
    intent = ('---\naim: demo\nkind: intent\nnature: subject\n---\n'
              '## Result: Brief\n## Record: Note\n### Schema\n```schema\nid: string required unique key\n```\n'
              '## Evidence: Exhibit\n### Schema\n```schema\nid: string required unique key\n'
              'title: string required\nprevious: ref(demo#Exhibit.id)\nothers: list(demo#Exhibit)\n'
              'source: modelref(Record)\nproof: modelref(Evidence)\nresult: modelref(Result)\n```\n')
    entries = ('---\naim: demo\nkind: entries\nrecord: demo#Evidence:Exhibit\n---\n'
               '## Exhibit: a\n- title: First\n## Exhibit: b\n- title: Second\n'
               '- previous: [a](aim:demo#Evidence:Exhibit[a])\n- others:\n  - [a](aim:demo#Evidence:Exhibit[a])\n'
               '- source: [exhibit](aim:demo#Evidence:Exhibit)\n- proof: [proof](aim:demo#Evidence:Exhibit)\n'
               '- result: [brief](aim:demo#Result:Brief)\n')

    def run(model=intent, rows=entries, config=bootstrap, available=True, error=None):
        files = {'AGENTS.md': config, 'aim/demo/demo.aim': model, 'aim/demo/demo.Exhibit.entries.aim': rows}
        if available:
            files['aim/specs/packages/archive.aim'] = package
        checker, counts = check(root, files)
        if error:
            return any(error in message for _, _, message in checker.errors)
        fallback = any(message.startswith('PACKAGE_FALLBACK:') for _, _, message in checker.notes)
        return not checker.errors and counts == (2, 0, 5) and fallback == (not available)

    other = entries.replace('[proof](aim:demo#Evidence:Exhibit)', '[note](aim:demo#Record:Note)')
    alias = bootstrap.replace('origins:', 'aliases:\n  Proof: archive.Evidence\norigins:')
    cases = {
        'Record-origin Entries, typed links, lists and modelrefs': run(),
        'an alias preserves the facet origin and address': run(intent.replace('Evidence', 'Proof'),
                                                              entries.replace('Evidence', 'Proof'), alias),
        'a loaded specialization rejects a plain Record': run(rows=other, error='must link to a facet of type Evidence'),
        'a cached specialization falls back to Record': run(rows=other, available=False),
        'the declared facet type is required in record': run(rows=entries.replace('#Evidence:', '#Record:', 1),
                                                             error='ADDRESS_TYPE_MISMATCH'),
        'a document may have a Record-origin subject': run(rows=entries.replace('record: demo#Evidence:Exhibit',
                                                                                'subject: demo#Evidence:Exhibit[a]')),
        'a qualified entry heading keeps the declared type': run(rows=entries.replace('## Exhibit:', '## demo#Evidence:Exhibit:')),
        'a Result cannot supply Entries': run(rows=entries.replace('demo#Evidence:Exhibit', 'demo#Result:Brief', 1),
                                               error='which is no Record'),
        'a missing row is detected': run(rows=entries.replace('Exhibit[a]', 'Exhibit[x]', 1),
                                         error='points to missing demo#Evidence:Exhibit[x]'),
        'a required field is checked': run(rows=entries.replace('- title: First', ''), error="lacks the required field 'title'"),
        'a scalar alias keeps its value checks': run(model=intent.replace('title: string', 'title: int'), error='not an integer'),
        'Record and Evidence must have distinct names': run(model=intent.replace('Record: Note', 'Record: Exhibit'),
                                                            error='under the same origin'),
        'a Result reference reads an old Output address': run(rows=entries.replace('#Result:', '#Output:')),
        'an old Output reference reads a Result address': run(model=intent.replace('Result', 'Output')),
        'a Result reference rejects a Record': run(rows=entries.replace('#Result:Brief', '#Record:Note'),
                                                   error='must link to a facet of type Result'),
    }
    for what, passed in cases.items():
        print(f"{'ok  ' if passed else 'FAIL'} facets: {what}")
    print(f'{sum(cases.values())} of {len(cases)} facet self-tests passed.')
    return all(cases.values())


def relation_self_test(root):
    base = os.path.join(root, 'nasa')
    files = load(base)
    directorate = 'aim/nasa/esdmd/nasa.esdmd.aim'
    lifecycle = 'aim/nasa/esdmd/artemis3/lifecycle/nasa.esdmd.artemis3.lifecycle.aim'
    point = 'nasa.esdmd.artemis3.lifecycle#Operation:KeyDecisionPoint'
    holder = 'nasa.esdmd'
    match = (holder, 'responsible-for', point, '')
    line = f'- [responsible-for](aim:{point})'
    with open(os.path.join(base, 'AGENTS.md'), encoding='utf-8') as handle:
        bootstrap = handle.read()

    def in_directorate(line):
        return files[directorate].replace('## Relations\n', f'## Relations\n\n{line}\n', 1)

    def run(changes=None):
        current, _ = check(base, {**files, **(changes or {})})
        errors = [message for _, _, message in current.errors]
        notes = [message for _, _, message in current.notes]
        return current.relations, errors, notes

    def has(messages, diagnostic):
        return any(message.startswith(diagnostic + ':') for message in messages)

    model, errors, notes = run()
    same_pair = (f'[invokes](aim:{point})' in files[directorate]
                 and match in model.outbound(holder) and not errors
                 and not has(notes, 'RELATION_RESTATES_LINK'))
    _, errors, notes = run({directorate: in_directorate(line)})
    actual_duplicate = not errors and has(notes, 'RELATION_RESTATES_LINK')
    _, errors, _ = run({directorate: in_directorate(f'- [member-of](aim:{point})')})
    endpoint_types = has(errors, 'RELATION_ENDPOINT_MISMATCH')

    origin = '\n- [member-of](aim:nasa) — from: proposed by modeller, 2026-12-12\n'
    jpl = 'aim/nasa/jpl/nasa.jpl.aim'
    written = ('nasa.jpl', 'member-of', 'nasa', '')
    proposal = files[jpl] + '\n## Relations\n' + origin
    model, errors, _ = run({jpl: proposal})
    proposed = not errors and written in model.statements and written not in model.outbound('nasa.jpl')
    model, errors, _ = run({jpl: proposal.replace('from: proposed by', 'from: Owner, 2026-12-12, proposed by')})
    confirmed = not errors and written in model.outbound('nasa.jpl')

    declared = bootstrap.replace('packages:\n', 'packages:\n  decision-test: https://example.invalid/decision-test.aim\n', 1)
    package = ('---\naim: decision-test\nkind: package\n---\n# Decision tests\n\n'
               '## Relation: DecidedBy\n### Origin\n- `responsible-for` reversed\n'
               '### Summary\nWho answers for the decision.\n### From\n- `Operation`\n### To\n- `Organisation`\n')
    operation = '## Operation: KeyDecisionPoint\n\n### Summary\n\nThe directorate decides whether the mission enters development.'
    operation_with_relation = operation + f'\n\n### Relations\n\n- [decided-by](aim:{holder})'
    use = {lifecycle: files[lifecycle].replace(operation, operation_with_relation, 1), 'AGENTS.md': declared}
    direction = (point, 'decided-by', holder, '')
    path = 'aim/specs/packages/decision-test.aim'
    model, errors, notes = run({**use, path: package})
    reversed_package = not errors and direction in model.statements and not has(notes, 'PACKAGE_FALLBACK')
    model, errors, notes = run(use)
    fallback = (not errors and direction in model.statements
                and 'PACKAGE_FALLBACK: related to — decided-by.' in notes)
    cached = declared.replace('origins:\n', 'origins:\n  DecidedBy: responsible-for reversed\n', 1)
    model, errors, notes = run({**use, 'AGENTS.md': cached})
    reverse_fallback = (not errors and direction in model.statements
                        and 'PACKAGE_FALLBACK: answered for by — decided-by.' in notes)
    _, errors, _ = run({**use, path: package.replace('- `Operation`', '- `Result`')
                       .replace('- `Organisation`', '- `Knowledge`')})
    narrowing = has(errors, 'RELATION_ORIGIN_WIDENED')

    identity = {directorate: in_directorate(f'- [same-as](aim:partner/{holder})')}
    _, errors, notes = run({**identity, 'AGENTS.md': bootstrap.replace('origins:\n', 'models:\n  partner: ../nasa\norigins:\n', 1)})
    available_organisation = not errors and not has(notes, 'MODEL_UNVERIFIABLE')
    _, errors, notes = run({**identity, 'AGENTS.md': bootstrap.replace('origins:\n', 'models:\n  partner: https://example.invalid\norigins:\n', 1)})
    unavailable_organisation = not errors and has(notes, 'MODEL_UNVERIFIABLE')

    row_holder = 'nasa.esdmd.artemis3.lifecycle#Record:ReviewLink'
    target = 'nasa.esdmd.artemis3.lifecycle#Record:Review'
    schema = ('\n\n## Record: ReviewLink\n\n### Summary\n\nA row linked to a review.\n'
              '\n### Schema\n\n```schema\nreviewId: ref(nasa.esdmd.artemis3.lifecycle#Review.id) relation(about)\n```\n')
    model, errors, notes = run({lifecycle: files[lifecycle] + schema + f'\n### Relations\n\n- [about](aim:{target})\n'})
    record_ref = not errors and (row_holder, 'about', target, '') in model.statements and has(notes, 'RELATION_RESTATES_LINK')
    _, errors, _ = run({lifecycle: files[lifecycle] + schema.replace('ref(nasa.esdmd.artemis3.lifecycle#Review.id)', 'modelref(Record)')})
    modelref = has(errors, 'RELATION_MISPLACED')

    chain = ('\n\n## Organisation: TestTeam\n### Relations\n- [member-of](aim:nasa#Organisation:TestDivision)\n'
             '## Organisation: TestDivision\n### Relations\n- [member-of](aim:nasa)\n')
    nasa = 'aim/nasa/nasa.aim'
    model, errors, _ = run({nasa: files[nasa] + chain})
    no_inference = not errors and [r[2] for r in model.outbound('nasa#Organisation:TestTeam')] == ['nasa#Organisation:TestDivision']
    cases = {
        'the same work and relation endpoints are allowed': same_pair,
        'a repeated written relation gets a note': actual_duplicate,
        'a membership relation requires an Organisation target': endpoint_types,
        'a proposed relation stays out of confirmed context': proposed,
        'the confirmed trailer keeps a relation in context': confirmed,
        'a package cannot widen reversed endpoint types': narrowing,
        'a reversed package relation keeps its holder and target': reversed_package,
        'a missing package keeps a generic relation': fallback,
        'a cached reversed origin uses its inverse label': reverse_fallback,
        'same-as reaches an Organisation in a declared model': available_organisation,
        'a missing target model is unverifiable': unavailable_organisation,
        'a Record reference supplies an explicit relation': record_ref,
        'modelref takes no relation modifier': modelref,
        'membership is not inferred through a chain': no_inference,
    }
    for what, passed in cases.items():
        print(f"{'ok  ' if passed else 'FAIL'} nasa relations: {what}")
    print(f'{sum(cases.values())} of {len(cases)} relation self-tests passed.')
    return all(cases.values())


def main(argv):
    root = os.path.dirname(os.path.abspath(__file__))
    if '--self-test' in argv:
        return 0 if all((self_test(root), facet_self_test(root), relation_self_test(root))) else 1
    notes = '--notes' in argv
    dirs = [arg for arg in argv if not arg.startswith('--')] or [os.path.join(root, name) for name in EXAMPLES]
    if '--against' in argv:
        if len(dirs) != 2:
            print('Usage: check.py --against OLD NEW [--details]', file=sys.stderr)
            return 2
        previous, _ = check(dirs[0])
        if not previous.files or previous.errors:
            for path, number, problem in previous.errors:
                print(f'{os.path.join(dirs[0], path)}:{number}: {problem}', file=sys.stderr)
            print(f'Cannot compare against {dirs[0]}: expected a valid earlier model.', file=sys.stderr)
            return 1
        return 0 if report(dirs[1], notes, previous=previous, details='--details' in argv) else 1
    return 0 if all([report(base, notes) for base in dirs]) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
