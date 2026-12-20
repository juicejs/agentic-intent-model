"""Keep the Core's walkthrough tied to the models it describes."""
import io
import re
from contextlib import redirect_stdout
from datetime import date, datetime
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path

if __package__:
    from . import check
else:
    import check


EXAMPLES = Path(__file__).resolve().parent
SPEC = (EXAMPLES.parent / 'specification.md').read_text(encoding='utf-8')
SPEC_81 = '# Agentic Intent Model (AIM) v8.1\n'


class SpecificationExamples(unittest.TestCase):
    def test_project_check_reports_unreadable_inputs_before_claiming_success(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            (root / 'aim').mkdir()
            source = root / 'aim/sample.aim'
            source.write_text('---\naim: sample\nkind: intent\nnature: subject\n---\n# Sample\n')
            for kind in ('missing version', 'invalid text', 'invalid package'):
                with self.subTest(kind=kind):
                    if kind != 'missing version':
                        (root / 'AGENTS.md').write_text('---\naim_version: "8.2"\npackages: [store]\n---\n')
                    if kind == 'invalid text':
                        source.write_bytes(b'\xff')
                    elif kind == 'invalid package':
                        source.write_text('---\naim: sample\nkind: intent\nnature: subject\n---\n# Sample\n')
                        cache = root / 'aim/specs/packages'
                        cache.mkdir(parents=True)
                        (cache / 'store.aim').write_bytes(b'\xff')
                    with redirect_stdout(io.StringIO()) as output:
                        self.assertFalse(check.report(root, notes=False))
                    self.assertNotIn('passed', output.getvalue())
                    self.assertIn({'missing version': 'Missing aim_version', 'invalid text': 'sample.aim',
                                   'invalid package': 'store.aim'}[kind], output.getvalue())

    def test_a_working_draft_cannot_substitute_for_a_release(self):
        with TemporaryDirectory() as root:
            cache = Path(root, 'aim', 'specs', 'spec.md')
            cache.parent.mkdir(parents=True)
            draft = '# Agentic Intent Model (AIM) v8.2 (working draft)\n'
            cache.write_text(draft, encoding='utf-8')
            for version in ('8.1', '8.2'):
                with self.subTest(version=version):
                    Path(root, 'AGENTS.md').write_text(
                        f'---\naim_version: "{version}"\nspec: https://example.invalid/spec.md\n---\n')
                    with self.assertRaisesRegex(ValueError, 'Pause model edits.*working draft'):
                        check.specification_for_edit(root, fetch=lambda *_: draft)
                    released = f'# Agentic Intent Model (AIM) v{version}\n'
                    self.assertEqual(check.specification_for_edit(root, fetch=lambda *_: released), released)

    def test_edit_bootstrap_prefers_a_matching_cache_and_ignores_newer_publications(self):
        with TemporaryDirectory() as root:
            config = Path(root, 'AGENTS.md')
            config.write_text('---\naim_version: 8.1\naim_root: ./intent/\nspec: https://example.invalid/spec.md\n---\n')
            cache = Path(root, 'intent', 'specs', 'spec.md')
            cache.parent.mkdir(parents=True)
            cache.write_text(SPEC_81, encoding='utf-8')
            self.assertEqual(check.specification_for_edit(root, fetch=lambda *_: self.fail('unexpected fetch')), SPEC_81)
            newer = '# Agentic Intent Model (AIM) v8.2\n'
            cache.write_text(newer, encoding='utf-8')
            calls = []

            def published(url, version):
                calls.append((url, version))
                return SPEC_81

            self.assertEqual(check.specification_for_edit(root, fetch=published), SPEC_81)
            self.assertEqual(calls, [('https://example.invalid/spec.md', '8.1')])
            with self.assertRaisesRegex(ValueError, 'Pause model edits.*8.1.*cache 8.2.*published 8.2'):
                check.specification_for_edit(root, fetch=lambda *_: newer)
            self.assertIn('aim_version: 8.1', config.read_text())
            self.assertEqual(cache.read_text(), newer)

    def test_unavailable_or_different_spec_cannot_substitute_for_the_declared_version(self):
        with TemporaryDirectory() as root:
            path = Path(root, 'AGENTS.md')
            for version in ('8.10', '8.1.1'):
                path.write_text(f'---\naim_version: "{version}"\nspec: https://example.invalid/spec.md\n---\n')
                with self.assertRaisesRegex(ValueError, 'Pause model edits'):
                    check.specification_for_edit(root, fetch=lambda *_: SPEC_81)
                with self.assertRaisesRegex(ValueError, 'published unavailable'):
                    check.specification_for_edit(root)
                matching = f'# Agentic Intent Model (AIM) v{version}\n'
                self.assertEqual(check.specification_for_edit(root, fetch=lambda *_: matching), matching)

    def test_version_components_survive_legacy_and_quoted_declarations(self):
        legacy = check.model_config(EXAMPLES / 'performers')['aim_version']
        self.assertEqual(legacy, '5.10')
        self.assertGreater(check.version_parts(legacy), check.version_parts('5.9'))
        for value in ('8.10', '"8.10"', "'8.10'"):
            with self.subTest(value=value):
                config = check.model_config(EXAMPLES, f'---\naim_version: {value} # project version\n---\n')
                self.assertEqual(config['aim_version'], '8.10')
                parts = check.version_parts(config['aim_version'])
                self.assertNotEqual(parts, check.version_parts('8.1'))
                self.assertGreater(parts, check.version_parts('8.9'))

    def test_preview_selects_the_exact_major_and_minor(self):
        for version, enabled in [('8.2', True), ('8.2.10', True), ('8.20', False), ('8.1', False)]:
            with self.subTest(version=version):
                config = f'---\naim_version: "{version}"\n---\n'
                self.assertEqual(check.Checker(EXAMPLES, {'AGENTS.md': config}).preview_82, enabled)

    def test_unsupported_version_never_reports_a_success_using_older_rules(self):
        for version in ('8.10', '8.20', '9.0', 'invalid', ''):
            with self.subTest(version=version):
                files = {'AGENTS.md': f'---\naim_version: "{version}"\n---\n',
                         'orders.aim': '---\naim: orders\nkind: intent\nnature: subject\n---\n'
                                       '# Orders\n## Summary\nSend reminders.\n## Requirements\n'
                                       '- **SEND** — Send reminders.\n## Trigger: Reminder\n'}
                model, _ = check.check(EXAMPLES, files)
                self.assertTrue(any('Unsupported aim_version' in msg for _, _, msg in model.errors))

    def test_whole_models_are_checked_by_default(self):
        section = SPEC.split('## 2. Whole models\n')[1].split('\n## 3.')[0]
        names = re.findall(r'^- \*\*`examples/([^/]+)/`\*\*', section, re.M)
        self.assertCountEqual(names, check.EXAMPLES)

    def test_each_example_is_an_existing_facet(self):
        section = SPEC.split('## 4. Facets\n')[1].split('\n## 5.')[0]
        examples = re.findall(r'^\*\*Example\.\*\*\n(`{3,4})markdown\n(.*?)\n\1$', section, re.M | re.S)
        self.assertEqual(len(examples), 10)
        sources = ['claims'] * 7 + ['scheduling', 'nasa', 'diary']
        for (_, example), source in zip(examples, sources):
            with self.subTest(model=source, heading=example.splitlines()[0]):
                facets = (part.strip() for path in (EXAMPLES / source / 'aim').rglob('*.aim')
                          if 'specs' not in path.parts
                          for part in re.split(r'(?m)(?=^## )', path.read_text(encoding='utf-8')))
                self.assertIn(example, set(facets))

    def test_unknown_type_by_model_version(self):
        with TemporaryDirectory() as root:
            folder = Path(root) / 'aim' / 'claims'
            folder.mkdir(parents=True)
            (folder / 'claims.aim').write_text(
                '---\naim: claims\nkind: intent\nnature: subject\n---\n# Claims\n'
                '## Summary\nA claim.\n## Requirements\n- **TOTAL** — Record the total.\n'
                '## Record: Claim\n### Summary\nThe total.\n### Schema\n'
                '```schema\nid: string required unique key\namount: decmial required min(0)\n```\n', encoding='utf-8')
            for version, accepted in [('8.1', True), ('"8.1"', True), ('8.2', False), ('"8.2"', False)]:
                with self.subTest(version=version):
                    (Path(root) / 'AGENTS.md').write_text(
                        f'---\naim_version: {version}\n---\n', encoding='utf-8')
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(check.report(root, notes=False), accepted)
                    result = output.getvalue()
                    self.assertEqual(result.count('UNKNOWN_FIELD_TYPE'), 1)
                    self.assertIn("Did you mean 'decimal'?", result)
                    self.assertEqual('read as string' in result, accepted)

    def test_known_aliases_remain_valid_in_82(self):
        fields = 'a: int\nb: float\nc: bool\nd: text required unique key\ne: uuid'
        files = {
            'AGENTS.md': '---\naim_version: "8.2"\n---\n',
            'aim/demo/demo.aim': '---\naim: demo\nkind: intent\nnature: subject\n---\n'
                                 '## Record: Sample\n### Schema\n```schema\n' + fields + '\n```\n',
        }
        model, _ = check.check(EXAMPLES, files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.notes, [])
        self.assertEqual([f.scalar for f in model.records['demo#Record:Sample'].fields.values()],
                         ['integer', 'decimal', 'boolean', 'string', 'string'])

    def test_ref_target_by_model_version(self):
        body = ('---\naim: demo\nkind: intent\nnature: subject\n---\n'
                '## Record: Claim\n### Schema\n```schema\n'
                'id: string required unique key\nowner: ref(demo#Employee.name) unique\n```\n'
                '## Record: Employee\n### Schema\n```schema\nid: string required unique key\n'
                'name: string required\n```\n')
        for version in ('8.1', '8.2'):
            files = {'AGENTS.md': f'---\naim_version: "{version}"\n---\n', 'demo.aim': body}
            model, _ = check.check(EXAMPLES, files)
            if version == '8.1':
                self.assertEqual(model.errors, [])
            else:
                self.assertEqual(len(model.errors), 1)
                self.assertIn("ref(demo#Employee.name) must target a field declared 'unique'", model.errors[0][2])
            files['demo.aim'] = body.replace('name: string required', 'name: string required unique')
            self.assertEqual(check.check(EXAMPLES, files)[0].errors, [])

    def test_refs_in_containers_and_promoted_schemas(self):
        files = {
            'AGENTS.md': '---\naim_version: "8.2"\n---\n',
            'team.aim': '---\naim: team\nkind: intent\nnature: record\n---\n'
                        '## Schema\n```schema\nid: string required unique key\nname: string\n```\n',
            'assign.aim': '---\naim: assign\nkind: intent\nnature: operation\n---\n'
                          '## Input\n```schema\nlead: string ref(team#name)\n'
                          'peers: map(ref(team#id), list(ref(team#name)))\n'
                          'note: string label("ref(team#name)")\n```\n',
        }
        errors = check.check(EXAMPLES, files)[0].errors
        self.assertEqual(len(errors), 2)
        self.assertTrue(all('ref(team#name)' in message for _, _, message in errors))
        files['assign.aim'] = files['assign.aim'].replace('ref(team#name)', 'ref(team#id)')
        self.assertEqual(check.check(EXAMPLES, files)[0].errors, [])

    def test_record_keys_by_model_version(self):
        for promoted in (False, True):
            nature = 'record' if promoted else 'subject'
            heading = '##' if promoted else '###'
            prefix = f'---\naim: demo\nkind: intent\nnature: {nature}\n---\n# Demo\n'
            if not promoted:
                prefix += '## Record: Tag\n'
            for kind, value, valid in [('string', '""', False), ('string', 'red', True),
                                       ('integer', '0', True), ('boolean', 'false', True)]:
                with self.subTest(promoted=promoted, key=value):
                    body = (prefix + f'{heading} Schema\n```schema\nid: {kind} required unique key\n'
                            f'note: string\n```\n{heading} Rows\n- **{value}**\n  - note: ""\n')
                    files = {'AGENTS.md': '---\naim_version: "8.2"\n---\n', 'demo.aim': body}
                    model, _ = check.check(EXAMPLES, files)
                    if valid:
                        self.assertEqual(model.errors, [])
                    else:
                        self.assertTrue(any('key cannot be empty' in msg for _, _, msg in model.errors))
                    files['AGENTS.md'] = '---\naim_version: 8.1\n---\n'
                    self.assertEqual(check.check(EXAMPLES, files)[0].errors, [])

    def test_missing_key_and_empty_default(self):
        for declaration in ('id: string required unique', 'id: string required unique key default("")'):
            with self.subTest(declaration=declaration):
                files = {'AGENTS.md': '---\naim_version: "8.2"\n---\n',
                         'demo.aim': '---\naim: demo\nkind: intent\nnature: subject\n---\n'
                                     f'## Record: Tag\n### Schema\n```schema\n{declaration}\n```\n'}
                model, _ = check.check(EXAMPLES, files)
                self.assertTrue(any('key' in msg for _, _, msg in model.errors), model.errors)
                files['AGENTS.md'] = '---\naim_version: 8.1\n---\n'
                self.assertEqual(check.check(EXAMPLES, files)[0].errors, [])

    def test_claim_lines_need_a_key_only_when_stored_independently(self):
        base = EXAMPLES / 'claims'
        files = check.load(base)
        path = 'aim/claims/claims.aim'
        claim = files[path]
        bootstrap = (base / 'AGENTS.md').read_text(encoding='utf-8')
        files['AGENTS.md'] = bootstrap.replace('aim_version: 8.1', 'aim_version: "8.2"')
        self.assertEqual(check.check(base, files)[0].errors, [])
        for use in ('reads', 'mutates', 'ref'):
            with self.subTest(use=use):
                if use == 'ref':
                    body = claim.replace('what: string required', 'what: string required unique')
                    body = body.replace('ownerId: ref(', 'item: ref(claims#ClaimLine.what)\nownerId: ref(')
                else:
                    body = claim + f'\n## Operation: InspectLine\n### Ensures\n- [{use}](aim:claims#Record:ClaimLine)\n'
                files[path] = body
                errors = check.check(base, files)[0].errors
                self.assertEqual(len(errors), 1, errors)
                self.assertIn('ClaimLine', errors[0][2])
                self.assertIn('key', errors[0][2])
                self.assertEqual(check.check(base, {**files, 'AGENTS.md': bootstrap})[0].errors, [])

    def test_promoted_part_nested_in_a_map(self):
        files = {
            'AGENTS.md': '---\naim_version: "8.2"\n---\n',
            'detail.aim': '---\naim: detail\nkind: intent\nnature: record\n---\n'
                          '## Schema\n```schema\namount: decimal required\n```\n',
            'submit.aim': '---\naim: submit\nkind: intent\nnature: operation\n---\n'
                          '## Input\n```schema\nitems: map(list(part(detail)))\n```\n',
        }
        self.assertEqual(check.check(EXAMPLES, files)[0].errors, [])
        files['submit.aim'] += '## Ensures\n- [mutates](aim:detail)\n'
        errors = check.check(EXAMPLES, files)[0].errors
        self.assertTrue(any('detail' in msg and 'key' in msg for _, _, msg in errors), errors)


class RequirementApproval(unittest.TestCase):
    proposal = 'proposed by Amy, 2026-12-17'
    approval = 'Mira, 2026-12-18, ' + proposal
    address = 'claims#Requirements[DEADLINE]'

    def model(self, trailer, *, provenance='confirmed', version='8.2'):
        files = {
            'AGENTS.md': f'---\naim_version: "{version}"\n---\n',
            'claims.aim': '---\naim: claims\nkind: intent\nnature: subject\n'
                          f'provenance: {provenance}\n---\n## Requirements\n'
                          f'- **DEADLINE** — Decide claims within three working days. — from: {trailer}\n'
                          f'- **RECEIPTS** (should) — Attach receipts. — from: {self.proposal}\n',
        }
        return check.check(EXAMPLES, files)[0]

    def test_only_the_approved_requirement_becomes_reusable(self):
        before, after = self.model(self.proposal), self.model(self.approval)
        self.assertEqual((before.errors, after.errors), ([], []))
        self.assertEqual((before.proposed, after.proposed), (2, 1))
        self.assertIsNone(before.confirmed_requirement(self.address))
        self.assertEqual(before.reqs['claims', 'RECEIPTS'], after.reqs['claims', 'RECEIPTS'])
        self.assertIsNone(after.confirmed_requirement('claims#Requirements[RECEIPTS]'))
        self.assertEqual(after.reqs['claims', 'DEADLINE']['history'],
                         {'proposed_by': 'Amy', 'proposed_on': '2026-12-17',
                          'approved_by': 'Mira', 'approved_on': '2026-12-18'})
        self.assertEqual(after.confirmed_requirement(self.address),
                         before.reqs['claims', 'DEADLINE']['bullet'].replace(self.proposal, self.approval))
        inferred = self.model(self.approval, provenance='inferred')
        self.assertEqual(inferred.confirmed_requirement(self.address), after.confirmed_requirement(self.address))
        self.assertIsNone(inferred.confirmed_requirement('claims#Requirements[RECEIPTS]'))
        self.assertIn('claims.aim', inferred.relations.inferred)

    def test_legacy_proposal_and_ordinary_source(self):
        bare = self.model('proposed')
        self.assertIsNone(bare.confirmed_requirement(self.address))
        self.assertIsNone(bare.reqs['claims', 'DEADLINE']['history']['proposed_by'])
        for version in ('8.1', '8.2'):
            model = self.model('Finance policy, section 4', version=version)
            self.assertEqual(model.errors, [])
            self.assertTrue(model.confirmed_requirement(self.address).endswith('Finance policy, section 4'))
            for attribution in ('Finance policy, section 4', 'Mira, 2026-12-18'):
                inferred = self.model(attribution, provenance='inferred', version=version)
                self.assertIsNone(inferred.confirmed_requirement(self.address))
        legacy = self.model(self.approval, provenance='inferred', version='8.1')
        self.assertIsNone(legacy.confirmed_requirement(self.address))

    def test_invalid_approval_cannot_confirm_a_proposal(self):
        for mark in ('Mira, ' + self.proposal, 'Mira, 2026-02-30, ' + self.proposal,
                     'proposed by Amy, 2026-13-01', self.proposal + ', ' + self.proposal):
            with self.subTest(mark=mark):
                model = self.model(mark)
                self.assertTrue(model.errors)
                self.assertIsNone(model.confirmed_requirement(self.address))
                self.assertEqual(self.model(mark, version='8.1').errors, [])


class ModelrefPromotion(unittest.TestCase):
    base = EXAMPLES / 'scheduling'
    parent = 'aim/scheduling/scheduling.aim'
    notes = 'aim/scheduling/scheduling.ContextNote.entries.aim'
    child = 'aim/scheduling/shifts/scheduling.shifts.aim'
    old = 'scheduling#Operation:ListShiftsForDate'
    new = 'scheduling.shifts'
    requirement = 'scheduling#Requirements[OVERNIGHT-DATE]'

    def setUp(self):
        files = check.load(self.base)
        config = (self.base / 'AGENTS.md').read_text(encoding='utf-8')
        files['AGENTS.md'] = config.replace('aim_version: 8.1', 'aim_version: "8.2"')
        self.link = f'[List shifts for a date](aim:{self.old})'
        files[self.notes] = files[self.notes].replace(
            self.link, self.link + ' — from: proposed by Sam, 2026-12-18')
        files[self.notes] += f'\nThe original link in the meeting notes was {self.link}.\n'
        self.before, _ = check.check(self.base, files)
        self.assertEqual(self.before.errors, [])
        start, rest = files[self.parent].split('## Operation: ListShiftsForDate\n')
        operation, tail = rest.split('## Record: ContextNote\n')
        self.staged = dict(files)
        self.staged[self.parent] = (start.replace(self.old, self.new) + '## Record: ContextNote\n' + tail)
        self.staged[self.child] = (
            f'---\naim: {self.new}\nkind: intent\nnature: operation\nparent: scheduling\n---\n'
            '# List shifts for a date\n' + operation.replace('### ', '## ') +
            f'## Requirements\n- `{self.requirement}`\n')

    def test_a_promotion_cannot_silently_upgrade_the_project(self):
        current = dict(self.before.files)
        current['AGENTS.md'] = current['AGENTS.md'].replace('aim_version: "8.2"', 'aim_version: 8.1')
        before, _ = check.check(self.base, current)
        self.assertEqual(before.errors, [])
        for approved in (None, '8.10'):
            with self.assertRaisesRegex(ValueError, 'explicit owner approval'):
                check.follow_modelrefs(before, self.staged, {self.old: self.new}, approved_version=approved)
        updated = check.follow_modelrefs(before, self.staged, {self.old: self.new}, approved_version='8.2')
        self.assertEqual(updated['AGENTS.md'], self.staged['AGENTS.md'])
        self.assertEqual(before.config['aim_version'], '8.1')

    def test_follow_only_the_typed_link(self):
        self.assertTrue(check.check(self.base, self.staged)[0].errors)
        updated = check.follow_modelrefs(self.before, self.staged, {self.old: self.new})
        expected = self.before.files[self.notes].replace(self.old, self.new, 1)
        self.assertEqual(updated[self.notes], expected)
        self.assertEqual(self.staged[self.notes], self.before.files[self.notes])
        self.assertEqual(updated[self.parent], self.staged[self.parent])
        model, _ = check.check(self.base, updated)
        self.assertEqual(model.errors, [])
        self.assertEqual(list(model.reqs), [('scheduling', 'OVERNIGHT-DATE')])
        self.assertEqual(model.reused_requirements[self.new][0][0], self.requirement)
        updated['AGENTS.md'] = updated['AGENTS.md'].replace('aim_version: "8.2"', 'aim_version: 8.1')
        errors = check.check(self.base, updated)[0].errors
        self.assertTrue(any('explainsOperation' in msg for _, _, msg in errors))
        self.assertTrue(any('Reusing a requirement' in msg for _, _, msg in errors))

    def test_no_requirement_pauses_promotion_before_rewriting_links(self):
        self.staged[self.child] = self.staged[self.child].partition('## Requirements')[0]
        with self.assertRaisesRegex(ValueError, 'owner approval'):
            check.follow_modelrefs(self.before, self.staged, {self.old: self.new})
        self.assertEqual(self.staged[self.notes], self.before.files[self.notes])

    def test_repointed_modelref_must_preserve_the_original_label_and_history(self):
        moves = {self.old: self.new}
        staged = check.follow_modelrefs(self.before, self.staged, moves)
        self.assertEqual(check.follow_modelrefs(self.before, staged, moves), staged)
        for old, new in [('[List shifts for a date]', '[List all shifts]'),
                         (' — from: proposed by Sam, 2026-12-18', '')]:
            with self.subTest(old=old):
                edited = {**staged, self.notes: staged[self.notes].replace(old, new, 1)}
                with self.assertRaisesRegex(ValueError, 'Changed typed link'):
                    check.follow_modelrefs(self.before, edited, moves)

    def test_new_requirement_needs_approval_of_the_exact_commitment(self):
        bullet = '- **LOCAL** — Show the site time zone beside the date.'
        approval = {f'{self.new}#Requirements[LOCAL]': bullet}
        moves = {self.old: self.new}
        self.staged[self.child] = self.staged[self.child].replace(f'- `{self.requirement}`', bullet)
        with self.assertRaisesRegex(ValueError, 'Owner approval required'):
            check.follow_modelrefs(self.before, self.staged, moves)
        updated = check.follow_modelrefs(self.before, self.staged, moves, approved_requirements=approval)
        self.assertIn(bullet, updated[self.child])
        self.staged[self.child] = self.staged[self.child].replace('beside the date', 'on every page')
        with self.assertRaisesRegex(ValueError, 'Owner approval required'):
            check.follow_modelrefs(self.before, self.staged, moves, approved_requirements=approval)

    def test_reuse_does_not_authorize_an_extra_commitment(self):
        for extra in ('**EXTRA** — Show every site.', 'Show every site.'):
            with self.subTest(extra=extra):
                staged = dict(self.staged)
                staged[self.child] += f'- {extra}\n'
                with self.assertRaisesRegex(ValueError, '[Oo]wner approval'):
                    check.follow_modelrefs(self.before, staged, {self.old: self.new})

    def test_reuse_requires_an_unchanged_confirmed_declaration(self):
        parent = self.staged[self.parent]
        for changed in (parent.replace('Group overnight', 'Include overnight'),
                        parent.replace('nature: software', 'nature: software\nprovenance: inferred'),
                        parent.replace('— from [scheduling#Record:ContextNote[OvernightShift]]', '— from: proposed')):
            with self.subTest(change=changed):
                self.staged[self.parent] = changed
                with self.assertRaisesRegex(ValueError, 'unchanged, confirmed source'):
                    check.follow_modelrefs(self.before, self.staged, {self.old: self.new})

    def test_reuse_has_no_local_requirement_address(self):
        # A reference does not create a second target for satisfies, even by position.
        for key in ('1', 'OVERNIGHT-DATE'):
            with self.subTest(key=key):
                staged = dict(self.staged)
                staged[self.child] = staged[self.child].replace(
                    f'(aim:{self.requirement})', f'(aim:{self.new}#Requirements[{key}])')
                with self.assertRaisesRegex(ValueError, 'SATISFIES_UNRESOLVED'):
                    check.follow_modelrefs(self.before, staged, {self.old: self.new})

    def test_changed_type_stops_the_move(self):
        self.staged[self.child] = self.staged[self.child].replace('nature: operation', 'nature: process')
        with self.assertRaisesRegex(ValueError, 'same-type promotion'):
            check.follow_modelrefs(self.before, self.staged, {self.old: self.new})
        self.assertEqual(self.staged[self.notes], self.before.files[self.notes])
        self.staged[self.notes] = self.staged[self.notes].replace(self.old, self.new, 1)
        self.assertTrue(any('explainsOperation' in msg for _, _, msg in check.check(self.base, self.staged)[0].errors))

    def test_requirement_still_needs_its_label(self):
        self.staged[self.notes] = self.staged[self.notes].replace(
            'scheduling#Requirements[OVERNIGHT-DATE]', self.new)
        with self.assertRaisesRegex(ValueError, 'must link to a Requirement'):
            check.follow_modelrefs(self.before, self.staged, {self.old: self.new})


class PeriodBoundaries(unittest.TestCase):
    def shifts(self, version, kind, start, end, next_start):
        body = ('---\naim: shifts\nkind: intent\nnature: subject\n---\n# Shifts\n'
                '## Record: Shift\n### Schema\n```schema\nid: string required unique key\n'
                f'began: {kind} required\nended: {kind}\n```\n'
                '### Period\n- from `began` until `ended`\n- one at a time\n'
                f'### Rows\n- **first**\n  - began: {start}\n  - ended: {end}\n'
                f'- **second**\n  - began: {next_start}\n')
        files = {'AGENTS.md': f'---\naim_version: "{version}"\n---\n', 'shifts.aim': body}
        return check.check(EXAMPLES, files)[0]

    def test_adjacent_timestamps_by_version(self):
        # 10:00 in Zagreb and 09:00 UTC name the same December instant.
        start, end, handover = '2026-12-18T09:00+01:00', '2026-12-18T10:00+01:00', '2026-12-18T09:00Z'
        for version in ('8.1', '8.2'):
            with self.subTest(version=version):
                model = self.shifts(version, 'datetime', start, end, handover)
                self.assertEqual(model.errors, [])
                self.assertEqual(len(model.notes), int(version == '8.1'))
                a, b = map(datetime.fromisoformat, (start, end))
                self.assertTrue(model.period_contains(a, b, a))
                self.assertEqual(model.period_contains(a, b, b), version == '8.1')
                self.assertTrue(model.period_contains(b, None, b))
                self.assertFalse(model.period_contains(b, None, a))

    def test_calendar_end_stays_inclusive(self):
        for version in ('8.1', '8.2'):
            model = self.shifts(version, 'date', '2026-12-14', '2026-12-18', '2026-12-18')
            self.assertEqual(len(model.notes), int(version == '8.1'))
            self.assertEqual(len(model.errors), int(version == '8.2'))
            if version == '8.2':
                self.assertIn('PERIOD_OVERLAP', model.errors[0][2])
            friday = date(2026, 12, 18)
            self.assertTrue(model.period_contains(friday, friday, friday))
            self.assertEqual(self.shifts(version, 'date', '2026-12-14', '2026-12-18', '2026-12-19').errors, [])

    def test_overlap_and_simultaneous_starts(self):
        start, end = '2026-12-18T09:00Z', '2026-12-18T10:00Z'
        overlap = self.shifts('8.2', 'datetime', start, end, '2026-12-18T09:59:59Z')
        self.assertEqual(len(overlap.errors), 1)
        self.assertIn('PERIOD_OVERLAP', overlap.errors[0][2])
        self.assertEqual(overlap.notes, [])
        earlier = self.shifts('8.1', 'datetime', start, end, '2026-12-18T09:59:59Z')
        self.assertEqual(earlier.errors, [])
        self.assertEqual(len(earlier.notes), 1)
        same = self.shifts('8.2', 'datetime', start, end, '2026-12-18T10:00+01:00')
        self.assertTrue(any('same instant' in msg for _, _, msg in same.errors))


if __name__ == '__main__':
    unittest.main()
