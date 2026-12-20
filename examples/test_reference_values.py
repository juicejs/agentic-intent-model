"""AIM 8.2 matches a present reference against one row by typed value."""
import json
import unittest
from pathlib import Path
from urllib.parse import quote

if __package__:
    from .check import check, load
else:
    from check import check, load


MODEL = 'aim/team/team.aim'
ENTRIES = 'aim/team/team.Task.entries.aim'
EXAMPLES = Path(__file__).resolve().parent


def lookup(kind, values, reference=None, *, entry=False, key=False):
    """None leaves a field unstated. An empty string is a supplied literal."""
    schema = (f'code: {kind} required unique key' if key else
              f'id: string required unique key\ncode: {kind} unique')
    body = ('---\naim: team\nkind: intent\nnature: subject\n---\n# Team\n'
            '## Summary\nAssign tasks.\n## Requirements\n- **ASSIGN** — Identify the assignee.\n'
            '## Record: Member\n### Summary\nMembers.\n### Schema\n'
            f'```schema\n{schema}\n```\n### Rows\n')
    for i, value in enumerate(values):
        row_id = json.dumps(value) if key else f'member{i}'
        body += f'- **{row_id}**\n'
        if not key and value is not None:
            body += f'  - code: {json.dumps(value)}\n'
    body += ('## Record: Task\n### Summary\nAssignments.\n### Schema\n```schema\n'
             'id: string required unique key\nassignee: ref(team#Member.code)\n```\n')
    files = {'AGENTS.md': '---\naim_version: "8.2"\n---\n'}
    if reference is not None:
        bullet = f'- assignee: {json.dumps(reference)}\n'
        if entry:
            files[ENTRIES] = ('---\naim: team\nkind: entries\nrecord: team#Record:Task\n---\n'
                              '# Assignments\n## Task: first\n' + bullet)
        else:
            body += '### Rows\n- **first**\n  ' + bullet
    files[MODEL] = body
    return check(Path(__file__).parent, files)[0]


class SchemaReferences(unittest.TestCase):
    def schema(self, declaration, *, kind='integer', version='8.2', extra=''):
        files = lookup(kind, []).files.copy()
        files['AGENTS.md'] = f'---\naim_version: "{version}"\n---\n'
        files[MODEL] = files[MODEL].replace('assignee: ref(team#Member.code)', 'assignee: ' + declaration) + extra
        return check(EXAMPLES, files)[0]

    def test_explicit_scalar_must_match_even_without_rows(self):
        for kind, scalar in [('integer', 'integer'), ('integer', 'int'), ('int', 'integer'),
                             ('decimal', 'float'), ('string', 'uuid')]:
            with self.subTest(kind=kind, scalar=scalar):
                model = self.schema(f'{scalar} required ref(team#Member.code)', kind=kind)
                self.assertEqual(model.errors, [])
        wrong = 'string required ref(team#Member.code)'
        model = self.schema(wrong)
        self.assertEqual(len(model.errors), 1, model.errors)
        path, line, message = model.errors[0]
        self.assertEqual(model.files[path].splitlines()[line - 1], 'assignee: ' + wrong)
        self.assertIn('REF_TYPE_MISMATCH', message)
        self.assertIn('integer', message)
        self.assertEqual(self.schema(wrong, version='8.1').errors, [])

    def test_type_checks_reach_list_items_and_map_values(self):
        for declaration in ('list(decmial)', 'map(decmial)', 'list(map(decmial))',
                            'map(ref(team#Member.code), list(map(list(decmial))))'):
            with self.subTest(declaration=declaration):
                model = self.schema(declaration)
                self.assertEqual(len(model.errors), 1, model.errors)
                self.assertIn("UNKNOWN_FIELD_TYPE: 'decmial'", model.errors[0][2])
                self.assertIn("Did you mean 'decimal'?", model.errors[0][2])
                self.assertEqual(self.schema(declaration.replace('decmial', 'float')).errors, [])
                self.assertEqual(self.schema(declaration, version='8.1').errors, [])

    def test_core_examples_and_record_list_follow_the_endpoint_table(self):
        spec = (EXAMPLES.parent / 'specification.md').read_text(encoding='utf-8')
        row = next(line for line in spec.splitlines() if line.startswith('| `refs` |'))
        source, target = (cell.strip() for cell in row.split('|')[2:4])
        self.assertEqual(source, 'schema field')
        self.assertIn('Record field', target)
        self.assertIn('list(<Record>)', target)
        for example, edges in [
                ('claims', {('claims#Operation:ApproveClaim', 'Input', 'claimId'): 'claims#Claim.id',
                            ('claims#Event:ClaimApproved', 'Payload', 'claimId'): 'claims#Claim.id'}),
                ('board', {('board#Record:Meeting', 'Schema', 'attendees'): 'board#Record:Person'})]:
            base = EXAMPLES / example
            files = load(base)
            files['AGENTS.md'] = (base / 'AGENTS.md').read_text(encoding='utf-8').replace(
                'aim_version: 8.1', 'aim_version: "8.2"')
            model, _ = check(base, files)
            self.assertEqual(model.errors, [])
            for field, address in edges.items():
                self.assertEqual(model.schema_refs[field], {address})

    def test_field_and_record_targets_stay_distinct_through_containers(self):
        extra = ('## Operation: Assign\n### Input\n```schema\n'
                 'members: map(ref(team#Member.id), list(ref(team#Member.code)))\n```\n'
                 '### Returns\n```schema\nmembers: list(Member)\n```\n')
        model = self.schema('list(team#Member)', extra=extra)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.schema_refs, {
            ('team#Record:Task', 'Schema', 'assignee'): {'team#Record:Member'},
            ('team#Operation:Assign', 'Input', 'members'): {'team#Member.id', 'team#Member.code'},
            ('team#Operation:Assign', 'Returns', 'members'): {'team#Record:Member'},
        })
        bad = self.schema('list(team#Missing)')
        self.assertIn('UNRESOLVED_REF_FIELD', bad.errors[0][2])

    def test_non_record_schemas_use_the_same_type_checks(self):
        extra = ('## Operation: Assign\n### Input\n```schema\nmember: string ref(team#Member.code)\n```\n'
                 '## Event: Assigned\n### Payload\n```schema\nvalues: map(decmial)\n```\n')
        model = self.schema('list(enum(a, b))', extra=extra)
        self.assertEqual([msg.split(':')[0] for _, _, msg in model.errors],
                         ['REF_TYPE_MISMATCH', 'UNKNOWN_FIELD_TYPE'])

    def test_package_schema_derives_refs_from_its_declared_block_only(self):
        files = lookup('integer', []).files.copy()
        files['AGENTS.md'] = '---\naim_version: "8.2"\npackages: [review]\n---\n'
        files['aim/specs/packages/review.aim'] = (
            '---\naim: review\nkind: package\nversion: 1.0\n---\n# Review\n'
            '## Facet: Assessment\n### Origin\n- `Operation`\n### Summary\nAssess a request.\n'
            '### Adds\n- `Details` (optional, schema) — Reviewer details.\n'
            '- `Notes` (optional, prose) — Background.\n')
        files[MODEL] += ('## Assessment: Review\n### Summary\nReview the task.\n'
                         '### Details\n```schema\nwho: int ref(team#Member.code)\n```\n'
                         '### Notes\n```text\nexample: ref(team#Missing.id)\n```\n')
        model, _ = check(EXAMPLES, files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.schema_refs['team#Assessment:Review', 'Details', 'who'], {'team#Member.code'})


class RowIdentity(unittest.TestCase):
    def tasks(self, fields, blocks):
        files = lookup('string', ['A', 'B']).files.copy()
        files[MODEL] = files[MODEL].replace('assignee: ref(team#Member.code)', fields) + blocks
        return check(EXAMPLES, files)[0]

    def test_assignee_group_uses_the_row_named_by_a_literal_or_link(self):
        fields = 'assignee: ref(team#Member.id)\nbegan: date required\nended: date'
        blocks = ('### Period\n- from `began` until `ended`\n- one at a time per `assignee`\n'
                  '### Rows\n- **first**\n  - assignee: member0\n  - began: 2026-01-01\n  - ended: 2026-01-10\n'
                  '- **second**\n  - assignee: [name](aim:team#Record:Member[member%30])\n  - began: 2026-01-02\n')
        self.assertIn('PERIOD_OVERLAP', self.tasks(fields, blocks).errors[0][2])
        self.assertEqual(self.tasks(fields, blocks.replace('%30', '1')).errors, [])

    def test_period_and_nested_values_keep_their_meaning_when_indented(self):
        fields = 'began: date required\nended: date'
        for rule in (' - one at a time', '   -\tone at a\n        time'):
            with self.subTest(rule=rule):
                blocks = ('  ###\tPeriod ###\n -\tfrom `began` until `ended`\n' + rule +
                          '\n ### Rows #\n -\t**first** — First term\n    for the year.\n'
                          '    -\tbegan: 2026-01-01\n    - ended: 2026-01-10\n'
                          '   - **second**\n     -  began: 2026-01-02\n')
                model = self.tasks(fields, blocks)
                self.assertEqual(len(model.errors), 1, model.errors)
                self.assertIn('PERIOD_OVERLAP', model.errors[0][2])
                self.assertEqual(self.tasks(fields, blocks.replace('01-10', '01-01')).errors, [])

    def test_unsupported_period_or_value_bullet_is_reported_at_the_source(self):
        fields = 'began: date required\nended: date'
        for line in ('* one at a time', '    - one at a time', '  -     ended: 2026-01-10'):
            with self.subTest(line=line):
                blocks = '### Period\n- from `began` until `ended`\n'
                if 'ended:' in line:
                    blocks += '### Rows\n- **first**\n  - began: 2026-01-01\n'
                model = self.tasks(fields, blocks + line + '\n')
                self.assertEqual(len(model.errors), 1, model.errors)
                path, no, _ = model.errors[0]
                self.assertEqual(model.files[path].splitlines()[no - 1], line)

    def test_unique_reference_checks_linked_keys_in_both_forms(self):
        for first in ('member0', '[one](aim:team#Record:Member[member0])'):
            with self.subTest(first=first):
                model = self.tasks('assignee: ref(team#Member.id) unique',
                                   f'### Rows\n- **first**\n  - assignee: {first}\n'
                                   '- **second**\n  - assignee: [two](aim:team#Record:Member[member%30])\n')
                self.assertEqual(len(model.errors), 1, model.errors)
                self.assertIn("'assignee' is unique", model.errors[0][2])

    def test_replaces_detects_literal_and_mixed_cycles_and_splits(self):
        field = 'prior: ref(team#Task.id)'
        blocks = '### Replaces\n- `prior`\n### Rows\n- **a**\n  - prior: b\n- **b**\n'
        for prior in ('a', '[old](aim:team#Record:Task[a])'):
            with self.subTest(prior=prior):
                model = self.tasks(field, blocks + f'  - prior: {prior}\n')
                self.assertEqual(len(model.errors), 2, model.errors)
                self.assertTrue(all('replaces itself' in msg for _, _, msg in model.errors))
        split = self.tasks(field, blocks + '- **c**\n  - prior: [old](aim:team#Record:Task[b])\n')
        self.assertEqual(split.errors, [])
        self.assertIn('replaced by several rows', split.notes[0][2])

    def test_replaces_requires_the_key_even_when_another_field_is_unique(self):
        for kind in ('ref(team#Task.code)', 'list(ref(team#Task.code))'):
            with self.subTest(kind=kind):
                fields = f'code: string unique\nprior: {kind}'
                blocks = '### Replaces\n- `prior`\n'
                self.assertIn("Record's own key", self.tasks(fields, blocks).errors[0][2])
                self.assertEqual(self.tasks(fields.replace('Task.code', 'Task.id'), blocks).errors, [])

    def test_document_membership_by_unique_non_key_field(self):
        files = lookup('string', []).files.copy()
        files[MODEL] = files[MODEL].replace('### Rows\n', '')
        document = 'aim/team/team.daily.entries.aim'
        files[document] = ('---\naim: team\nkind: entries\nsubject: team#Record:Member[m1]\n---\n# Team\n'
                           '## Member: m1\n- code: A\n## Task: first\n- assignee: "A"\n')
        for version in ('8.1', '8.2'):
            files['AGENTS.md'] = f'---\naim_version: "{version}"\n---\n'
            self.assertEqual(check(EXAMPLES, files)[0].errors, [])
        files['aim/team/team.Member.entries.aim'] = (
            '---\naim: team\nkind: entries\nrecord: team#Record:Member\n---\n# Members\n## Member: m2\n- code: B\n')
        files[document] = files[document].replace('"A"', '"B"')
        errors = check(EXAMPLES, files)[0].errors
        self.assertEqual(len(errors), 1, errors)
        self.assertIn('does not belong', errors[0][2])

    def test_exact_timestamp_periods_and_equality_across_offsets(self):
        fields = 'began: datetime required unique\nended: datetime'
        blocks = ('### Period\n- from `began` until `ended`\n- one at a time\n'
                  '### Rows\n- **first**\n  - began: 2026-12-18T10:00:00.0000001Z\n'
                  '  - ended: 2026-12-18T10:00:00.0000003Z\n'
                  '- **second**\n  - began: 2026-12-18T11:00:00.00000020+01:00\n')
        overlap = self.tasks(fields, blocks)
        self.assertEqual(len(overlap.errors), 1, overlap.errors)
        self.assertIn('overlaps', overlap.errors[0][2])
        self.assertEqual(self.tasks(fields, blocks.replace('20+', '30+')).errors, [])
        same = self.tasks(fields, blocks.replace('20+', '10+'))
        self.assertTrue(any("'began' is unique" in msg for _, _, msg in same.errors))
        self.assertTrue(any('same instant' in msg for _, _, msg in same.errors))


class ReferenceValues(unittest.TestCase):
    def assert_reference_error(self, model):
        self.assertTrue(any(model.files[path].splitlines()[line - 1].strip().startswith('- assignee:')
                            for path, line, _ in model.errors), model.errors)

    def test_empty_text_is_present_but_exempt_from_non_key_uniqueness(self):
        self.assertEqual(lookup('string', ['', '']).errors, [])
        self.assertEqual(lookup('string', ['', 'A'], '').errors, [])
        self.assert_reference_error(lookup('string', ['A'], ''))
        self.assert_reference_error(lookup('string', ['', ''], ''))
        self.assert_reference_error(lookup('string', ['', '', None], ''))

    def test_missing_literal_requires_a_complete_target_in_rows_and_entries(self):
        for entry in (False, True):
            with self.subTest(entry=entry):
                self.assertEqual(lookup('string', ['A'], 'A', entry=entry).errors, [])
                self.assertEqual(lookup('string', ['A', None], 'B', entry=entry).errors, [])
                self.assert_reference_error(lookup('string', ['A'], 'B', entry=entry))
                self.assert_reference_error(lookup('string', [], 'B', entry=entry))

    def test_reference_and_uniqueness_use_the_same_typed_equality(self):
        for kind, stored, equivalent in [('email', 'Ana@Example.org', 'Ana@example.ORG'),
                                         ('phone', '+41 (44) 123-45.67', '+41441234567')]:
            for key in (False, True):
                with self.subTest(kind=kind, key=key):
                    model = lookup(kind, [stored], equivalent, key=key)
                    self.assertEqual(model.errors, [])
                    if key:
                        for spelling in (stored, equivalent):
                            self.assertIsNotNone(model.find_row(f'team#Record:Member[{quote(spelling)}]'))
                    self.assertTrue(lookup(kind, [stored, equivalent], key=key).errors)

    def test_email_local_part_is_case_sensitive(self):
        self.assertEqual(lookup('email', ['Ana@example.org', 'ana@example.org']).errors, [])
        self.assert_reference_error(lookup('email', ['Ana@example.org'], 'ana@example.org'))

    def test_equivalent_typed_values_in_rows(self):
        for kind, stored, equivalent in [('position', '1.0, 2.00', '1, 2'),
                                         ('duration', '48 hours', '2 days'),
                                         ('duration', '24 months', '2 years'),
                                         ('datetime', '2026-01-01T10:00Z', '2026-01-01T11:00+01:00')]:
            with self.subTest(kind=kind, stored=stored):
                files = lookup(kind, [], None).files.copy()
                files[MODEL] = files[MODEL].replace('## Record: Task',
                    f'- **member**\n  - code: {stored}\n## Record: Task')
                files[MODEL] += f'### Rows\n- **first**\n  - assignee: {equivalent}\n'
                self.assertEqual(check(Path(__file__).parent, files)[0].errors, [])

    def test_entry_target_defaults_are_applied_before_lookup(self):
        files = lookup('string', [], 'A', entry=True).files.copy()
        files[MODEL] = files[MODEL].replace('code: string unique\n```\n### Rows\n',
                                           'code: string unique default(A)\n```\n')
        path = 'aim/team/team.Member.entries.aim'
        files[path] = ('---\naim: team\nkind: entries\nrecord: team#Record:Member\n---\n'
                       '# Members\n## Member: one\n')
        self.assertEqual(check(Path(__file__).parent, files)[0].errors, [])
        files[path] += '- code: B\n'
        self.assert_reference_error(check(Path(__file__).parent, files)[0])

    def test_text_target_uses_original_value_only(self):
        files = lookup('string', [], 'A', entry=True).files.copy()
        files[MODEL] = files[MODEL].replace('### Rows\n', '')
        files['aim/team/team.Member.entries.aim'] = (
            '---\naim: team\nkind: entries\nrecord: team#Record:Member\n---\n'
            '# Members\n## Member: one\n### Text: code (de)\nA\n### Text: code (en)\nB\n')
        self.assertEqual(check(Path(__file__).parent, files)[0].errors, [])
        files[ENTRIES] = files[ENTRIES].replace('assignee: "A"', 'assignee: "B"')
        self.assert_reference_error(check(Path(__file__).parent, files)[0])

    def test_reference_to_promoted_record_uses_the_declared_field(self):
        files = lookup('email', ['Ana@Example.org'], 'Ana@example.org').files.copy()
        member, task = files[MODEL].split('## Record: Task')
        files['aim/members/members.aim'] = member.replace('aim: team', 'aim: members').replace(
            'nature: subject', 'nature: record').replace('## Record: Member\n### Summary\nMembers.\n', '').replace(
            '### Schema', '## Schema').replace('### Rows', '## Rows')
        files[MODEL] = member.split('## Record: Member')[0] + '## Record: Task' + task.replace(
            'team#Member.code', 'members#code')
        self.assertEqual(check(Path(__file__).parent, files)[0].errors, [])
        files[MODEL] = files[MODEL].replace('Ana@example.org', 'ana@example.org')
        self.assert_reference_error(check(Path(__file__).parent, files)[0])

    def test_link_to_key_cannot_bypass_non_key_match(self):
        files = lookup('string', ['A'], 'A').files.copy()
        files[MODEL] = files[MODEL].replace('assignee: "A"', 'assignee: [A](aim:team#Record:Member[member0])')
        self.assert_reference_error(check(Path(__file__).parent, files)[0])

    def test_zero_and_false_are_values_for_uniqueness_and_references(self):
        for kind, value in [('integer', 0), ('boolean', False)]:
            with self.subTest(kind=kind):
                self.assertEqual(lookup(kind, [value], value, key=True).errors, [])
                self.assertTrue(lookup(kind, [value, value]).errors)
