"""AIM 8.2 keeps citations, approval and the need for review independent."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .check import check, frontmatter, main
else:
    from check import check, frontmatter, main


ROOT = Path(__file__).parent
POLICY = 'claims#Knowledge:Policy'
ROW = 'claims#Record:Limit[EU%2CWest]'
APPROVAL = 'Mira, 2026-12-18, proposed by Amy, 2026-12-17'
MODEL = f"""---
aim: claims
kind: intent
nature: subject
---
# Claims
## Summary
Decide claims.
## Requirements
- **COST** (should) — Minimize cost.
- **SPEED** (should) — Review within three days. — over [claims#Requirements[COST]] — from [{POLICY}, {ROW}] — from: {APPROVAL}
## Knowledge: Policy
### Summary
Use the regional limit.
## Record: Limit
### Summary
Review time by region.
### Schema
```schema
region: string required unique key
days: integer required
```
### Rows
- **"EU,West"**
  - days: 3
- **East**
  - days: 5
"""


class RequirementSources(unittest.TestCase):
    def model(self, body, previous=None):
        files = {'AGENTS.md': '---\naim_version: "8.2"\n---\n', 'claims.aim': body}
        return check(ROOT, files, previous=previous)[0]

    def stale(self, model):
        self.assertEqual(model.errors, [])
        return [msg for _, _, msg in model.notes if 'STALE_SOURCE' in msg]

    def child_model(self, version='8.2', label='SPEED', parent=MODEL, extra=''):
        child = ('---\naim: claims.west\nparent: claims\nkind: intent\nnature: subject\n---\n'
                 '# Western claims\n## Summary\nDecide claims in the west.\n## Requirements\n'
                 f'- `claims#Requirements[{label}]`\n{extra}')
        return check(ROOT, {'AGENTS.md': f'---\naim_version: "{version}"\n---\n',
                            'claims.aim': parent, 'claims.west.aim': child})[0]

    def test_child_reuses_parent_requirement_without_copying_it(self):
        for extra in ('', '- **WEST** — Report weekly.\n'):
            with self.subTest(extra=extra):
                model = self.child_model(extra=extra)
                self.assertEqual(model.errors, [])
                (address, _, _), = model.reused_requirements['claims.west']
                self.assertEqual(address, 'claims#Requirements[SPEED]')
                self.assertEqual(model.confirmed_requirement(address), model.reqs['claims', 'SPEED']['bullet'])
                self.assertIsNone(model.resolve('claims.west#Requirements[SPEED]'))
                self.assertEqual(model.resolve('claims.west#Requirements[WEST]'), 'requirement' if extra else None)

    def test_child_reuse_needs_82_and_a_confirmed_parent_requirement(self):
        pending = MODEL.replace('Mira, 2026-12-18, ', '')
        inferred = pending.replace('nature: subject', 'nature: subject\nprovenance: inferred')
        for model, expected in ((self.child_model(label='MISSING'), 'claims#Requirements[MISSING]'),
                                (self.child_model(parent=pending), 'claims#Requirements[SPEED]'),
                                (self.child_model(parent=inferred), 'claims#Requirements[SPEED]'),
                                (self.child_model(version='8.1'), 'requires AIM 8.2')):
            with self.subTest(expected=expected):
                self.assertTrue(any(path == 'claims.west.aim' and expected in msg
                                    for path, _, msg in model.errors), model.errors)

    def test_wrapped_proposals_cannot_be_reused(self):
        pending = MODEL.replace('Mira, 2026-12-18, ', '')
        for wrap in ('\n  ', '\n', '\n    ', '\n\n  '):
            with self.subTest(wrap=wrap):
                parent = pending.replace(' — from: proposed', wrap + '— from: proposed')
                model = self.child_model(parent=parent)
                self.assertEqual(model.proposed, 1)
                self.assertIsNone(model.confirmed_requirement('claims#Requirements[SPEED]'))
                self.assertTrue(any('INVALID_REQUIREMENT_REUSE' in msg for _, _, msg in model.errors))

    def test_numeric_continuation_keeps_citations_and_proposal_with_the_declaration(self):
        pending = (MODEL.replace('Mira, 2026-12-18, ', '')
                   .replace('## Requirements', '   ##\tRequirements  ##')
                   .replace('- **SPEED**', ' -\t**SPEED**')
                   .replace('within three days.', 'by working day\n    5.')
                   .replace(' — from: proposed by', '\n    —\n    from:\n    proposed\n    by'))
        model = self.child_model(parent=pending)
        req = model.reqs['claims', 'SPEED']
        self.assertIn('working day 5.', req['bullet'])
        self.assertEqual(req['sources'], (POLICY, ROW))
        self.assertEqual(req['history']['proposed_by'], 'Amy')
        self.assertEqual(model.proposed, 1)
        self.assertFalse(model.reusers)
        self.assertEqual(len(model.errors), 1, model.errors)
        self.assertIn('INVALID_REQUIREMENT_REUSE', model.errors[0][2])

    def test_unattached_paragraph_reports_its_own_line(self):
        parent = MODEL.replace('Minimize cost.', 'Minimize cost.\n\n— from: proposed')
        model = self.model(parent)
        self.assertEqual(len(model.errors), 1, model.errors)
        path, no, message = model.errors[0]
        self.assertIn('Requirements', message)
        self.assertEqual(model.files[path].splitlines()[no - 1], '— from: proposed')

    def test_only_the_approved_requirement_is_reusable_in_an_inferred_file(self):
        fields = ['provenance: ' + value for value in
                  ('inferred', "'inferred'", 'inferred # draft', "'inferred' # draft", '"inferred" # draft')]
        for field in [*fields, '"provenance": inferred', "'provenance': inferred"]:
            with self.subTest(field=field):
                parent = MODEL.replace('nature: subject', f'nature: subject\n{field}')
                approved = self.child_model(label='SPEED', parent=parent)
                self.assertEqual(approved.errors, [])
                self.assertEqual(approved.reusers['claims#Requirements[SPEED]'], {'claims.west'})
                self.assertIn('claims.aim', approved.relations.inferred)
                self.assertIsNone(approved.confirmed_requirement('claims#Requirements[COST]'))
                model = self.child_model(label='COST', parent=parent)
                self.assertTrue(any('INVALID_REQUIREMENT_REUSE' in msg for _, _, msg in model.errors))
                self.assertFalse(model.reusers)

    def test_yaml_comments_leave_hashes_and_quoted_words_intact(self):
        meta, _, _ = frontmatter("""---
display: 'Owner''s #1' # outside
owner: "Mira #2" # outside
record: claims#Record:Limit # outside
---
""")
        self.assertEqual(meta, {'display': ("Owner's #1", 2), 'owner': ('Mira #2', 3),
                                'record': ('claims#Record:Limit', 4)})

    def test_local_calendar_does_not_rebind_a_shared_requirement(self):
        parent = MODEL.replace('aim: claims\n', 'aim: claims\ncalendar: DE\n').replace(
            'Review within three days.', 'Review within three working days using the DE calendar.')
        files = self.child_model(parent=parent).files.copy()
        files['claims.west.aim'] = files['claims.west.aim'].replace('parent: claims\n',
                                                                  'parent: claims\ncalendar: CH-ZH\n')
        model, _ = check(ROOT, files)
        self.assertEqual(model.errors, [])
        (address, _, _), = model.reused_requirements['claims.west']
        self.assertEqual(address, 'claims#Requirements[SPEED]')
        self.assertIn('using the DE calendar.', model.confirmed_requirement(address))
        self.assertEqual(model.reqs['claims', 'SPEED']['sources'], (POLICY, ROW))

    def test_descendant_reuses_original_without_intermediate_declarations(self):
        files = self.child_model().files.copy()
        files['review.aim'] = ('---\naim: claims.west.review\nparent: claims.west\nkind: intent\nnature: subject\n---\n'
                               '# Review\n## Summary\nReview claims.\n## Requirements\n- `claims#Requirements[SPEED]`\n')
        middle = files['claims.west.aim']
        local = middle.replace('- `claims#Requirements[SPEED]`', '- **WEST** — Report weekly.')
        for body in (local, middle):
            with self.subTest(middle=body):
                model, _ = check(ROOT, {**files, 'claims.west.aim': body})
                self.assertEqual(model.errors, [])
                (address, _, _), = model.reused_requirements['claims.west.review']
                self.assertEqual(address, 'claims#Requirements[SPEED]')
                self.assertIsNone(model.resolve('claims.west#Requirements[SPEED]'))
                self.assertIsNone(model.resolve('claims.west.review#Requirements[SPEED]'))

        alias = files['review.aim'].replace('claims#', 'claims.west#')
        for change in ({'review.aim': alias}, {'claims.west.aim': local.replace('parent: claims\n', '')}):
            with self.subTest(change=change):
                model, _ = check(ROOT, {**files, **change})
                self.assertTrue(any(path == 'review.aim' and 'INVALID_REQUIREMENT_REUSE' in msg
                                    for path, _, msg in model.errors), model.errors)

    def test_reuse_checks_the_declared_parent_and_allows_no_local_overrides(self):
        files = self.child_model().files.copy()
        child = files['claims.west.aim']
        files['claims.east.aim'] = child.replace('claims.west', 'claims.east').replace(
            '- `claims#Requirements[SPEED]`', '- **SPEED** — Decide within two days.')
        for altered in (child.replace('claims#', 'claims.east#'),
                        child.replace('parent: claims\n', ''),
                        child.replace('parent: claims', 'parent: claims.east').replace('claims#', 'claims.east#'),
                        child.replace('[SPEED]`', '[SPEED]` (should)'),
                        child.replace('[SPEED]`', '[SPEED]` — from: local policy')):
            with self.subTest(child=altered):
                model, _ = check(ROOT, {**files, 'claims.west.aim': altered})
                self.assertEqual(len(model.errors), 1, model.errors)
                path, _, message = model.errors[0]
                self.assertEqual(path, 'claims.west.aim')
                self.assertIn('INVALID_REQUIREMENT_REUSE', message)

    def test_either_or_both_sources_flag_only_the_affected_requirement(self):
        before = self.model(MODEL)
        req = before.reqs['claims', 'SPEED']
        self.assertEqual(req['sources'], (POLICY, ROW))
        self.assertEqual(req['over'], ['claims#Requirements[COST]'])
        self.assertEqual(req['history']['approved_by'], 'Mira')
        self.assertEqual(req['history']['proposed_by'], 'Amy')
        for changed in ((POLICY,), (ROW,), (POLICY, ROW)):
            with self.subTest(changed=changed):
                body = MODEL
                if POLICY in changed:
                    body = body.replace('regional limit', 'national limit')
                if ROW in changed:
                    body = body.replace('days: 3', 'days: 4')
                after = self.model(body, before)
                notes = self.stale(after)
                self.assertEqual(len(notes), 1, notes)
                self.assertIn('claims#Requirements[SPEED]', notes[0])
                for source in (POLICY, ROW):
                    self.assertEqual(source in notes[0], source in changed)
                self.assertEqual(after.reqs['claims', 'SPEED'], req)

    def test_approval_or_unrelated_changes_do_not_signal_a_source_change(self):
        pending = self.model(MODEL.replace('Mira, 2026-12-18, ', ''))
        self.assertTrue(pending.reqs['claims', 'SPEED']['proposed'])
        self.assertEqual(pending.reqs['claims', 'SPEED']['sources'], (POLICY, ROW))
        self.assertEqual(self.stale(self.model(MODEL, pending)), [])
        unrelated = MODEL.replace('days: 5', 'days: 6').replace('# Claims\n', '# Claims\n\n')
        self.assertEqual(self.stale(self.model(unrelated, self.model(MODEL))), [])

    def limit(self, declaration, value, *, entries=False, extra='', previous=None):
        body = MODEL.split('days: integer')[0].replace(ROW, 'claims#Record:Limit[West]')
        body += f'amount: {declaration} required\nunused: decimal optional unit(EUR)\n```\n'
        files = {'AGENTS.md': '---\naim_version: "8.2"\n---\n'}
        if entries:
            files['claims.Limit.entries.aim'] = (
                '---\naim: claims\nkind: entries\nrecord: claims#Record:Limit\n---\n'
                f'# Limits\n## Limit: West\n- amount: {value}\n')
        else:
            body += f'### Rows\n- **West**\n  - amount: {value}\n'
        files['claims.aim'] = body + extra
        return check(ROOT, files, previous=previous)[0]

    def test_cited_values_include_type_and_selected_unit_only(self):
        for entries in (False, True):
            with self.subTest(entries=entries):
                before = self.limit('decimal unit(EUR)', '1', entries=entries)
                self.assertEqual(before.errors, [])
                for declaration, value in [('decimal unit(USD)', '1'), ('decimal', '1'),
                                           ('integer unit(EUR)', '1'), ('decimal unit(EUR, USD)', '1 USD')]:
                    after = self.limit(declaration, value, entries=entries, previous=before)
                    note, = self.stale(after)
                    self.assertIn('Changed: claims#Record:Limit[West].', note)
                plain = self.limit('decimal', '1', entries=entries)
                note, = self.stale(self.limit('boolean', 'true', entries=entries, previous=plain))
                self.assertIn('Changed: claims#Record:Limit[West].', note)
                same = self.limit('decimal unit(USD, EUR)', '1.00 EUR', entries=entries, previous=before)
                self.assertEqual(self.stale(same), [])
                files = same.files.copy()
                files['claims.aim'] = files['claims.aim'].replace('USD, EUR', 'EUR, CHF').replace(
                    'optional unit(EUR)', 'optional unit(USD)')
                self.assertEqual(self.stale(check(ROOT, files, previous=same)[0]), [])

    def test_cited_key_and_reference_values_follow_their_effective_type(self):
        rates = ('## Record: Rate\n### Summary\nRegional rate.\n### Schema\n```schema\n'
                 'cost: decimal required unique key unit(EUR)\n```\n### Rows\n- **1**\n')
        link = '[Rate](aim:claims#Record:Rate[1])'
        for entries, value in [(False, '1'), (False, link), (True, link)]:
            with self.subTest(entries=entries, value=value):
                before = self.limit('ref(claims#Rate.cost)', value, entries=entries, extra=rates)
                self.assertEqual(before.errors, [])
                changed = rates.replace('unit(EUR)', 'unit(USD)')
                after = self.limit('ref(claims#Rate.cost)', value, entries=entries, extra=changed, previous=before)
                note, = self.stale(after)
                self.assertIn('Changed: claims#Record:Limit[West].', note)
                same = self.limit('ref(claims#Rate.cost)', value.replace('[1]', '[1.00]'), entries=entries,
                                  extra=rates.replace('**1**', '**1.0**'), previous=before)
                self.assertEqual(self.stale(same), [])
        body = MODEL.split('## Record: Limit')[0].replace(ROW, 'claims#Record:Rate[1]') + rates
        note, = self.stale(self.model(body.replace('unit(EUR)', 'unit(USD)'), self.model(body)))
        self.assertIn('Changed: claims#Record:Rate[1].', note)

    def test_literal_reference_uses_the_non_key_target_unit(self):
        rates = ('## Record: Rate\n### Summary\nRegional rate.\n### Schema\n```schema\n'
                 'name: string required unique key\ncost: decimal required unique unit(EUR)\n'
                 '```\n### Rows\n- **Standard**\n  - cost: 1\n')
        for entries in (False, True):
            with self.subTest(entries=entries):
                before = self.limit('ref(claims#Rate.cost)', '1', entries=entries, extra=rates)
                self.assertEqual(before.errors, [])
                after = self.limit('ref(claims#Rate.cost)', '1', entries=entries,
                                   extra=rates.replace('unit(EUR)', 'unit(USD)'), previous=before)
                note, = self.stale(after)
                self.assertIn('Changed: claims#Record:Limit[West].', note)

    def test_explicit_reference_unit_matches_the_target_in_either_order(self):
        rates = ('## Record: Rate\n### Summary\nRegional rate.\n### Schema\n```schema\n'
                 'name: string required unique key\ncost: decimal required unique unit(EUR)\n'
                 '```\n### Rows\n- **Standard**\n  - cost: 1\n')
        ref = 'ref(claims#Rate.cost)'
        for entries in (False, True):
            before = self.limit('decimal ' + ref, '1', entries=entries, extra=rates)
            self.assertEqual(before.errors, [])
            for declaration in (f'decimal unit(EUR) {ref}', f'decimal {ref} unit(EUR)'):
                with self.subTest(entries=entries, declaration=declaration):
                    same = self.limit(declaration, '1', entries=entries, extra=rates, previous=before)
                    self.assertEqual(self.stale(same), [])
                    wrong = self.limit(declaration.replace('EUR', 'USD'), '1', entries=entries,
                                       extra=rates, previous=before)
                    error, = wrong.errors
                    self.assertIn('REF_TYPE_MISMATCH', error[2])
                    self.assertIn('EUR', error[2])
                    self.assertIn('USD', error[2])
                    several = rates.replace('unit(EUR)', 'unit(EUR, USD)').replace('cost: 1', 'cost: 1 EUR')
                    matching = self.limit(declaration.replace('EUR', 'USD, EUR'), '1 EUR',
                                          entries=entries, extra=several)
                    self.assertEqual(matching.errors, [])

    def test_equivalent_row_citations_keep_their_reliance_on_the_source(self):
        for entries in (False, True):
            with self.subTest(entries=entries):
                before = self.limit('decimal unit(EUR)', '1', entries=entries)
                files = before.files.copy()
                files['claims.aim'] = files['claims.aim'].replace('Limit[West]', 'Limit[%57est]')
                self.assertEqual(self.stale(check(ROOT, files, previous=before)[0]), [])
                files['claims.aim'] = files['claims.aim'].replace('unit(EUR)', 'unit(USD)')
                after, _ = check(ROOT, files, previous=before)
                note, = self.stale(after)
                self.assertIn('Changed: claims#Record:Limit[%57est].', note)
                restored, _ = check(ROOT, before.files, previous=after)
                note, = self.stale(restored)
                self.assertIn('Changed: claims#Record:Limit[West].', note)

    def test_citation_identity_uses_typed_keys_without_coercing_text_or_decoding_twice(self):
        body = MODEL.replace(ROW, 'claims#Record:Limit[1]').replace('**"EU,West"**', '**1**')
        numeric = body.replace('region: string', 'region: decimal').replace('**East**', '**2**')
        updated = numeric.replace('Limit[1]', 'Limit[1.00]').replace('days: 3', 'days: 4')
        note, = self.stale(self.model(updated, self.model(numeric)))
        self.assertIn('Changed: claims#Record:Limit[1.00].', note)
        for key, address in [('1.00', '1.00'), ('%31', '%2531')]:
            with self.subTest(key=key):
                original = body.replace('**East**', f'**"{key}"**')
                updated = original.replace('Limit[1]', f'Limit[{address}]').replace('days: 5', 'days: 8')
                self.assertEqual(self.stale(self.model(updated, self.model(original))), [])
                added = original.replace(f', claims#Record:Limit[1]', '')
                self.assertEqual(self.stale(self.model(updated, self.model(added))), [])

    def test_respelled_row_key_still_reports_changed_implicit_unit_or_type(self):
        def limit(kind, key, citation):
            return (MODEL.split('- **East**')[0].replace(ROW, f'claims#Record:Limit[{citation}]')
                    .replace('region: string', f'region: {kind}').replace('**"EU,West"**', f'**{key}**'))

        before = self.model(limit('decimal unit(EUR)', '1', '1'))
        self.assertEqual(before.errors, [])
        for kind, address in [('decimal unit(USD)', '%31'), ('decimal unit(USD)', '1.00'), ('string', '%31')]:
            with self.subTest(kind=kind, address=address):
                note, = self.stale(self.model(limit(kind, '1', address), before))
                self.assertIn(f'Changed: claims#Record:Limit[{address}].', note)
        for kind, key in [('boolean', 'true'), ('string', '1.00'), ('decimal unit(EUR)', '1.00')]:
            with self.subTest(kind=kind, key=key):
                self.assertEqual(self.stale(self.model(limit(kind, key, key), before)), [])
        multi = 'decimal unit(EUR, USD)'
        euros = self.model(limit(multi, '1 EUR', '1%20EUR'))
        self.assertEqual(euros.errors, [])
        self.assertEqual(self.stale(self.model(limit(multi, '1 USD', '1%20USD'), euros)), [])

    def test_source_confirmation_follows_each_declaration_and_event_emitter(self):
        event = 'claims#Event:Submitted'
        body, facets = MODEL.replace(ROW, f'{ROW}, {event}').split('## Knowledge: ')
        policy, rows = facets.split('## Record: ')
        files = self.model(MODEL).files.copy()
        files['claims.aim'] = body
        siblings = {
            'knowledge': '## Knowledge: ' + policy,
            'record': '## Record: ' + rows,
            'event': '## Event: Submitted\n### Summary\nA claim arrived.\n',
            'operation': '## Operation: Submit\n### Summary\nSubmit a claim.\n'
                         f'### Ensures\n- [emits](aim:{event})\n',
        }
        for kind, facet in siblings.items():
            files[f'claims.{kind}.aim'] = f'---\naim: claims\nkind: {kind}\n---\n# Claims\n{facet}'
        before, _ = check(ROOT, files)
        self.assertEqual(before.errors, [])
        for kind, address in [('knowledge', POLICY), ('record', ROW), ('event', event), ('operation', event)]:
            with self.subTest(kind=kind):
                path = f'claims.{kind}.aim'
                draft = files[path].replace('aim: claims', 'aim: claims\nprovenance: inferred')
                after, _ = check(ROOT, {**files, path: draft}, previous=before)
                restored, _ = check(ROOT, files, previous=after)
                for model in (after, restored):
                    note, = self.stale(model)
                    self.assertIn(f'Changed: {address}.', note)

    def test_ancestor_citation_uses_effective_confirmation_including_individual_approval(self):
        declarations = MODEL.split('## Knowledge:')[0].replace(f' — from [{POLICY}, {ROW}]', '')
        declarations += '- **DRAFT** — Change the limit. — from: proposed by Amy, 2026-12-17\n'
        sources = ', '.join(f'claims#Requirements[{label}]' for label in ('COST', 'SPEED', 'DRAFT'))
        before = self.child_model(parent=declarations, extra=f'- **WEST** — Report weekly. — from [{sources}]\n')
        self.assertEqual(before.errors, [])
        inferred = declarations.replace('nature: subject', 'nature: subject\nprovenance: inferred')
        after, _ = check(ROOT, {**before.files, 'claims.aim': inferred}, previous=before)
        note, = self.stale(after)
        self.assertIn('claims.west#Requirements[WEST]', note)
        self.assertIn('Changed: claims#Requirements[COST].', note)
        self.assertIsNotNone(after.confirmed_requirement('claims#Requirements[SPEED]'))

    def test_bad_second_citation_still_fails_after_approval(self):
        missing = 'claims#Record:Limit[Missing]'
        model = self.model(MODEL.replace(ROW, missing))
        self.assertTrue(any(missing in msg for _, _, msg in model.errors), model.errors)

    def test_requirement_citations_follow_the_declared_ancestor_chain(self):
        files = self.child_model().files.copy()
        child = files['claims.west.aim'].replace('- `claims#Requirements[SPEED]`',
                                                '- **WEST** — Decide promptly.')
        files['claims.east.aim'] = child.replace('claims.west', 'claims.east')
        files['review.aim'] = child.replace('claims.west', 'claims.west.review').replace(
            'parent: claims\n', 'parent: claims.west\n')
        for target in ('claims.west', 'claims.east', 'claims.west.review'):
            with self.subTest(target=target):
                address = f'{target}#Requirements[WEST]'
                citation = f' — from [{POLICY}, {address}]'
                files['claims.west.aim'] = child.replace('promptly.', 'promptly.' + citation)
                model, _ = check(ROOT, files)
                self.assertEqual(len(model.errors), 1, model.errors)
                path, _, message = model.errors[0]
                self.assertEqual(path, 'claims.west.aim')
                self.assertIn('FROM_NOT_A_SOURCE', message)
                self.assertIn(address, message)

        files['claims.west.aim'] = child
        files['review.aim'] = files['review.aim'].replace(
            'promptly.', 'promptly. — from [claims#Requirements[SPEED]]')
        model, _ = check(ROOT, files)
        self.assertEqual(model.errors, [])
        self.assertFalse(model.reusers)
        files['claims.west.aim'] = child.replace('parent: claims\n', '')
        model, _ = check(ROOT, files)
        self.assertTrue(any('FROM_NOT_A_SOURCE' in msg for _, _, msg in model.errors))

    def test_legacy_citation_check_is_unchanged(self):
        body = MODEL.split('- **SPEED**')[0] + '- **LOCAL** — Review. — from [claims#Requirements[COST]]\n'
        model, _ = check(ROOT, {'AGENTS.md': '---\naim_version: 8.1\n---\n', 'claims.aim': body})
        self.assertEqual(model.errors, [])

    def test_change_of_emitter_flags_an_unchanged_event(self):
        event = 'claims#Event:Submitted'
        body = MODEL.replace(ROW, event) + (
            '## Event: Submitted\n### Summary\nA claim arrived.\n'
            f'## Operation: Submit\n### Summary\nSubmit a claim.\n### Ensures\n- [emits](aim:{event})\n')
        short = body.replace(f'aim:{event}', 'aim:#Event:Submitted')
        self.assertEqual(self.stale(self.model(short, self.model(body))), [])
        for source in (body, short):
            with self.subTest(source=source):
                after = self.model(source.replace('Operation: Submit', 'Operation: Import'), self.model(source))
                self.assertTrue(any(event in msg for msg in self.stale(after)))

    def test_indented_words_belong_to_the_cited_row_only(self):
        body = MODEL.replace('**"EU,West"**', '**"EU,West"** — Regional limit\n  for new claims\n  in winter.')
        body = body.replace('**East**', '**East** — Another limit\n  in summer.')
        before = self.model(body)
        self.assertEqual(self.stale(self.model(body.replace('summer', 'autumn'), before)), [])
        notes = self.stale(self.model(body.replace('winter', 'spring'), before))
        self.assertEqual(len(notes), 1)
        self.assertIn(ROW, notes[0])
        self.assertNotIn(POLICY, notes[0])

    def test_external_changes_use_the_previous_snapshot(self):
        source = 'office/rules#Knowledge:Limit'
        with TemporaryDirectory() as root:
            rules = Path(root, 'office', 'aim', 'rules')
            rules.mkdir(parents=True)
            (rules.parents[1] / 'AGENTS.md').write_text('---\naim_version: "8.2"\n---\n', encoding='utf-8')
            path = rules / 'rules.aim'
            files = {'AGENTS.md': '---\naim_version: "8.2"\nmodels:\n  office: office\n---\n',
                     'claims.aim': MODEL.replace(ROW, source)}
            text = ('---\naim: rules\nkind: intent\nnature: subject\n---\n'
                    '## Knowledge: Limit\n### Summary\nThree days.\n')
            path.write_text(text, encoding='utf-8')
            before, _ = check(root, files)
            path.write_text(text.replace('aim: rules', 'aim: rules\nprovenance: inferred'), encoding='utf-8')
            inferred, _ = check(root, files, previous=before)
            self.assertTrue(any(source in msg for msg in self.stale(inferred)))
            path.write_text(text.replace('Three', 'Four'), encoding='utf-8')
            after, _ = check(root, files, previous=before)
            self.assertTrue(any(source in msg for msg in self.stale(after)))
            offline = {**files, 'AGENTS.md': files['AGENTS.md'].replace('office: office', 'office: unavailable')}
            unchecked, _ = check(root, offline, previous=after)
            self.assertEqual(self.stale(unchecked), [])
            self.assertTrue(any('MODEL_UNVERIFIABLE' in msg and source in msg for _, _, msg in unchecked.notes))

    def test_report_flags_an_ancestor_requirement_without_rewriting_the_child(self):
        with TemporaryDirectory() as root:
            old, new = (Path(root, name) for name in ('old', 'new'))
            for base, limit in ((old, 3), (new, 4)):
                folder = base / 'aim' / 'claims' / 'west'
                folder.mkdir(parents=True)
                (base / 'AGENTS.md').write_text('---\naim_version: "8.2"\n---\n', encoding='utf-8')
                (folder.parent / 'claims.aim').write_text(
                    '---\naim: claims\nkind: intent\nnature: subject\n---\n'
                    f'## Requirements\n- **LIMIT** — Decide within {limit} days.\n', encoding='utf-8')
                child = folder / 'claims.west.aim'
                content = ('---\naim: claims.west\nparent: claims\nkind: intent\nnature: subject\n---\n'
                           f'## Requirements\n- **WEST** — Follow the limit. — from [claims#Requirements[LIMIT]] — from: {APPROVAL}\n')
                child.write_text(content, encoding='utf-8')
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(['--against', str(old), str(new)]), 0)
            self.assertIn('STALE_SOURCE', output.getvalue())
            self.assertIn('claims.west#Requirements[WEST]', output.getvalue())
            self.assertIn('claims#Requirements[LIMIT]', output.getvalue())
            self.assertNotIn('Shared requirement impact', output.getvalue())
            self.assertEqual(child.read_text(encoding='utf-8'), content)
