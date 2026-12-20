"""Preserve the authority and exact text of Entries when a Record moves."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .check import check, follow_modelrefs, load
else:
    from check import check, follow_modelrefs, load


PREVIEW = '---\naim_version: "8.2"\n---\n'
DIARY = Path(__file__).parent / 'diary'
ROOT = 'aim/diary/diary.aim'
JOURNAL = 'aim/diary/diary.DiaryEntry.entries.aim'
PEOPLE = 'aim/diary/person/diary.person.entries.aim'
MOODS = 'aim/diary/mood/diary.mood.aim'
MOVES = {'diary#Record:Person': 'diary.person', 'diary#Record:Mood': 'diary.mood'}


class RecordPromotion(unittest.TestCase):
    def setUp(self):
        files = load(DIARY)
        files['AGENTS.md'] = PREVIEW
        self.excerpt = '\nThe link I copied was [Calm](aim:diary#Record:Mood[calm]).\n'
        files[JOURNAL] = files[JOURNAL].replace('Person[Anna]', 'Person[%41nna]') + self.excerpt
        self.before, _ = check(DIARY, files)
        self.assertEqual(self.before.errors, [])
        # Stage a move of both a list of Entries and the stated rows of another Record.
        self.staged = files.copy()
        head, rest = files[ROOT].split('## Record: Person\n')
        people, rest = rest.split('## Record: Mood\n')
        moods, rest = rest.split('## Record: DiaryEntry\n')
        self.staged[ROOT] = (head + '## Record: DiaryEntry\n' + rest.replace(
            'ref(diary#Mood.id)', 'ref(diary.mood#id)').replace('list(diary#Person)', 'list(diary.person)') +
            '\n## Children\n- [person](./person/diary.person.aim)\n- [mood](./mood/diary.mood.aim)\n')
        for child, body in [('person', people), ('mood', moods)]:
            self.staged[f'aim/diary/{child}/diary.{child}.aim'] = (
                f'---\naim: diary.{child}\nkind: intent\nnature: record\nparent: diary\n---\n'
                f'# {child.title()}\n' + body.replace('### ', '## ') +
                '\n## Requirements\n- `diary#Requirements[MINE]`\n')
        self.staged[PEOPLE] = self.staged.pop('aim/diary/diary.Person.entries.aim').replace(
            'aim: diary\n', 'aim: diary.person\n').replace('diary#Record:Person', 'diary.person').replace(
            '## Person:', '## Entry:')

    def test_move_preserves_entry_words_labels_keys_and_origin_on_disk(self):
        for kind in ('list(diary.person)', 'list(ref(diary.person#id))'):
            with self.subTest(kind=kind), TemporaryDirectory() as work:
                staged = self.staged.copy()
                staged[ROOT] = staged[ROOT].replace('list(diary.person)', kind)
                result = follow_modelrefs(self.before, staged, MOVES)
                expected = self.before.files[JOURNAL].removesuffix(self.excerpt)
                for old, new in MOVES.items():
                    expected = expected.replace(old, new)
                self.assertEqual(result[JOURNAL], expected + self.excerpt)
                self.assertEqual(staged[JOURNAL], self.before.files[JOURNAL])
                for path, content in result.items():
                    target = Path(work, path)
                    target.parent.mkdir(exist_ok=True, parents=True)
                    target.write_text(content, encoding='utf-8')
                after, _ = check(work)
                self.assertEqual(after.errors + after.notes, [])
                self.assertEqual(after.proposed, self.before.proposed)
                self.assertEqual(after.find_row('diary.person[Anna]').values['name'][0], 'Anna')
                self.assertEqual(after.find_row('diary.mood[calm]').values['label'][0], 'Calm')
                self.assertEqual(after.files[JOURNAL], expected + self.excerpt)
                self.assertEqual(after.files[PEOPLE], self.staged[PEOPLE])

    def test_missing_or_changed_key_stops_the_entire_move(self):
        for path, old, new in [(PEOPLE, 'Entry: Anna', 'Entry: Anne'), (MOODS, '**calm**', '**quiet**')]:
            with self.subTest(path=path):
                staged = {**self.staged, path: self.staged[path].replace(old, new)}
                with self.assertRaisesRegex(ValueError, 'same row'):
                    follow_modelrefs(self.before, staged, MOVES)
                self.assertEqual(staged[JOURNAL], self.before.files[JOURNAL])

    def test_move_rejects_edits_to_original_entry_links_even_if_already_repointed(self):
        source = self.staged[JOURNAL]
        for old, new in [('Mood[calm]', 'Mood[restless]'),
                         ('diary#Record:Mood[calm]', 'diary.mood[restless]'),
                         ('[Calm]', '[Restless]'),
                         (' — from: proposed by Claude, 2026-11-28', ''),
                         ('- mood: [Calm](aim:diary#Record:Mood[calm])\n', ''),
                         ('- mentions:', '- mentions: — from: proposed'),
                         ('## DiaryEntry: 2026-11-21', '## DiaryEntry: 2026-11-21 — from: Mia')]:
            with self.subTest(old=old, new=new):
                staged = {**self.staged, JOURNAL: source.replace(old, new, 1)}
                with self.assertRaisesRegex(ValueError, 'typed link'):
                    follow_modelrefs(self.before, staged, MOVES)

    def test_link_order_is_checked_within_the_original_entry_field(self):
        anna = '  - [Anna](aim:diary#Record:Person[%41nna])'
        ben = '  - [Ben](aim:diary#Record:Person[Ben])'
        source = self.before.files.copy()
        source['aim/diary/diary.Person.entries.aim'] += '\n## Person: Ben\n- name: Ben\n'
        source[JOURNAL] = source[JOURNAL].replace(anna, anna + '\n' + ben, 1)
        before, _ = check(DIARY, source)
        self.assertEqual(before.errors, [])
        self.staged[PEOPLE] += '\n## Entry: Ben\n- name: Ben\n'
        self.staged[JOURNAL] = self.staged[JOURNAL].replace(anna, ben + '\n' + anna, 1)
        with self.assertRaisesRegex(ValueError, 'Changed typed link'):
            follow_modelrefs(before, self.staged, MOVES)

    def test_already_repointed_links_still_check_confirmation_and_allow_unrelated_edits(self):
        staged = follow_modelrefs(self.before, self.staged, MOVES)
        staged[JOURNAL] = staged[JOURNAL].replace('# Journal', '# Journal\n\n').replace('the train', 'the bus')
        self.assertEqual(follow_modelrefs(self.before, staged, MOVES), staged)
        staged[PEOPLE] = staged[PEOPLE].replace('kind:', 'provenance: inferred\nkind:', 1)
        with self.assertRaisesRegex(ValueError, 'confirmed .* to inferred'):
            follow_modelrefs(self.before, staged, MOVES)

    def test_links_follow_the_containing_entry_when_its_own_record_moves(self):
        prefix, rest = self.staged[ROOT].split('## Record: DiaryEntry\n')
        body, tail = rest.split('## Knowledge: Journal\n')
        self.staged[ROOT] = (prefix + '## Knowledge: Journal\n' + tail.replace(
            'entries:diary#Record:DiaryEntry', 'entries:diary.entry') + '- [entry](./entry/diary.entry.aim)\n')
        self.staged['aim/diary/entry/diary.entry.aim'] = (
            '---\naim: diary.entry\nkind: intent\nnature: record\nparent: diary\n---\n# Entry\n'
            + body.replace('### ', '## ').replace('diary#DiaryEntry.id', 'diary.entry#id')
            + '## Requirements\n- `diary#Requirements[MINE]`\n')
        path = 'aim/diary/entry/diary.entry.entries.aim'
        self.staged[path] = self.staged.pop(JOURNAL).replace('aim: diary\n', 'aim: diary.entry\n').replace(
            'record: "diary#Record:DiaryEntry"', 'record: diary.entry').replace('## DiaryEntry:', '## Entry:')
        result = follow_modelrefs(self.before, self.staged, {**MOVES, 'diary#Record:DiaryEntry': 'diary.entry'})
        self.assertIn('[21 November](aim:diary.entry[2026-11-21])', result[path])
        self.assertIn('[Calm](aim:diary.mood[calm])', result[path])

    def test_confirmed_facet_or_linked_entry_cannot_move_to_an_inferred_file(self):
        for path in (MOODS, PEOPLE):
            with self.subTest(path=path):
                inferred = self.staged[path].replace('kind:', 'provenance: inferred\nkind:', 1)
                staged = {**self.staged, path: inferred}
                with self.assertRaisesRegex(ValueError, 'confirmed .* to inferred'):
                    follow_modelrefs(self.before, staged, MOVES)
                self.assertEqual(staged[JOURNAL], self.before.files[JOURNAL])

    def test_sibling_provenance_is_independent_of_the_confirmed_parent(self):
        files = self.before.files.copy()
        head, rest = files[ROOT].split('## Record: Mood\n')
        mood, tail = rest.split('## Record: DiaryEntry\n')
        files[ROOT] = head + '## Record: DiaryEntry\n' + tail
        sibling = 'aim/diary/diary.record.aim'
        files[sibling] = '---\naim: diary\nkind: record\n---\n# Records\n## Record: Mood\n' + mood
        staged = {**self.staged, MOODS: self.staged[MOODS].replace('kind:', 'provenance: inferred\nkind:', 1)}
        before, _ = check(DIARY, files)
        self.assertEqual(before.errors, [])
        with self.assertRaisesRegex(ValueError, 'confirmed diary#Record:Mood to inferred'):
            follow_modelrefs(before, staged, MOVES)
        files[sibling] = files[sibling].replace('kind:', 'provenance: inferred\nkind:', 1)
        inferred, _ = check(DIARY, files)
        self.assertEqual(inferred.errors, [])
        self.assertEqual(follow_modelrefs(inferred, staged, MOVES)[MOODS], staged[MOODS])

    def test_linked_key_preserves_the_unit_even_when_the_number_is_unchanged(self):
        parent = ('---\naim: claims\nkind: intent\nnature: subject\n---\n# Claims\n## Summary\nKeep limits.\n'
                  '## Requirements\n- **KEEP** — Keep limits.\n')
        limit = ('### Summary\nA limit.\n### Schema\n```schema\namount: decimal required unique key unit(EUR)\n'
                 '```\n### Rows\n- **100**\n')
        vote = ('## Record: Vote\n### Summary\nA vote.\n### Schema\n```schema\nid: string required unique key\n'
                'threshold: ref(claims#Limit.amount)\n```\n')
        entries = ('---\naim: claims\nkind: entries\nrecord: claims#Record:Vote\n---\n# Votes\n## Vote: a\n'
                   '- threshold: [100 EUR](aim:claims#Record:Limit[100]) — from: Mia\n')
        files = {'AGENTS.md': PREVIEW, 'claims.aim': parent + '## Record: Limit\n' + limit + vote,
                 'claims.Vote.entries.aim': entries}
        before, _ = check(DIARY, files)
        self.assertEqual(before.errors, [])
        moves = {'claims#Record:Limit': 'claims.limit'}
        files['claims.aim'] = (parent + vote.replace('claims#Limit.amount', 'claims.limit#amount')
                               + '## Children\n- [limit](./limit/claims.limit.aim)\n')
        files['claims.limit.aim'] = (
            '---\naim: claims.limit\nkind: intent\nnature: record\nparent: claims\n---\n# Limit\n'
            + limit.replace('### ', '## ') + '## Requirements\n- `claims#Requirements[KEEP]`\n')
        result = follow_modelrefs(before, files, moves)
        self.assertEqual(result['claims.Vote.entries.aim'], entries.replace('claims#Record:Limit', 'claims.limit'))
        files['claims.limit.aim'] = files['claims.limit.aim'].replace('unit(EUR)', 'unit(USD)')
        with self.assertRaisesRegex(ValueError, 'key of .* changed'):
            follow_modelrefs(before, files, moves)
        self.assertEqual(files['claims.Vote.entries.aim'], entries)
        files['claims.Vote.entries.aim'] = result['claims.Vote.entries.aim']
        with self.assertRaisesRegex(ValueError, 'key of .* changed'):
            follow_modelrefs(before, files, moves)

    def test_promoted_list_name_and_heading_are_checked_separately(self):
        files = follow_modelrefs(self.before, self.staged, MOVES)
        bad = {**files, PEOPLE: files[PEOPLE].replace('## Entry:', '## Person:')}
        model, _ = check(DIARY, bad)
        self.assertTrue(any("No Record 'Person'" in msg for _, _, msg in model.errors))
        files[PEOPLE.replace('.entries.', '.Entry.entries.')] = files.pop(PEOPLE)
        model, _ = check(DIARY, files)
        self.assertEqual(len(model.errors), 1, model.errors)
        self.assertIn('diary.person.entries.aim', model.errors[0][2])
        self.assertNotIn('None', model.errors[0][2])


class DocumentPromotion(unittest.TestCase):
    def test_promoted_decision_stays_in_the_meeting_document(self):
        project = Path(__file__).parent / 'board'
        model = 'aim/board/board.aim'
        meeting = 'aim/board/board.2026-11-28.entries.aim'
        files = {**load(project), 'AGENTS.md': PREVIEW}
        before, _ = check(project, files)
        self.assertEqual(before.errors, [])
        prefix, rest = files[model].split('## Record: Decision\n')
        decision, tail = rest.split('## Record: Action\n')
        files[model] = (prefix + '## Record: Action\n' + tail.replace('board#Decision.id', 'board.decision#id')
                        + '\n## Children\n- [decision](./decision/board.decision.aim)\n')
        files['aim/board/decision/board.decision.aim'] = (
            '---\naim: board.decision\nkind: intent\nparent: board\nnature: record\n---\n# Decision\n'
            + decision.replace('### ', '## ').replace('board#Decision.id', 'board.decision#id')
            + '\n## Requirements\n- `board#Requirements[KEPT]`\n')
        files[meeting] = files[meeting].replace('## Decision:', '## board.decision:')
        result = follow_modelrefs(before, files, {'board#Record:Decision': 'board.decision'})
        self.assertEqual(result[meeting], files[meeting].replace('aim:board#Record:Decision[', 'aim:board.decision['))
        after, _ = check(project, result)
        self.assertEqual(after.errors + after.notes, [])
        self.assertEqual(after.proposed, before.proposed)
        decision = after.find_row('board.decision[2026-11-28-1]')
        action = after.find_row('board#Record:Action[2026-11-28-a1]')
        self.assertIn(decision, action.references['follows'])
        self.assertEqual(decision.path, meeting)

    def test_one_segment_promoted_record_is_distinct_from_a_local_record(self):
        files = {'AGENTS.md': PREVIEW, 'people.aim':
                 '---\naim: people\nkind: intent\nnature: record\n---\n# People\n## Summary\nPeople.\n'
                 '## Requirements\n- Keep names.\n## Schema\n```schema\nid: string required unique key\n```\n',
                 'book.aim': '---\naim: book\nkind: intent\nnature: subject\n---\n# Book\n'
                             '## Summary\nKeep people.\n## Requirements\n- Record people.\n',
                 'book.a.entries.aim': '---\naim: book\nkind: entries\nsubject: people[a]\n---\n'
                                       '# Contact\n## people: a\n'}
        model, _ = check(DIARY, files)
        self.assertEqual(model.errors, [])
        self.assertIsNotNone(model.find_row('people[a]'))
        files['book.aim'] += '## Record: people\n### Summary\nLocal.\n### Schema\n```schema\nid: string required unique key\n```\n'
        model, _ = check(DIARY, files)
        self.assertTrue(any("Ambiguous Record 'people'" in msg for _, _, msg in model.errors))


class ListOrigin(unittest.TestCase):
    def votes(self, field, previous=None):
        files = {'AGENTS.md': PREVIEW, 'board.aim': '''---
aim: board
kind: intent
nature: subject
---
# Board
## Summary
Keep votes.
## Requirements
- **COUNT** — Count objections. — from [board#Record:Vote[a]]
## Record: Member
### Summary
Members.
### Schema
```schema
id: string required unique key
```
### Rows
- **Anna**
## Record: Vote
### Summary
A vote.
### Schema
```schema
id: string required unique key
against: list(board#Member) required
```
''', 'board.Vote.entries.aim': '---\naim: board\nkind: entries\nrecord: board#Record:Vote\n---\n'
                               '# Votes\n  ## Vote: a ##\n  -  against:' + field + '\n'}
        model, _ = check(DIARY, files, previous=previous)
        self.assertEqual(model.errors, [])
        return model

    def test_empty_reference_list_keeps_its_own_confirmation_history(self):
        proposed = ' [] — from: proposed by Amy, 2026-12-17'
        pending = self.votes(proposed)
        self.assertEqual(pending.proposed, 1)
        self.assertEqual(pending.find_row('board#Record:Vote[a]').list_origins['against']['by'], 'Amy')
        self.assertEqual(self.votes(proposed, pending).notes, [])
        confirmed = self.votes(proposed.replace('proposed', 'Mira, 2026-12-18, proposed'), pending)
        self.assertEqual(confirmed.proposed, 0)
        self.assertEqual(len(confirmed.notes), 1)
        self.assertIn('STALE_SOURCE', confirmed.notes[0][2])

    def test_nested_link_origin_does_not_replace_the_list_origin(self):
        pending = ' — from: proposed by Amy, 2026-12-17'
        item = '\n     - [Anna](aim:board#Record:Member[Anna]) — from: Mira, 2026-12-18'
        model = self.votes(pending + item)
        row = model.find_row('board#Record:Vote[a]')
        self.assertTrue(row.list_origins['against']['proposed'])
        self.assertFalse(row.links[0]['origin']['proposed'])
        self.assertEqual(model.proposed, 1)
        self.assertIn('STALE_SOURCE', self.votes(item, model).notes[0][2])

    def test_vote_confirmation_follows_the_entry_file_and_ignores_owner_metadata(self):
        before = self.votes(' []')
        path = 'board.Vote.entries.aim'
        for metadata, changed in [('provenance: inferred', True), ('provenance: confirmed', False),
                                  ('owner: Amy\nstatus: review', False)]:
            with self.subTest(metadata=metadata):
                source = before.files[path].replace('kind: entries', f'kind: entries\n{metadata}')
                model, _ = check(DIARY, {**before.files, path: source}, previous=before)
                self.assertEqual(model.errors, [])
                notes = [msg for _, _, msg in model.notes if 'STALE_SOURCE' in msg]
                self.assertEqual(len(notes), int(changed))
                if changed:
                    self.assertIn('board#Record:Vote[a]', notes[0])

    def test_proposed_heading_counts_once_plus_each_unconfirmed_written_line(self):
        files = self.votes(' []').files.copy()
        path = 'board.Vote.entries.aim'
        files['board.aim'] = files['board.aim'].replace('against: list(board#Member) required',
                                                       'against: list(board#Member)\ncount: integer default(0)')
        heading = files[path].split('  ## Vote:')[0] + '## Vote: a — from: proposed by Amy, 2026-12-17\n'
        for body, expected in [('', 1), ('- against: []\n', 2), ('- against: [] — from: Mira\n', 1),
                               ('- against:\n  - [Anna](aim:board#Record:Member[Anna])\n', 3),
                               ('- count: 1 — from: proposed\n- against: [] — from: Mira\n', 2)]:
            with self.subTest(body=body):
                model, _ = check(DIARY, {**files, path: heading + body})
                self.assertEqual(model.errors, [])
                self.assertEqual(model.proposed, expected)

    def test_entry_origins_accept_only_rows_or_knowledge(self):
        files = self.votes(' []').files.copy()
        path = 'board.Vote.entries.aim'
        files['board.aim'] += ('## Knowledge: Minutes\n### Summary\nMinutes.\n'
                               '## Event: Counted\n### Summary\nVotes counted.\n'
                               '## Relations\n- [same-as](aim:archive) — from [board#Event:Counted]\n')
        files['archive.aim'] = ('---\naim: archive\nkind: intent\nnature: knowledge\n---\n'
                                '# Archive\n## Summary\nAll minutes.\n## Requirements\n- Keep minutes.\n')
        for address, valid in [('board#Record:Member[Anna]', True), ('board#Knowledge:Minutes', True),
                               ('archive', True), ('board#Requirements[COUNT]', False), ('board', False),
                               ('board#Record:Vote', False), ('board#Event:Counted', False),
                               ('board#Record:Vote[missing]', False)]:
            with self.subTest(address=address):
                source = files[path].replace('against: []', f'against: [] — from [{address}]')
                model, _ = check(DIARY, {**files, path: source})
                if valid:
                    self.assertEqual(model.errors, [])
                else:
                    (file, line, message), = model.errors
                    self.assertEqual((file, line), (path, 8))
                    self.assertIn('ORIGIN_UNRESOLVED', message)
                    self.assertIn(address, message)

    def test_external_entry_origin_uses_the_promoted_type_when_available(self):
        files = self.votes(' []').files.copy()
        files['AGENTS.md'] = '---\naim_version: "8.2"\nmodels: {office: ./office}\n---\n'
        path = 'board.Vote.entries.aim'
        files[path] = files[path].replace('Vote: a', 'Vote: a — from [office/archive]')
        with TemporaryDirectory() as work:
            model, _ = check(work, files)
            self.assertEqual(model.errors, [])
            self.assertTrue(any('MODEL_UNVERIFIABLE' in msg and 'office/archive' in msg for _, _, msg in model.notes))
            root = Path(work, 'office')
            (root / 'aim/archive').mkdir(parents=True)
            (root / 'AGENTS.md').write_text(PREVIEW, encoding='utf-8')
            for nature, address, valid in [('knowledge', 'archive', True), ('event', 'archive', False),
                                            ('record', 'archive', False), ('record', 'archive[book]', True)]:
                body = ('## Schema\n```schema\nid: string required unique key\n```\n## Rows\n- **book**\n'
                        if nature == 'record' else '')
                (root / 'aim/archive/archive.aim').write_text(
                    f'---\naim: archive\nkind: intent\nnature: {nature}\n---\n'
                    f'# Archive\n## Summary\nMinutes.\n## Requirements\n- Keep minutes.\n{body}', encoding='utf-8')
                entry = files[path].replace('office/archive', 'office/' + address)
                model, _ = check(work, {**files, path: entry})
                self.assertEqual(model.notes, [])
                self.assertEqual(len(model.errors), int(not valid), model.errors)
