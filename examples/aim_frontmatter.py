"""Small, string-preserving YAML reader for the offline example checker.

Read block/flow mappings and sequences, quoted and plain scalars and block
strings. Never construct objects, resolve aliases, merge maps, coerce version
numbers or recover a partial declaration after a parse error.
"""
import json
import re


class FrontmatterError(ValueError):
    def __init__(self, line, reason):
        super().__init__(f'Invalid or unsupported YAML frontmatter: {reason}.')
        self.line = line


_MARKER = re.compile(r'---(?:[ \t]+#.*)?[ \t]*')
_STRING_TAG = re.compile(r'(?:!!str|!<tag:yaml.org,2002:str>)(?=[ \t]|$)')
_BLOCK = re.compile(r'([|>])(?:[+-]?([1-9]?)|([1-9])[+-]?)(?:[ \t]+#.*)?[ \t]*')
_SEQUENCE = re.compile(r'-(?=[ \t]|$)')
_PLAIN_END = re.compile(r'(?<!\S)#|:(?=[ \t]|$)')
_FLOW_END = re.compile(r'(?<!\S)#|:(?=[ \t,\[\]{}]|$)|[,\[\]{}]')
_INVALID = re.compile(r'[\x00-\x08\x0b-\x1f\ud800-\udfff]')


class _Reader:
    def __init__(self, lines, start, end):
        self.lines, self.line, self.end = lines, start, end
        self.locations = {}
        self.advance()

    def fail(self, reason):
        raise FrontmatterError(self.line, reason)

    def advance(self):
        """Move to the next content line. self.line is also the next zero-based index."""
        while self.line < self.end:
            raw = self.lines[self.line]
            self.line += 1
            self.rest = raw.lstrip(' ')
            if self.rest and not self.rest.startswith('#'):
                self.indent = len(raw) - len(self.rest)
                if self.rest.startswith('\t') or _INVALID.search(raw):
                    self.fail('unexpected tab or control character')
                return
        self.rest, self.indent = '', -1

    def consume(self, n):
        tail = self.rest[n:]
        self.rest = tail.lstrip(' \t')
        if tail != self.rest and self.rest.startswith('#'):
            self.rest = ''

    def string_tag(self):
        tag = _STRING_TAG.match(self.rest)
        if tag:
            self.consume(tag.end())
            if _STRING_TAG.match(self.rest):
                self.fail('multiple tags on one scalar')
        return bool(tag)

    def scalar(self, flow=False):
        self.string_tag()
        raw = self.rest
        if raw.startswith('"'):
            try:
                value, size = json.JSONDecoder().raw_decode(raw)
            except ValueError:
                self.fail('bad double-quoted string or unsupported escape')
        elif raw.startswith("'"):
            match = re.match(r"'((?:[^']|'')*)'", raw)
            if not match:
                self.fail('unterminated single-quoted string')
            value, size = match[1].replace("''", "'"), match.end()
        else:
            if not raw or raw[0] in '!&*|>{}[],#%@`' or re.match(r'[-?:](?=[ \t]|$)', raw):
                self.fail('expected a scalar (tags other than !!str, anchors and aliases are unsupported)')
            stop = (_FLOW_END if flow else _PLAIN_END).search(raw)
            value = raw[:stop.start() if stop else None].rstrip(' \t')
            size = len(value)
        if _INVALID.search(value):
            self.fail('invalid character in string')
        self.consume(size)
        return value

    def key(self, result, depth, flow=False):
        raw = self.rest
        name = self.scalar(flow)
        if not name or name == '<<' or not self.rest.startswith(':'):
            self.fail('expected a mapping key followed by a colon (merges are unsupported)')
        if raw[0] not in "'\"!" and re.search(r'[:\[\]{}]', name):
            self.fail('quote mapping keys containing colons or brackets')
        if name in result:
            self.fail(f'duplicate key {name!r}')
        if not depth:
            self.locations[name] = self.line
        self.consume(1)
        return name

    def flow(self, depth):
        """Consume exactly one flow collection, including quoted paths and comments."""
        if depth > 32:
            self.fail('collections nested too deeply')
        mapping = self.rest[0] == '{'
        result, close = ({}, '}') if mapping else ([], ']')
        self.consume(1)
        first = True
        while True:
            if not self.rest:
                self.advance()
            if self.rest.startswith(close):
                self.consume(1)
                return result
            if not first:
                if not self.rest.startswith(','):
                    self.fail(f'expected a comma or {close!r}')
                self.consume(1)
                first = True
                continue
            if mapping:
                key = self.key(result, depth, flow=True)
                if not self.rest:
                    self.advance()
            if self.rest.startswith(('[', '{')):
                value = self.flow(depth + 1)
            else:
                value = self.scalar(flow=True)
            if mapping:
                result[key] = value
            else:
                result.append(value)
            first = False

    def block_string(self, indent):
        header = _BLOCK.fullmatch(self.rest)
        if not header:
            self.fail('malformed block scalar header')
        width = int(header[2] or header[3] or 0)
        margin = indent + width if width else None
        parts = []
        while self.line < self.end:
            raw = self.lines[self.line]
            if raw.strip():
                spaces = len(raw) - len(raw.lstrip(' '))
                if spaces <= indent:
                    break
                if margin is None:
                    margin = spaces
                if spaces < margin and raw.lstrip(' ').startswith('#'):
                    break
                if spaces < margin or _INVALID.search(raw):
                    raise FrontmatterError(self.line + 1, 'invalid block scalar content or indentation')
            self.line += 1
            parts.append(raw[margin:] if margin else '')
        self.advance()
        # AIM reads tokens such as provenance and version without the final line break.
        value = '\n'.join(parts).rstrip('\n')
        if header[1] == '>':
            value = re.sub(r'(?<=\S)\n(?=\S)', ' ', value)
        return value

    def value(self, indent, depth, sequence=False):
        line = self.line
        tagged = self.string_tag()
        if not self.rest:
            self.advance()
            # YAML permits the dashes of a sequence to align with its mapping key.
            if self.indent > indent or (self.indent == indent and not sequence and _SEQUENCE.match(self.rest)):
                if tagged and _STRING_TAG.match(self.rest):
                    self.fail('multiple tags on one scalar')
                value = self.block(depth)
            else:
                value = ''
        elif self.rest.startswith(('|', '>')):
            value = self.block_string(indent)
        else:
            value = self.flow(depth) if self.rest.startswith(('[', '{')) else self.scalar()
            if self.rest:
                self.fail('unexpected text after value')
            self.advance()
        if tagged and not isinstance(value, str):
            raise FrontmatterError(line, '!!str requires a scalar')
        return value

    def block(self, depth=0):
        if depth > 32:
            self.fail('collections nested too deeply')
        indent = self.indent
        sequence = bool(_SEQUENCE.match(self.rest))
        if not sequence:
            # A scalar can also start on an indented line below its key.
            saved = self.rest
            self.string_tag()
            if self.rest and self.rest[0] not in '[{|>':
                self.scalar()
            mapping = self.rest.startswith(':')
            self.rest = saved
            if not mapping:
                return self.value(indent, depth)
        result = [] if sequence else {}
        while self.indent == indent:
            if sequence:
                if not _SEQUENCE.match(self.rest):
                    break
                self.consume(1)
                result.append(self.value(indent, depth + 1, sequence=True))
            else:
                name = self.key(result, depth)
                result[name] = self.value(indent, depth + 1)
        return result


def frontmatter_scalar(value):
    """Read an individual scalar with the same quoting and comment rules as a header."""
    reader = _Reader([value.strip()], 0, 1)
    if not reader.rest:
        return ''
    result = reader.scalar()
    if reader.rest:
        reader.fail('unexpected text after scalar')
    return result


def frontmatter(text):
    """Return each top-level value and its key line, the physical lines and body offset."""
    lines = text.removeprefix('\ufeff').replace('\r\n', '\n').replace('\r', '\n').split('\n')
    start = next((i for i, line in enumerate(lines) if line.strip()), 0)
    opening = lines[start].lstrip(' ')
    if not _MARKER.fullmatch(opening):
        if opening.startswith(('--- ', '---\t', '---#', '%YAML ')):
            raise FrontmatterError(start + 1, "expected an opening '---' on its own line")
        return None, lines, 0
    end = next((i for i in range(start + 1, len(lines)) if _MARKER.fullmatch(lines[i])), None)
    if end is None:
        raise FrontmatterError(start + 1, "missing closing '---'")
    reader = _Reader(lines, start + 1, end)
    values = reader.block() if reader.rest else {}
    if reader.rest or not isinstance(values, dict):
        reader.fail('expected one top-level mapping')
    meta = {key: (value, reader.locations[key]) for key, value in values.items()}
    for key in ('aim', 'kind', 'nature', 'parent', 'record', 'subject', 'version', 'provenance'):
        if key in meta:
            value, line = meta[key]
            if not isinstance(value, str) or not value or '\n' in value:
                raise FrontmatterError(line, f'{key!r} requires a single scalar')
            if key == 'provenance' and value not in ('inferred', 'confirmed'):
                raise FrontmatterError(line, "provenance must be 'inferred' or 'confirmed'")
    return meta, lines, end + 1
