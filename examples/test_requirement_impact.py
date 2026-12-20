"""AIM 8.2 reports a shared change once, with its affected intents on demand."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .check import check, main
    from .requirement_impact import print_impact
else:
    from check import check, main
    from requirement_impact import print_impact


ROOT = Path(__file__).parent
LIMIT = 'claims#Requirements[LIMIT]'
FILES = {
    'AGENTS.md': '---\naim_version: "8.2"\n---\n',
    'claims.aim': '''---
aim: claims
kind: intent
nature: subject
---
# Claims
## Summary
Decide claims.
## Requirements
- **LIMIT** — Decide within five days.
- **AUDIT** — Keep the decision.
## Process: Handle
### Summary
Handle the claim.
### Steps
1. Decide — [invokes](aim:claims.review#Operation:Decide)
### Bindings
- binds: `procedure:Review claim`
## Persona: Reviewer
### Access
- [invokes](aim:claims#Process:Handle)
''',
    'claims.review.aim': '''---
aim: claims.review
parent: claims
kind: intent
nature: subject
---
# Review
## Summary
Review each claim.
## Requirements
- `claims#Requirements[LIMIT]`
- `claims#Requirements[AUDIT]`
## Operation: Decide
### Summary
Decide the claim.
### Ensures
- Decide on time — [satisfies](aim:claims#Requirements[LIMIT])
- Check elapsed time — [satisfies](aim:claims#Requirements[LIMIT])
### Bindings
- binds: `src/review.py#decide` — as: handler
- provenance: inferred
## Operation: Other
### Summary
Handle an unrelated task.
### Bindings
- binds: `unrelated.py`
''',
}


class RequirementImpact(unittest.TestCase):
    def compare(self, files):
        before, _ = check(ROOT, FILES)
        self.assertEqual(before.errors, [])
        return check(ROOT, files, previous=before)[0]

    def test_reflow_preserves_requirements_and_all_work_links(self):
        files = {path: body.replace('within five', 'within\n  five')
                 .replace('— [invokes]', '—\n   [invokes]')
                 .replace('— [satisfies]', '—\n  [satisfies]') for path, body in FILES.items()}
        reflowed = self.compare(files)
        self.assertEqual(reflowed.errors, [])
        self.assertFalse(reflowed.requirement_impact)
        self.assertEqual(len(reflowed.satisfied_by[LIMIT]), 2)
        for _, path, no in reflowed.satisfied_by[LIMIT]:
            self.assertIn('[satisfies]', files[path].splitlines()[no - 1])
        files['claims.aim'] = files['claims.aim'].replace('five days', 'three days')
        changed = self.compare(files)
        self.assertEqual(changed.errors, [])
        for impact in changed.requirement_impact[LIMIT]:
            self.assertEqual(impact.contributors, {'claims.review#Operation:Decide'})
            self.assertEqual(len(impact.bindings), 2)

    def test_legacy_positions_and_labels_have_the_same_impact_in_both_revisions(self):
        edited = FILES['claims.aim'].replace('five days', 'three days')
        labelled = self.compare({**FILES, 'claims.aim': edited})
        child = FILES['claims.review.aim'].replace(f'(aim:{LIMIT})', '(aim:claims#Requirements[1])')
        files = {**FILES, 'claims.review.aim': child}
        before, _ = check(ROOT, files)
        after, _ = check(ROOT, {**files, 'claims.aim': edited}, previous=before)
        for model in (before, after):
            self.assertEqual(model.errors, [])
            self.assertEqual(len(model.satisfied_by[LIMIT]), 2)
            self.assertEqual(model.inbound[LIMIT], {'claims.review#Operation:Decide'})
        self.assertEqual(after.requirement_impact, labelled.requirement_impact)
        for snapshot in after.requirement_impact[LIMIT]:
            self.assertEqual(len(snapshot.bindings), 2)

    def test_positions_count_local_declarations_including_unlabelled_bullets_only(self):
        child = FILES['claims.review.aim'].replace(
            '## Operation: Decide', '- A legacy rule.\n- **LOCAL** — Review promptly.\n## Operation: Decide')
        child = child.replace(f'(aim:{LIMIT})', '(aim:claims.review#Requirements[1])', 1)
        child = child.replace(f'(aim:{LIMIT})', '(aim:claims.review#Requirements[2])')
        model, _ = check(ROOT, {**FILES, 'claims.review.aim': child})
        self.assertEqual(model.errors, [])
        self.assertEqual(set(model.satisfied_by), {'claims.review#Requirements[1]', 'claims.review#Requirements[LOCAL]'})
        for key in ('0', '3'):
            with self.subTest(key=key):
                broken = child.replace('Requirements[2]', f'Requirements[{key}]')
                model, _ = check(ROOT, {**FILES, 'claims.review.aim': broken})
                self.assertTrue(any('SATISFIES_UNRESOLVED' in msg for _, _, msg in model.errors))

    def test_follow_work_and_bindings_in_each_revision_once(self):
        files = {path: text.replace('five days', 'three days').replace('review.py', 'decision.py')
                 for path, text in FILES.items()}
        files['claims.aim'] = files['claims.aim'].split('## Process:')[0]
        model = self.compare(files)
        self.assertEqual(model.errors, [])
        self.assertEqual(list(model.requirement_impact), [LIMIT])
        before, after = model.requirement_impact[LIMIT]
        self.assertEqual(before.reusers, {'claims.review'})
        self.assertEqual(after.contributors, {'claims.review#Operation:Decide'})
        self.assertEqual(before.nodes - after.nodes, {'claims#Persona:Reviewer', 'claims#Process:Handle'})
        self.assertEqual(after.nodes, after.reusers | after.contributors)
        self.assertIn('three days', model.confirmed_requirement(LIMIT))
        self.assertEqual(model.files['claims.review.aim'], files['claims.review.aim'])
        output = io.StringIO()
        with redirect_stdout(output):
            print_impact(model.requirement_impact, True)
        text = output.getvalue()
        self.assertIn('1 contributing node, 2 other dependent nodes, 3 bound sites', text)
        self.assertIn('procedure:Review claim (previous only)', text)
        self.assertIn('src/decision.py#decide (inferred) (current only)', text)
        self.assertNotIn('unrelated.py', text)

    def test_group_two_changes_and_keep_missing_bindings_visible(self):
        files = dict(FILES)
        files['claims.aim'] = files['claims.aim'].replace('five days', 'three days').replace('Keep', 'Archive')
        files['claims.review.aim'] = files['claims.review.aim'].split('### Bindings')[0]
        model = self.compare(files)
        self.assertEqual(model.errors, [])
        output = io.StringIO()
        with redirect_stdout(output):
            print_impact(model.requirement_impact, False)
        text = output.getvalue()
        self.assertEqual(text.count('Shared requirement impact'), 1)
        self.assertEqual(text.count(LIMIT), 1)
        self.assertEqual(text.count('claims#Requirements[AUDIT]'), 1)
        self.assertIn('Current contributors without bindings: 1', text)
        self.assertIn('No current contribution declared', text)

    def test_missing_or_unconfirmed_declaration_does_not_fall_back_to_old_text(self):
        for replacement in ('', '- **LIMIT** — Decide today. — from: proposed by Amy, 2026-12-18'):
            with self.subTest(replacement=replacement):
                root = FILES['claims.aim'].replace('- **LIMIT** — Decide within five days.', replacement)
                model = self.compare({**FILES, 'claims.aim': root})
                self.assertTrue(any('INVALID_REQUIREMENT_REUSE' in msg for _, _, msg in model.errors))
                before, after = model.requirement_impact[LIMIT]
                self.assertEqual(before.reusers, {'claims.review'})
                self.assertFalse(after.reusers)
                self.assertIsNone(after.declaration)

    def test_moving_a_declaration_between_lines_keeps_the_same_effective_requirement(self):
        files = {key: text.replace('\n## Requirements', '\n\n## Requirements') for key, text in FILES.items()}
        model = self.compare(files)
        self.assertEqual(model.errors, [])
        self.assertFalse(model.requirement_impact)

    def test_strength_change_reaches_legacy_and_promoted_bindings_once(self):
        files = dict(FILES)
        files['claims.aim'] = files['claims.aim'].replace('**LIMIT** —', '**LIMIT** (should) —')
        files['claims.review.aim'] = files['claims.review.aim'].replace(
            'nature: subject', 'nature: process').replace('## Operation: Decide',
            '## Steps\n1. Decide — [invokes](aim:claims.review#Operation:Decide)\n'
            '## Bindings\n- binds: `procedure:Review claim`\n## Operation: Decide')
        files['claims.binding.aim'] = ('---\naim: claims\nkind: binding\n---\n# Bindings\n'
                                      '## Bind: Flow:Handle\n- binds: `legacy.py#handle`\n')
        model = self.compare(files)
        self.assertEqual(model.errors, [])
        _, after = model.requirement_impact[LIMIT]
        self.assertIn(('claims#Process:Handle', 'legacy.py#handle', False), after.bindings)
        self.assertIn(('claims.review', 'procedure:Review claim', False), after.bindings)
        output = io.StringIO()
        with redirect_stdout(output):
            print_impact(model.requirement_impact, False)
        self.assertIn('3 bound sites', output.getvalue())

    def test_one_changed_deadline_across_500_children(self):
        with TemporaryDirectory() as root:
            old, new = (Path(root, name) for name in ('old', 'new'))
            children = {}
            for base, limit in ((old, 'five'), (new, 'three')):
                folder = base / 'aim' / 'claims'
                folder.mkdir(parents=True)
                (base / 'AGENTS.md').write_text('---\naim_version: "8.2"\n---\n', encoding='utf-8')
                (folder / 'claims.aim').write_text(
                    '---\naim: claims\nkind: intent\nnature: subject\n---\n# Claims\n'
                    '## Summary\nDecide claims.\n## Requirements\n'
                    f'- **LIMIT** — Decide within {limit} days.\n- **OTHER** — Report weekly.\n', encoding='utf-8')
                for i in range(500):
                    name = f'branch{i:03}'
                    child = folder / name / f'claims.{name}.aim'
                    child.parent.mkdir()
                    children[child] = (f'---\naim: claims.{name}\nparent: claims\nkind: intent\nnature: subject\n---\n'
                                       f'# {name}\n## Summary\nDecide local claims.\n## Requirements\n'
                                       '- `claims#Requirements[LIMIT]`\n')
                    child.write_text(children[child], encoding='utf-8')

            def compare(*options):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(main(['--against', str(old), str(new), *options]), 0, output.getvalue())
                return output.getvalue()

            summary = compare()
            self.assertEqual(summary.count('Shared requirement impact'), 1)
            for phrase in ('500 reusing intents', 'Decide within five days', 'Decide within three days'):
                self.assertIn(phrase, summary)
            self.assertNotIn('claims.branch', summary)
            self.assertNotIn('Report weekly', summary)
            details = compare('--details')
            self.assertIn('claims.branch000', details)
            self.assertIn('claims.branch499', details)
            for child, original in children.items():
                self.assertEqual(child.read_text(encoding='utf-8'), original)
