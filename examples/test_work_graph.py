"""Run with python3 -m unittest examples.test_work_graph from the repository root."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .check import EXAMPLES, check, load, report, report_notes
else:
    from check import EXAMPLES, check, load, report, report_notes


ROOT = os.path.dirname(os.path.abspath(__file__))
CLAIMS = os.path.join(ROOT, 'claims')
FILE = 'aim/claims/claims.aim'


def intent(name, nature, body):
    return f'---\naim: {name}\nkind: intent\nnature: {nature}\n---\n{body}\n'


class PreviewTests(unittest.TestCase):
    def preview(self, name):
        base = Path(ROOT, name)
        files = load(base)
        config = (base / 'AGENTS.md').read_text(encoding='utf-8')
        files['AGENTS.md'] = config.replace('aim_version: 8.1', 'aim_version: "8.2"')
        model, _ = check(base, files)
        self.assertEqual(model.errors, [])
        return model

    def test_deprecated_short_link_scope_and_dependency_aliases(self):
        dependencies = ('## Dependencies\n### Imports\n- `comms.SendEmail` as Mailer\n'
                        '### Requires\n- Directory as Users\n')
        files = {'AGENTS.md': '---\naim_version: "8.2"\npackages: [systems]\n---\n',
                 'shop.aim': intent('shop', 'subject', '## Operation: Save\n## Operation: Mailer'),
                 'shop.form.aim': intent('shop.form', 'subject', dependencies +
                                         '## Operation: Submit\n### Ensures\n- [invokes](aim:#Operation:Save)\n'
                                         '- [invokes](aim:#Operation:Mailer)\n- [invokes](aim:#Capability:Users)')}
        model, _ = check(ROOT, files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.inbound['shop#Operation:Save'], {'shop.form#Operation:Submit'})
        self.assertFalse(model.inbound['shop#Operation:Mailer'])
        with redirect_stdout(io.StringIO()) as output:
            report_notes(model, notes=False)
        for target in ('#Operation:Mailer', '#Capability:Users'):
            self.assertIn(target, output.getvalue())
        files['shop.form.aim'] = files['shop.form.aim'].replace('#Operation:Save', '#Process:Save')
        self.assertTrue(any('ADDRESS_TYPE_MISMATCH: #Process:Save' in msg
                            for _, _, msg in check(ROOT, files)[0].errors))
        files['AGENTS.md'] = files['AGENTS.md'].replace('8.2', '8.1')
        self.assertEqual(check(ROOT, files)[0].errors, [])

    def test_trigger_blocks_by_version(self):
        kind = '### Kind\n- webhook\n'
        link = '[triggers](aim:orders#Operation:Notify)'
        fires = f'### Fires\n- {link}\n'
        body = ('## Requirements\n- **SEND** — Notify the customer.\n## Operation: Notify\n'
                '## Trigger: OrderPlaced\n### Summary\nAn order arrived.\n')
        cases = [
            (kind + fires, None),
            (fires, 'Kind'),
            ('### Kind\n\n' + fires, 'Kind'),
            (kind, 'Fires'),
            (kind + '### Fires\n', 'Fires'),
            (kind + '### Fires\n- [satisfies](aim:orders#Requirements[SEND])', 'Fires'),
            (kind + f'### Fires\n- `{link}`', 'Fires'),
            (kind + f'### Fires\n{link}', 'Fires'),
            ('### Kind\n- deadline\n' + fires, 'Schedule'),
            ('### Kind\n- schedule\n' + fires, 'Schedule'),
        ]
        for blocks, missing in cases:
            for version in ('8.1', '8.2'):
                with self.subTest(version=version, blocks=blocks):
                    files = {'AGENTS.md': f'---\naim_version: "{version}"\n---\n',
                             'orders.aim': intent('orders', 'subject', body + blocks)}
                    errors = check(ROOT, files)[0].errors
                    if version == '8.2' and missing:
                        self.assertTrue(any(missing in msg for _, _, msg in errors), errors)
                    else:
                        self.assertEqual(errors, [])

    def test_trigger_targets_use_the_work_graph(self):
        body = ('## Trigger: Arrival\n### Kind\n- external\n### Fires\n- [triggers](aim:TARGET)\n'
                '## Event: Arrived\n## Printer: Desk')
        files = {
            'AGENTS.md': '---\naim_version: "8.2"\npackages: [store]\nmodels:\n  vendor: https://example.invalid\n---\n',
            'aim/specs/packages/store.aim': '---\naim: store\nkind: package\n---\n## Facet: Printer\n',
        }
        for target in ('shop#Event:Arrived', 'shop#Printer:Desk', 'shop#Operation:Missing',
                       'vendor/orders#Operation:Notify'):
            with self.subTest(target=target):
                files['shop.aim'] = intent('shop', 'subject', body.replace('TARGET', target))
                model, _ = check(ROOT, files)
                if target.startswith('vendor/'):
                    self.assertEqual(model.errors, [])
                    self.assertTrue(any('MODEL_UNVERIFIABLE' in msg and target in msg for _, _, msg in model.notes))
                else:
                    self.assertTrue(any(target in msg for _, _, msg in model.errors), model.errors)

    def test_deadline_events_are_checked_only_when_declared_and_available(self):
        config = '---\naim_version: "8.2"\nmodels:\n  partner: https://example.invalid\n---\n'
        body = ('## Event: Filed\n## Event: Done\n## Operation: Notify\n'
                '## Trigger: Reminder\n### Kind\n- deadline\n### Schedule\n- 5 days '
                'SCHEDULE\n### Fires\n- [triggers](aim:work#Operation:Notify)\n')
        for schedule, expected in [
                ('after [work#Event:Filed]', None),
                ('after [#Event:Filed] — unless [work#Event:Done]', None),
                ('after [work#Event:Filed]\n  — unless\n  [work#Event:Done]', None),
                ('after [work#Event:Typo]', 'DANGLING_EDGE'),
                ('after [work#Event:Filed] — unless [#Event:Typo]', 'DANGLING_EDGE'),
                ('after [work#Operation:Notify]', 'ADDRESS_TYPE_MISMATCH'),
                ('after [work#Event:Filed] — unless [work#Operation:Notify]', 'ADDRESS_TYPE_MISMATCH'),
                ('after [work#Event:Filed] — unless [partner/remote#Event:Done]', 'MODEL_UNVERIFIABLE'),
                ('after [undeclared/remote#Event:Filed]', 'DANGLING_EDGE'),
                ('after [work#Event:Filed] — unless []', 'after unless'),
                ('after [work#Event:Filed] — unless [work#Event:Done], [work#Event:Typo]', 'after unless'),
                ('after [work#Event:Filed] — unless [work#Event:Done] — unless [#Event:Filed]', 'after unless'),
                ('after [work#Event:Filed] — unless [work#Event:Done] or later', 'after unless'),
                ('after submission', 'deadline anchor')]:
            with self.subTest(schedule=schedule):
                files = {'AGENTS.md': config, 'work.aim': intent('work', 'subject', body.replace('SCHEDULE', schedule))}
                model, _ = check(ROOT, files)
                if expected == 'MODEL_UNVERIFIABLE':
                    self.assertEqual(model.errors, [])
                    self.assertTrue(any(expected in msg and 'partner/remote#Event:Done' in msg
                                        for _, _, msg in model.notes), model.notes)
                elif expected:
                    self.assertTrue(any(expected in msg for _, _, msg in model.errors), model.errors)
                else:
                    self.assertEqual(model.errors + model.notes, [])
                files['AGENTS.md'] = config.replace('8.2', '8.1')
                self.assertEqual(check(ROOT, files)[0].errors, [])

    def test_trigger_schedule_for_promoted_and_domain_triggers(self):
        files = {
            'AGENTS.md': '---\naim_version: "8.2"\npackages: [legal]\n---\n',
            'work.aim': intent('work', 'subject', '## Process: Review\n## Event: Filed'),
            'weekly.aim': intent('weekly', 'trigger', '## Summary\nWeekly review.\n## Kind\n- schedule\n'
                                 '## Schedule\n- weekly on Monday\n## Fires\n- [triggers](aim:work#Process:Review)'),
            'court.aim': intent('court', 'subject', '## CourtDeadline: Reply\n### Summary\nReview the filing.\n'
                                '### Kind\n- deadline\n### Schedule\n- 5 days after [work#Event:Filed]\n'
                                '### Fires\n- [triggers](aim:work#Process:Review)'),
        }
        self.assertEqual(check(ROOT, files)[0].errors, [])
        for path, schedule in [('weekly.aim', '## Schedule\n- weekly on Monday\n'),
                               ('court.aim', '### Schedule\n- 5 days after [work#Event:Filed]\n')]:
            for replacement in ('', schedule.splitlines()[0] + '\n'):
                with self.subTest(path=path, replacement=replacement):
                    changed = {**files, path: files[path].replace(schedule, replacement)}
                    errors = check(ROOT, changed)[0].errors
                    self.assertTrue(any(p == path and 'Schedule' in msg for p, _, msg in errors), errors)

    def test_recording_a_proposed_action_changes_data_only(self):
        recorded = self.preview('board')
        path = 'aim/board/board.2026-11-28.entries.aim'
        minutes = recorded.files[path]
        before, _ = check(recorded.base, {**recorded.files, path: minutes.partition('## Action:')[0]})
        self.assertEqual(before.errors, [])
        self.assertEqual(before.reqs, recorded.reqs)
        self.assertEqual(before.relations.nodes, recorded.relations.nodes)
        self.assertEqual(before.records['board#Record:Action'].rows, {})
        action = recorded.records['board#Record:Action'].rows['2026-11-28-a1']
        self.assertTrue(action.origin['proposed'])
        self.assertEqual(action.origin['by'], 'Claude')
        # A proposal still has to meet the Record's requirements.
        missing = minutes.replace('- assignee: [Ben](aim:board#Record:Person[Ben])', '')
        invalid, _ = check(recorded.base, {**recorded.files, path: missing})
        self.assertTrue(any('assignee' in msg for _, _, msg in invalid.errors), invalid.errors)

    def test_partial_contributions_keep_both_review_sites(self):
        model = self.preview('pr-review')
        requirement = 'pr_review#Requirements[HUMAN-ON-RISK]'
        sites = model.satisfied_by[requirement]
        self.assertCountEqual([node for node, _, _ in sites],
                              ['pr_review#Operation:AuditDiff', 'pr_review#Operation:ClearRiskGate'])
        for _, path, line in sites:
            self.assertIn(f'[satisfies](aim:{requirement})', model.files[path].splitlines()[line - 1])

    def test_one_contribution_remains_valid_when_another_is_unresolved(self):
        model = self.preview('pr-review')
        requirement = 'pr_review#Requirements[HUMAN-ON-RISK]'
        files = model.files.copy()
        path = 'aim/pr_review/pr_review.aim'
        files[path] = files[path].replace(f'[satisfies](aim:{requirement})',
                                          '[satisfies](aim:pr_review#Requirements[MISSING])', 1)
        changed, _ = check(model.base, files)
        self.assertTrue(any('SATISFIES_UNRESOLVED' in message for _, _, message in changed.errors))
        self.assertNotIn('pr_review#Requirements[MISSING]', changed.satisfied_by)
        self.assertEqual([node for node, _, _ in changed.satisfied_by[requirement]],
                         ['pr_review#Operation:ClearRiskGate'])

    def test_move_creation_and_read_only_access_by_version(self):
        current, _ = check(CLAIMS)
        preview = self.preview('claims')
        for operation in ('PayClaim', 'ApproveClaim', 'SubmitClaim', 'EscalateClaim'):
            with self.subTest(operation=operation):
                work = 'claims#Operation:' + operation
                self.assertEqual(current.state_context(work, can_read=lambda _: True), ((), False))
                # Submit creates a claim. Pay and Approve also name moves. Escalate only reads.
                expected = () if operation == 'EscalateClaim' else ('claims#State:ClaimStatus',)
                self.assertEqual(preview.state_context(work, can_read=lambda _: True), (expected, False))

    def test_only_in_without_a_write_and_promoted_process(self):
        model = self.preview('nasa')
        process = 'nasa.esdmd.artemis3.countdown'
        status = process + '#State:CountdownStatus'
        for work in (process, process + '#Operation:PollWeather', process + '#Operation:ClearRange'):
            with self.subTest(work=work):
                self.assertEqual(model.state_context(work, can_read=lambda _: True), ((status,), False))

    def test_multiple_states_obey_reader_access(self):
        model = self.preview('nasa')
        mission = 'nasa.esdmd.artemis3'
        work = mission + '.anomaly#Operation:DecideResolution'
        phase = mission + '#State:MissionPhase'  # Only in Flight, declared on the parent
        status = mission + '.anomaly#State:AnomalyStatus'
        self.assertEqual(model.state_context(work, can_read=lambda _: True), ((phase, status), False))
        self.assertEqual(model.state_context(work, can_read=lambda node: node != phase), ((status,), True))
        self.assertEqual(model.state_context(work, can_read=lambda node: node != work), ((), True))

    def test_legacy_guard_is_a_restriction_without_a_move(self):
        files = self.preview('claims').files.copy()
        work = 'claims#Operation:EscalateClaim'
        files[FILE] = files[FILE].replace('### Moves\n', f'### Moves\n- Submitted → unchanged — [{work}]\n')
        model, _ = check(CLAIMS, files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.state_context(work, can_read=lambda _: True), (('claims#State:ClaimStatus',), False))


class OptionalViewActionTests(unittest.TestCase):
    view = 'shop#View:Receipts'
    work = 'shop#Operation:Download'
    employee = 'shop#Persona:Employee'
    manager = 'shop#Persona:Manager'

    def test_view_can_depend_on_a_prepared_result(self):
        body = ('## View: Dashboard\n### Summary\nShow the monthly report.\n### Display\n'
                '- Report — [needs](aim:shop#Result:Report)\n'
                '## Result: Report\n### Summary\nMonthly expenses.\n'
                '## Record: Expense\n### Summary\nA single expense.\n'
                '### Schema\n```schema\nid: string required unique key\n```')
        for version in ('8.1', '8.2'):
            with self.subTest(version=version):
                files = {'AGENTS.md': f'---\naim_version: "{version}"\npackages: [software]\n---\n',
                         'shop.aim': intent('shop', 'subject', body)}
                model, _ = check(ROOT, files)
                self.assertEqual(model.errors, [])
                self.assertEqual(model.inbound['shop#Result:Report'], {'shop#View:Dashboard'})
                files['shop.aim'] = files['shop.aim'].replace('shop#Result:Report', 'shop#Record:Expense')
                self.assertTrue(any('ILLEGAL_EDGE' in msg for _, _, msg in check(ROOT, files)[0].errors))

    def example(self, extra='', *, package='software', version='8.2', work=None, cache=None):
        body = (f'## Persona: Employee\n### Access\n- [accesses](aim:{self.view})\n'
                '## Persona: Manager\n### Access\n- [accesses](aim:shop)\n'
                f'## View: Receipts\n### Actions\n- Download my receipt — [exposes](aim:{work or self.work})\n'
                '## Operation: Download\n### Summary\nDownload the caller’s own receipt.\n' + extra)
        files = {'AGENTS.md': f'---\naim_version: "{version}"\npackages: [{package}]\n---\n',
                 'shop.aim': intent('shop', 'subject', body)}
        if cache is not None:
            files['aim/specs/packages/software.aim'] = cache
        if package == 'kiosk':
            # A different package using the same facet name does not opt into software rules.
            files['shop.aim'] = files['shop.aim'].replace('[accesses](aim:shop)', f'[accesses](aim:{self.view})')
            files['aim/specs/packages/kiosk.aim'] = (
                '---\naim: kiosk\nkind: package\n---\n## Facet: View\n### Summary\nA kiosk screen.\n'
                '### Adds\n- `Actions` (optional, refs) — Actions available at the kiosk.\n')
        model, _ = check(ROOT, files)
        self.assertEqual(model.errors, [])
        return model

    def test_only_the_chosen_view_action_uses_the_caller(self):
        model = self.example()
        self.assertEqual(model.eligible_performers(self.work, optional_action_on=self.view),
                         {self.employee, self.manager})
        self.assertEqual(model.eligible_performers(self.work), set())
        self.assertEqual(model.eligible_performers(self.work, optional_action_on='shop#View:Other'), set())
        for extra in (f'### Authz\n- `{self.employee}`',
                      f'## Persona: Clerk\n### Access\n- [invokes](aim:{self.work})'):
            with self.subTest(extra=extra):
                result = self.example(extra).eligible_performers(self.work, optional_action_on=self.view)
                self.assertEqual(result, {self.employee} if 'Authz' in extra else set())

    def test_equivalent_authz_headings_never_add_a_view_caller(self):
        for heading in (' ### Authz', '  ###\tAuthz', '   ###  Authz\t####  '):
            with self.subTest(heading=heading):
                model = self.example(f'{heading}\n   -\t`{self.employee}`\n'
                                     f'  ~~~~text\n ### Authz\n - `{self.manager}`\n  ~~~~~')
                self.assertEqual(model.eligible_performers(self.work, optional_action_on=self.view),
                                 {self.employee})

    def test_unrecognized_authz_item_does_not_grant_permission(self):
        for marker in ('    - ', '-     ', '* '):
            with self.subTest(marker=marker):
                files = self.example().files.copy()
                files['shop.aim'] += f'\n ### Authz\n{marker}`{self.manager}`'
                model, _ = check(ROOT, files)
                self.assertEqual(model.eligible_performers(self.work, optional_action_on=self.view), set())
                self.assertEqual(len(model.errors), 1, model.errors)
                path, no, message = model.errors[0]
                self.assertIn('Authz', message)
                self.assertEqual(files[path].splitlines()[no - 1], f'{marker}`{self.manager}`')

    def test_bad_work_marker_is_reported_instead_of_losing_an_assignment(self):
        files = self.example().files.copy()
        line = f'* [invokes](aim:{self.work})'
        files['shop.aim'] += f'## Persona: Clerk\n### Access\n{line}\n'
        model, _ = check(ROOT, files)
        self.assertEqual(len(model.errors), 1, model.errors)
        path, no, message = model.errors[0]
        self.assertIn('Access', message)
        self.assertEqual(files[path].splitlines()[no - 1], line)

    def test_exception_requires_software_and_82(self):
        other = self.example(package='kiosk')
        self.assertEqual(other.eligible_performers(self.work, optional_action_on=self.view), set())
        with self.assertRaises(ValueError):
            self.example(version='8.1').eligible_performers(self.work, optional_action_on=self.view)

    def test_software_cache_controls_optional_callers(self):
        packages = Path(ROOT).parent / 'packages'
        current = (packages / 'software.aim').read_text(encoding='utf-8')
        index = json.loads((packages / 'index.json').read_text(encoding='utf-8'))
        self.assertEqual(next(p['version'] for p in index['packages'] if p['aim'] == 'software'), '1.1')
        self.assertIn('version: "1.1"\n', current)
        for header, supported in [('version: 1.0', False), ('', False), ('version: 1.10', False),
                                  ('version: unknown', False), ('version: 1.1.1', False), ('version: 1.1', True),
                                  ('version: 1.01', True), ('version: 1.1.00', True), ('version: "01.01.0"', True),
                                  ("version: '1.1' # cached", True), ('version: 1.1.0', True)]:
            with self.subTest(header=header):
                cache = current.replace('version: "1.1"', header)
                model = self.example(cache=cache)
                candidates = model.eligible_performers(self.work, optional_action_on=self.view)
                self.assertEqual(candidates, {self.employee, self.manager} if supported else set())
                notices = [msg for _, _, msg in model.notes if 'Optional View actions' in msg]
                self.assertEqual(len(notices), 0 if supported else 1)
                if notices:
                    self.assertIn(self.work, notices[0])
                legacy = self.example(cache=cache, version='8.1')
                self.assertFalse(any('Optional View actions' in msg for _, _, msg in legacy.notes))
                with self.assertRaises(ValueError):
                    legacy.eligible_performers(self.work, optional_action_on=self.view)

    def test_old_cache_reports_only_the_missing_exception_by_default(self):
        source = (Path(ROOT).parent / 'packages/software.aim').read_text(encoding='utf-8')
        old = ''.join(line for line in source.splitlines(keepends=True)
                      if not line.startswith('- **Optional actions')).replace('version: "1.1"', 'version: 1.0')
        model = self.example(cache=old)
        with TemporaryDirectory() as root:
            for name, body in model.files.items():
                path = Path(root, 'aim/shop/shop.aim' if name == 'shop.aim' else name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(body, encoding='utf-8')
            with redirect_stdout(io.StringIO()) as output:
                self.assertTrue(report(root, notes=False))
            self.assertIn('Optional View actions require software 1.1 (loaded version 1.0)', output.getvalue())
        assigned = self.example(cache=old, extra='## Persona: Clerk\n### Access\n'
                                f'- [accesses](aim:{self.view})\n- [invokes](aim:{self.work})')
        self.assertEqual(assigned.eligible_performers(self.work, optional_action_on=self.view),
                         {'shop#Persona:Clerk'})
        self.assertFalse(any('Optional View actions' in msg for _, _, msg in assigned.notes))

    def test_project_cache_precedes_the_bundled_package_under_a_custom_root(self):
        source = (Path(ROOT).parent / 'packages/software.aim').read_text(encoding='utf-8')
        files = self.example().files.copy()
        files['AGENTS.md'] = files['AGENTS.md'].replace('packages:', 'aim_root: ./intent/\npackages:')
        files['intent/specs/packages/software.aim'] = source.replace('version: "1.1"', 'version: 1.0')
        model, _ = check(ROOT, files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.eligible_performers(self.work, optional_action_on=self.view), set())
        self.assertTrue(any('loaded version 1.0' in msg for _, _, msg in model.notes))

    def test_other_entry_points_still_need_a_performer(self):
        for extra in (f'## Process: Checkout\n### Steps\n1. [invokes](aim:{self.work})',
                      f'## Process: Checkout\n### Steps\n1. Start —\n   [invokes](aim:{self.work})',
                      f'## Process: Checkout\n### Steps\n1. Start —\n\n   [invokes](aim:{self.work})',
                      f'## Trigger: Arrival\n### Kind\n- webhook\n### Fires\n- [triggers](aim:{self.work})',
                      'Starts on [subscribes](aim:shop#Event:Paid).\n## Event: Paid',
                      f'## View: Auto\n### Actions\n- [invokes](aim:{self.work})'):
            with self.subTest(extra=extra):
                self.assertEqual(self.example(extra).eligible_performers(self.work, optional_action_on=self.view), set())
        process = 'shop#Process:Print'
        wait = '## Process: Print\n### Steps\n1. [subscribes](aim:shop#Event:Ready)\n## Event: Ready'
        model = self.example(wait, work=process)
        self.assertEqual(model.eligible_performers(process, optional_action_on=self.view),
                         {self.employee, self.manager})


class WorkGraphTests(unittest.TestCase):
    def test_82_race_uses_a_unique_event_name_or_its_address(self):
        body = ('## Steps\n1. Wait — [subscribes](aim:a#Event:Done),\n'
                '   [subscribes](aim:b#Event:Done), [subscribes](aim:sent),\n'
                '   [subscribes](aim:a#Event:Lost) —\n   continues: ')
        files = {'AGENTS.md': '---\naim_version: "8.2"\n---\n',
                 'a.aim': intent('a', 'subject', '## Event: Done\n## Event: Lost'),
                 'b.aim': intent('b', 'subject', '## Event: Done'),
                 'sent.aim': intent('sent', 'event', '## Summary\nSent.')}
        for suffix, error in [('Done', 'ambiguous'), ('c#Event:Done', 'not an outcome or Event'),
                              ('a#Event:Done', None), ('b#Event:Done,\n   Lost, sent', None)]:
            with self.subTest(continuation=suffix):
                files['wait.aim'] = intent('wait', 'process', body + suffix)
                model, _ = check(ROOT, files)
                if error:
                    self.assertTrue(any(error in msg for _, _, msg in model.errors), model.errors)
                else:
                    self.assertEqual(model.errors, [])

    def test_decides_needs_two_distinct_outcomes_in_82(self):
        for nature, heading in [('subject', '## Operation: Review\n### Decides'), ('process', '## Decides')]:
            for body in ('', '- **Yes** — OK', '- **Yes** — OK\n- **Yes** — OK',
                         '- **Yes** — OK\n```text\n- **No** — Inert\n```', '- **Yes** — OK\n- **No** — Decline'):
                for version in ('8.1', '8.2'):
                    with self.subTest(nature=nature, body=body, version=version):
                        files = {'AGENTS.md': f'---\naim_version: "{version}"\n---\n',
                                 'case.aim': intent('case', nature, heading + '\n' + body)}
                        model, _ = check(ROOT, files)
                        self.assertEqual(bool(model.errors), version == '8.2' and 'Decline' not in body, model.errors)
                        if model.errors:
                            self.assertIn('two distinct outcomes', model.errors[0][2])

    def test_work_examples_inside_code_do_not_become_steps(self):
        body = ('## Steps\n1. Read the example `do not\n   [invokes](aim:x#Operation:Missing)`\n'
                '2. Read another example.\n```text\n   [invokes](aim:x#Operation:Missing)\n```')
        files = {'AGENTS.md': '---\naim_version: "8.2"\n---\n', 'x.aim': intent('x', 'process', body)}
        self.assertEqual(check(ROOT, files)[0].errors, [])

    def test_only_work_can_subscribe_to_an_event(self):
        subscription = 'Starts on [subscribes](aim:claims#Event:Submitted).'
        for version in ('8.1', '8.2'):
            kinds = ['Operation', 'Process', 'Subject', 'Organisation', 'Persona', 'Result']
            if version == '8.2':
                kinds.append('Agent')
            for kind in kinds:
                for promoted in (False, True):
                    with self.subTest(version=version, kind=kind, promoted=promoted):
                        body = '## Summary\n' if promoted else f'## {kind}: Receiver\n### Summary\n'
                        files = {
                            'AGENTS.md': f'---\naim_version: "{version}"\n---\n',
                            'claims.aim': intent('claims', 'subject', '## Event: Submitted'),
                            'receiver.aim': intent('receiver', kind.lower() if promoted else 'subject',
                                                   body + subscription),
                        }
                        errors = check(ROOT, files)[0].errors
                        if kind in ('Operation', 'Process'):
                            self.assertEqual(errors, [])
                        else:
                            self.assertEqual(len(errors), 1, errors)
                            self.assertIn('ILLEGAL_EDGE', errors[0][2])
                            self.assertIn('subscribes', errors[0][2])

    def test_examples(self):
        for name in EXAMPLES:
            with self.subTest(model=name):
                model, _ = check(os.path.join(ROOT, name))
                self.assertEqual(model.errors, [])

    def test_broken_claims(self):
        original = load(CLAIMS)
        cases = [
            ('[invokes](aim:claims#Operation:SubmitClaim)', '[invokes](aim:claims#Operation:Missing)', 'DANGLING_EDGE'),
            ('[claims#Operation:PayClaim]', '[claims#Operation:Missing]', 'DANGLING_EDGE'),
            ('[claims#Operation:PayClaim]', '[claims#Event:ClaimPaid]', 'no Operation or Process'),
            ('[claims#Operation:PayClaim]', '[claims#Operation:EscalateClaim]', 'does not mutate claims#Record:Claim'),
            ('[mutates](aim:claims#Record:Claim), [emits](aim:claims#Event:ClaimPaid)',
             '[mutates](aim:claims#Record:Member), [emits](aim:claims#Event:ClaimPaid)', 'does not mutate claims#Record:Claim'),
            ('[mutates](aim:claims#Record:Claim)', '[mutates](aim:claims#Event:ClaimSubmitted)', 'ILLEGAL_EDGE'),
            ('[emits](aim:claims#Event:ClaimSubmitted)', '[emits](aim:claims#Record:Claim)', 'ILLEGAL_EDGE'),
            ('[invokes](aim:claims#Operation:PayClaim)', '[invokes](aim:claims#Event:PayClaim)', 'ADDRESS_TYPE_MISMATCH'),
            ('[invokes](aim:claims#Operation:PayClaim)', '[invokes](aim:claims)', 'ILLEGAL_EDGE'),
            ('[invokes](aim:claims#Operation:PayClaim)', '[triggered-by](aim:claims#Operation:PayClaim)', 'ILLEGAL_EDGE'),
            ('[accesses](aim:claims#View:Claims)', '[accesses](aim:claims#Record:Claim)', 'ILLEGAL_EDGE'),
            ('continues: Approved', 'continues: Approved, Lost', 'continues: Lost'),
            ('#Requirements[FAIR]', '#Requirements[UNKNOWN]', 'SATISFIES_UNRESOLVED'),
            ('#Requirements[FAIR]', '#Requirements[5]', 'SATISFIES_UNRESOLVED'),
        ]
        for before, after, expected in cases:
            with self.subTest(change=after):
                self.assertIn(before, original[FILE])
                files = {**original, FILE: original[FILE].replace(before, after, 1)}
                model, _ = check(CLAIMS, files)
                self.assertTrue(any(expected in message for _, _, message in model.errors), model.errors)

    def test_promoted_and_legacy_nodes(self):
        files = {
            'process.aim': intent('sales', 'flow', '## Steps\n'
                                  '1. Decide — [invokes](aim:decide) — continues: Yes\n'
                                  '2. Wait — [subscribes](aim:sales#Event:Paid), [subscribes](aim:sent) — continues: Paid, sent\n'
                                  '## Event: Paid\n## State: Status\n### Of\n- `orders#status`\n'
                                  '### Moves\n- Draft → Accepted — [decide]'),
            'event.aim': intent('sent', 'event', '## Summary\nSent.'),
            'record.aim': intent('orders', 'record', '## Schema\n```schema\nstatus: enum(Draft, Accepted) required\n```'),
            'decision.aim': intent('decide', 'contract', '## Requirements\n- Decide.\n## Decides\n'
                                   '- **Yes** — accept — [mutates](aim:orders), [satisfies](aim:decide#Requirements[1])\n'
                                   '- **No** — decline\n## Ensures\n- [produces](aim:#Output:Notice)\n## Result: Notice'),
        }
        model, _ = check(ROOT, files)
        self.assertEqual(model.errors, [])
        files['process.aim'] = files['process.aim'].replace('Paid, sent', 'Paid, Missing')
        model, _ = check(ROOT, files)
        self.assertTrue(any('continues: Missing' in msg for _, _, msg in model.errors))

    def test_actor_types(self):
        body = '## Persona: Buyer\n### Role\n- [plays](aim:sales#Organisation:Vendor)\n## Organisation: Vendor'
        model, _ = check(ROOT, {'sales.aim': intent('sales', 'subject', body)})
        self.assertTrue(any('ILLEGAL_EDGE' in message for _, _, message in model.errors))

    def test_domain_origin_and_extension(self):
        body = ('## Ensures\n- [reads](aim:sales#Receipt:Proof)\n- [invokes](aim:sales#Printer:Desk)\n'
                '## Receipt: Proof\n### Schema\n```schema\nid: string required unique key\n```\n## Printer: Desk')
        files = {'sales.aim': intent('sales', 'operation', body),
                 'AGENTS.md': '---\npackages: [store]\n---\n',
                 'aim/specs/packages/store.aim': '---\naim: store\nkind: package\n---\n'
                                                 '## Core Extensions\n- `Operation` — declares `invokes` → `Printer`\n'
                                                 '## Facet: Receipt\n### Origin\n- `Record`\n## Facet: Printer\n'}
        self.assertEqual(check(ROOT, files)[0].errors, [])
        files['sales.aim'] = files['sales.aim'].replace('[reads]', '[emits]')
        self.assertTrue(any('ILLEGAL_EDGE' in msg for _, _, msg in check(ROOT, files)[0].errors))

    def test_entry_body_is_not_work(self):
        base = os.path.join(ROOT, 'board')
        files = load(base)
        files['aim/board/board.2026-11-28.entries.aim'] += '\n- [invokes](aim:board#Operation:Missing)\n'
        self.assertEqual(check(base, files)[0].errors, [])

    def test_non_edges_and_external_work(self):
        body = ('## Summary\nA sample [invokes](aim:sales#Operation:Missing).\n'
                '## Tests\n- [invokes](aim:sales#Operation:Missing)\n'
                '## Ensures\n- Written as `[invokes](aim:sales#Operation:Missing)`\n'
                '```markdown\n- [invokes](aim:sales#Operation:Missing)\n```\n'
                '- [invokes](aim:provider/sales#Operation:Remote)')
        model, _ = check(ROOT, {'sales.aim': intent('sales', 'operation', body),
                                'AGENTS.md': '---\nmodels:\n  provider: https://example.invalid\n---\n'})
        self.assertEqual(model.errors, [])


if __name__ == '__main__':
    unittest.main()
