"""Reproduce the 500-branch exercise without needing a live agent."""
import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __package__:
    from .check import check
    from .requirement_impact import print_impact
else:
    from check import check
    from requirement_impact import print_impact


EXAMPLES = Path(__file__).resolve().parent
COMMAND = [sys.executable, '-B', str(EXAMPLES / 'branch-review' / 'generate.py')]
ROOT = 'aim/claims/claims.aim'
BRANCHES = {f'claims.branch{i:03}': f'aim/claims/branch{i:03}/claims.branch{i:03}.aim'
            for i in range(1, 501)}


class BranchReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.base = Path(temp.name)
        cls.packet = cls.base / 'review packet'
        subprocess.run([*COMMAND, cls.packet.name], cwd=cls.base, check=True, stdout=subprocess.PIPE)

    def test_blind_packet_is_reproducible(self):
        names = {'REVIEW.md', 'specification.md', 'before.zip', 'proposed.zip',
                 'impact.txt', 'impact-details.txt'}
        self.assertEqual({p.name for p in self.packet.iterdir()}, names)
        self.assertNotRegex((self.packet / 'REVIEW.md').read_text(encoding='utf-8'), r'317|371')
        self.assertEqual((self.packet / 'specification.md').read_bytes(),
                         (EXAMPLES.parent / 'specification.md').read_bytes())
        subprocess.run([*COMMAND, 'again'], cwd=self.base, check=True, stdout=subprocess.PIPE)
        for name in names:
            self.assertEqual((self.packet / name).read_bytes(), (self.base / 'again' / name).read_bytes(), name)

    def test_existing_directory_is_untouched(self):
        occupied = self.base / 'existing'
        occupied.mkdir()
        prompt = occupied / 'REVIEW.md'
        prompt.write_bytes(b'original')
        result = subprocess.run([*COMMAND, occupied.name], cwd=self.base, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(occupied.iterdir()), [prompt])
        self.assertEqual(prompt.read_bytes(), b'original')

    def snapshot(self, name):
        with ZipFile(self.packet / name) as archive:
            self.assertCountEqual(archive.namelist(), ['AGENTS.md', ROOT, *BRANCHES.values()])
            files = {path: archive.read(path).decode('utf-8') for path in archive.namelist()}
        self.assertIn('aim_version: "8.2"', files['AGENTS.md'])
        return files

    def test_wrapping_the_shared_deadline_preserves_the_complete_report(self):
        old, new = self.snapshot('before.zip'), self.snapshot('proposed.zip')
        for files in (old, new):
            files[ROOT] = files[ROOT].replace('within ', 'within\n  ')
            self.assertIn('within\n  ', files[ROOT])
        before, _ = check(self.packet, old)
        after, _ = check(self.packet, new, previous=before)
        self.assertEqual(before.errors + after.errors, [])
        self.assertEqual(set(after.requirement_impact), {'claims#Requirements[LIMIT]'})
        for impact in after.requirement_impact['claims#Requirements[LIMIT]']:
            self.assertEqual(impact.reusers, set(BRANCHES))
            self.assertEqual(len({site for _, site, _ in impact.bindings}), 1000)
        with redirect_stdout(io.StringIO()) as output:
            print_impact(after.requirement_impact, True)
        self.assertEqual(output.getvalue(), (self.packet / 'impact-details.txt').read_text(encoding='utf-8'))

    def test_numeric_deadline_and_indented_bindings_preserve_every_site(self):
        old, new = self.snapshot('before.zip'), self.snapshot('proposed.zip')
        expected = (self.packet / 'impact-details.txt').read_text(encoding='utf-8')
        for files, word, day in ((old, 'five', '5'), (new, 'three', '3')):
            deadline = f'within {word} working days of submission.'
            expected = expected.replace(deadline, f'by working day {day}.')
            files[ROOT] = files[ROOT].replace(deadline, f'by working day\n  {day}.')
            for path in BRANCHES.values():
                files[path] = (files[path].replace('### Bindings', ' ###\tBindings  ###')
                               .replace('- binds: ', '  -\tbinds:\t'))
        before, _ = check(self.packet, old)
        after, _ = check(self.packet, new, previous=before)
        self.assertEqual(before.errors + after.errors, [])
        for impact in after.requirement_impact['claims#Requirements[LIMIT]']:
            self.assertEqual(impact.reusers, set(BRANCHES))
            self.assertEqual(len(impact.bindings), 1000)
        with redirect_stdout(io.StringIO()) as output:
            print_impact(after.requirement_impact, True)
        self.assertEqual(output.getvalue(), expected)

    def test_material_differences_and_report_scope(self):
        old, new = self.snapshot('before.zip'), self.snapshot('proposed.zip')
        self.assertEqual({p for p in old if old[p] != new[p]}, {ROOT, BRANCHES['claims.branch317']})
        self.assertIn('within five working days', old[ROOT])
        self.assertEqual(old[ROOT].replace('five working days', 'three working days'), new[ROOT])
        before, _ = check(self.packet, old)
        after, _ = check(self.packet, new, previous=before)
        self.assertEqual(before.errors + after.errors, [])
        for branch, path in BRANCHES.items():
            day = 'five' if branch == 'claims.branch371' else 'two'
            self.assertIn(f'working day {day}', new[path].split('## Operation: Decide')[-1])
            decide = branch + '#Operation:Decide'
            human = {branch + '#Persona:Approver'}
            self.assertEqual(before.eligible_performers(decide), human)
            extra = {branch + '#Agent:Assistant'} if branch == 'claims.branch317' else set()
            self.assertEqual(after.eligible_performers(decide), human | extra)

        for impact in after.requirement_impact['claims#Requirements[LIMIT]']:
            self.assertEqual(impact.reusers, set(BRANCHES))
            self.assertEqual(len(impact.contributors), 1000)
            self.assertEqual(len({site for _, site, _ in impact.bindings}), 1000)
        for name, details in [('impact.txt', False), ('impact-details.txt', True)]:
            with redirect_stdout(io.StringIO()) as output:
                print_impact(after.requirement_impact, details)
            self.assertEqual((self.packet / name).read_text(encoding='utf-8'), output.getvalue())
