"""Exercise the stand-alone evidence reader without running the demo."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .claims_demo.review import review
else:
    from claims_demo.review import review


EXAMPLES = Path(__file__).resolve().parent
MODEL = (EXAMPLES / 'claims/aim/claims/claims.aim').read_text(encoding='utf-8')
FIVE = MODEL.replace('FIVE-DAYS', 'DEADLINE')
THREE = FIVE.replace('five working days', 'three working days').replace('5 business-days', '3 business-days')
SUBMIT = dict(kind='submitted', day=0, actor='Mira', role='Employee')
APPROVE = dict(kind='approved', day=4, actor='Leo', role='Approver')
RETURN = dict(APPROVE, kind='returned')
ESCALATE = dict(kind='escalated', day=3, actor='Finance', role='Finance')
PAY = dict(kind='paid', day=4, actor='Finance', role='Finance')


def statuses(source, *events):
    return {item['key']: item['status'] for item in review(source, list(events))['checks']}


class ClaimsReview(unittest.TestCase):
    def test_same_evidence_different_policy(self):
        events = [SUBMIT, APPROVE, PAY]
        self.assertEqual(statuses(FIVE, *events),
                         dict(deadline='pass', escalation='na', separation='pass', payment='pass'))
        self.assertEqual(statuses(THREE, *events),
                         dict(deadline='fail', escalation='unknown', separation='pass', payment='pass'))

    def test_escalation_is_not_a_decision(self):
        self.assertEqual(statuses(THREE, SUBMIT, ESCALATE, APPROVE, PAY),
                         dict(deadline='fail', escalation='pass', separation='pass', payment='pass'))
        self.assertEqual(statuses(THREE, SUBMIT, ESCALATE)['deadline'], 'unknown')
        for day in (2, 4):
            with self.subTest(day=day):
                result = statuses(THREE, SUBMIT, dict(ESCALATE, day=day), APPROVE)
                self.assertEqual(result['escalation'], 'fail')

    def test_last_day_return_disarms_timer(self):
        returned = dict(RETURN, day=3)
        self.assertEqual(statuses(THREE, SUBMIT, returned),
                         dict(deadline='pass', escalation='na', separation='pass', payment='na'))
        self.assertEqual(statuses(THREE, SUBMIT, returned, ESCALATE)['escalation'], 'fail')

    def test_unknowns_are_not_passes(self):
        for events in ([], [SUBMIT]):
            self.assertEqual(statuses(FIVE, *events),
                             dict(deadline='unknown', escalation='unknown',
                                  separation='unknown', payment='unknown'))
        self.assertEqual(statuses(FIVE, SUBMIT, APPROVE)['payment'], 'unknown')

    def test_separation_uses_identity_and_role(self):
        for decision in (APPROVE, RETURN):
            for change in (dict(actor='Mira'), dict(actor='Mira', role='Employee'), dict(role='Finance')):
                with self.subTest(kind=decision['kind'], change=change):
                    self.assertEqual(statuses(FIVE, SUBMIT, dict(decision, **change))['separation'], 'fail')

    def test_payment_requires_prior_approval_in_event_order(self):
        for trace in ([PAY], [RETURN, PAY], [PAY, APPROVE], [APPROVE, dict(PAY, role='Employee')]):
            with self.subTest(trace=trace):
                self.assertEqual(statuses(FIVE, SUBMIT, *trace)['payment'], 'fail')

    def test_malformed_timelines_are_rejected(self):
        for events in (None, {}, [APPROVE], [dict(SUBMIT, day=1)], [SUBMIT, SUBMIT],
                       [SUBMIT, APPROVE, RETURN], [SUBMIT, APPROVE, ESCALATE],
                       [SUBMIT, dict(PAY, day=True)], [SUBMIT, dict(RETURN, day=-1)],
                       [SUBMIT, dict(PAY, day=4.0)], [SUBMIT, dict(APPROVE, kind='decided')],
                       [SUBMIT, {}], [SUBMIT, None]):
            with self.subTest(events=events), self.assertRaises(ValueError):
                review(FIVE, events)

    def test_snapshot_is_the_authority(self):
        one = FIVE.replace('five working days', 'one working day').replace('5 business-days', '1 business-days')
        ten = FIVE.replace('five working days', 'ten working days').replace('5 business-days', '10 business-days')
        self.assertEqual(review(one, [])['days'], 1)
        self.assertEqual(review(ten, [])['days'], 10)
        for source in (None, '', FIVE.replace('five working days', 'three working days', 1),
                       FIVE.replace('5 business-days', '4 business-days'),
                       FIVE.replace('unless [claims#Event:ClaimDecided]', 'unless [claims#Event:ClaimApproved]'),
                       FIVE.replace('Requirements[DEADLINE]', 'Requirements[FAIR]'),
                       FIVE.replace('## Operation: ApproveClaim', '## Operation: Unknown'),
                       FIVE.replace('## Event: ClaimDecided', '## Event: Unknown'),
                       FIVE.replace('[emits](aim:claims#Event:ClaimSubmitted)', ''),
                       FIVE.replace('cross-owner(claims#Record:Claim) !owner', ''),
                       FIVE.replace('Approved → Paid', 'Submitted → Paid'),
                       FIVE.replace('calendar: DE', 'calendar: US'), FIVE + FIVE):
            with self.subTest(change=str(source)[:40]), self.assertRaises(ValueError):
                review(source, [SUBMIT, APPROVE, PAY])

    def test_standalone_cli_reads_snapshot_only(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'evidence.json'
            packet = dict(source=THREE, events=[SUBMIT, ESCALATE, RETURN], days=10)
            path.write_text(json.dumps(packet), encoding='utf-8')
            command = [sys.executable, '-I', '-B', str(EXAMPLES / 'claims_demo/review.py'), path.name]
            result = subprocess.run(command, cwd=directory, capture_output=True, check=True, text=True)
            report = json.loads(result.stdout)
            self.assertEqual(report, review(THREE, packet['events']))
            self.assertEqual(report['days'], 3)
            self.assertEqual(len(report['checks']), 4)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), packet)
            self.assertEqual(list(path.parent.iterdir()), [path])
            path.write_text('{}', encoding='utf-8')
            bad = subprocess.run(command, cwd=directory, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn('source and events', bad.stderr)
            self.assertNotIn('Traceback', bad.stderr)


if __name__ == '__main__':
    unittest.main()
