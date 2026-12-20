"""The offline author can change one deadline, never silently change the policy."""
import unittest
from pathlib import Path

if __package__:
    from .claims_demo.model import BASELINE, inspect_model, propose
else:
    from claims_demo.model import BASELINE, inspect_model, propose


EXAMPLE = Path(__file__).parent / 'claims' / 'aim' / 'claims' / 'claims.aim'


class ClaimsDemoModelTests(unittest.TestCase):
    def test_existing_policy_and_assignments_are_preserved(self):
        original = EXAMPLE.read_text(encoding='utf-8')
        source = propose(BASELINE)
        self.assertEqual(source, original.replace('FIVE-DAYS', 'DEADLINE'))
        self.assertEqual(inspect_model(source), {
            'days': 5,
            'steps': [
                {'name': 'SubmitClaim', 'actor': 'Employee', 'text': 'The employee hands in the claim'},
                {'name': 'ApproveClaim', 'actor': 'Approver', 'text': 'The approver decides it'},
                {'name': 'PayClaim', 'actor': 'Finance', 'text': 'Finance pays it'},
            ],
            'trigger': 'EscalateClaim',
            'requirement': 'claims#Requirements[DEADLINE]',
            'source': source,
        })
        self.assertEqual(EXAMPLE.read_text(encoding='utf-8'), original)

    def test_change_and_revert_have_a_stable_address(self):
        baseline = propose(BASELINE)
        revised = propose('Decide within three working days.', baseline)
        self.assertEqual(revised, baseline.replace('five working days', 'three working days')
                         .replace('5 business-days', '3 business-days'))
        self.assertEqual(propose('Decide within five working days.', revised), baseline)
        self.assertEqual(propose('Set the decision deadline to 3 business days.', revised), revised)

    def test_words_digits_and_singular(self):
        for days, word in enumerate('one two three four five six seven eight nine ten'.split(), 1):
            with self.subTest(days=days):
                unit = 'day' if days == 1 else 'days'
                source = propose(f'An approver must decide within {word} working {unit}.')
                self.assertEqual(source, propose(f'Claims must be decided within {days} business {unit}.'))
                self.assertEqual(source.count(f'{word} working {unit}'), 3)
                self.assertIn(f'- {days} business-days after [claims#Event:ClaimSubmitted] '
                              '— unless [claims#Event:ClaimDecided]', source)
                self.assertEqual(inspect_model(source)['days'], days)

    def test_alternate_wording(self):
        source = propose('Employees file expense claims. Approvers have 4 business days to decide. '
                         'Finance pays approved claims and escalates overdue claims.')
        self.assertEqual(source, propose('An employee hands in a claim, an approver checks the receipts '
                                         'and must decide within four working days, and Finance pays '
                                         'only approved claims. Finance escalates overdue ones.'))
        self.assertEqual(source, propose('Give the approver four working days to decide on the claim.'))
        self.assertEqual(source, propose('A decision must be made within 4 business days of submission.'))

    def test_unsupported_language_never_stages_a_partial_change(self):
        for text in ('', 'Decide soon.', 'Decide within 0 working days.', 'Decide within 11 working days.',
                     'Decide within -1 working day.', 'Decide within 3.5 working days.',
                     'Decide within 3 days.', 'Decide within three calendar days.',
                     'Decide within three or four working days.',
                     'Decide within two business days or five working days.',
                     'Do not decide within three working days.',
                     'An approver may approve their own claim within three business days.',
                     'Finance must pay within three business days.',
                     BASELINE.replace('An approver', 'An agent'), BASELINE.replace('pays', 'never pays'),
                     BASELINE + ' Allow Finance to approve.', BASELINE + ' Waive all receipts.'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'deadline'):
                propose(text)

    def test_a_handoff_has_the_same_limits_as_an_edit(self):
        source = propose(BASELINE)
        edited = propose('Decide within two working days.', source)
        self.assertEqual(propose(edited.rstrip().replace('\n', '\r\n'), source), edited)
        for changed in (source.replace('five working days', 'four working days', 1),
                        source.replace('5 business-days', '4 business-days'),
                        source.replace('unless [claims#Event:ClaimDecided]', 'unless [claims#Event:ClaimApproved]'),
                        source.replace(' !owner', ''), source.replace('the owner,', 'another person,'),
                        source.replace('continues: Approved', 'continues: Returned'),
                        source.replace('DEADLINE', 'FIVE-DAYS'), source + '\n## Agent: Assistant\n'):
            with self.subTest(change=changed[:50]):
                with self.assertRaises(ValueError):
                    inspect_model(changed)
                with self.assertRaises(ValueError):
                    propose(changed, source)
                with self.assertRaises(ValueError):
                    propose('Decide within four working days.', changed)


if __name__ == '__main__':
    unittest.main()
