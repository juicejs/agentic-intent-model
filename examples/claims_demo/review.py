"""Compare one claims demo trace with its AIM snapshot, independently of the app.

Run with python3 -B examples/claims_demo/review.py EVIDENCE.json. These four
observations cover only the recorded case. They are not a Level 3 graph review.
"""
import argparse
import json
import re
from pathlib import Path


_NUMBERS = 'one two three four five six seven eight nine ten'.split()
_KINDS = ('submitted', 'approved', 'returned', 'escalated', 'paid')


def _section(text, heading):
    """Read one named section of the fixed demo format, rejecting ambiguity."""
    parts = re.split('^' + re.escape(heading) + '$', text, flags=re.MULTILINE)
    if len(parts) != 2:
        raise ValueError(f'Expected exactly one {heading} in the claims snapshot.')
    level = heading.split()[0]
    return re.split('^' + level + ' ', parts[1], maxsplit=1, flags=re.MULTILINE)[0].strip()


def _deadline(source):
    # Only the deadline varies in this example. Refuse unfamiliar rules rather
    # than guessing how to interpret free text or trusting exported settings.
    if not isinstance(source, str):
        raise ValueError('Expected the AIM snapshot as text.')
    source = source.replace('\r\n', '\n')
    if not source.startswith('---\naim: claims\nkind: intent\nnature: subject\n'
                             'timezone: Europe/Berlin\ncalendar: DE\n---\n'):
        raise ValueError('Expected the claims model and its working-day calendar.')
    requirements = _section(source, '## Requirements')
    labels = [line for line in requirements.splitlines() if line.startswith('- **DEADLINE**')]
    match = re.fullmatch(r'- \*\*DEADLINE\*\* — A claim is decided within ([a-z]+) working '
                         r'(days?) of being handed in\.', '\n'.join(labels))
    if not match or match[1] not in _NUMBERS or (match[2] == 'day' and match[1] != 'one'):
        raise ValueError('Expected one DEADLINE requirement of 1–10 working days.')
    days = _NUMBERS.index(match[1]) + 1
    period = f'{match[1]} working {match[2]}'
    approval = _section(source, '## Operation: ApproveClaim')
    guarantee = (f'- The approver decides the claim within {period} of submission — '
                 '[emits](aim:claims#Event:ClaimDecided), [satisfies](aim:claims#Requirements[DEADLINE])')
    ensures = _section(approval, '### Ensures')
    if ([line for line in ensures.splitlines() if 'Requirements[DEADLINE]' in line] != [guarantee]
            or source.count('[satisfies](aim:claims#Requirements[DEADLINE])') != 1):
        raise ValueError('ApproveClaim must link the same deadline to ClaimDecided.')
    submission = _section(_section(source, '## Operation: SubmitClaim'), '### Ensures')
    if ('[emits](aim:claims#Event:ClaimSubmitted)' not in submission
            or not _section(source, '## Event: ClaimSubmitted')
            or not _section(source, '## Event: ClaimDecided')):
        raise ValueError('Expected submission and decision events for the deadline.')
    trigger = _section(source, '## Trigger: ApprovalDeadline')
    schedule = (f'- {days} business-days after [claims#Event:ClaimSubmitted] '
                '— unless [claims#Event:ClaimDecided]')
    if (_section(trigger, '### Kind') != '- deadline'
            or _section(trigger, '### Schedule') != schedule
            or _section(trigger, '### Summary') !=
            f'A claim that waits {period} for a decision goes to finance.'
            or _section(trigger, '### Fires') != '- [triggers](aim:claims#Operation:EscalateClaim)'):
        raise ValueError('ApprovalDeadline must escalate undecided claims on the stated day.')
    moves = _section(_section(source, '## State: ClaimStatus'), '### Moves')
    if ('- **FAIR** — Nobody decides their own claim — ' not in requirements
            or '[satisfies](aim:claims#Requirements[FAIR])' not in ensures
            or _section(approval, '### Authz') !=
            '- `claims#Persona:Approver` cross-owner(claims#Record:Claim) !owner'
            or [line for line in moves.splitlines() if '→ Paid' in line] !=
            ['- Approved → Paid — [claims#Operation:PayClaim]']):
        raise ValueError('Expected the claims demo ownership and payment rules.')
    return days


def _timeline(events):
    """Preserve list order for actions on the same working day."""
    if not isinstance(events, list):
        raise ValueError('Expected an array of events.')
    seen = {}
    previous = 0
    for i, event in enumerate(events):
        if (not isinstance(event, dict) or event.get('kind') not in _KINDS
                or event.get('actor') not in ('Mira', 'Leo', 'Finance')
                or event.get('role') not in ('Employee', 'Approver', 'Finance')):
            raise ValueError(f'Invalid kind, actor or role at event {i + 1}.')
        day = event.get('day')
        if type(day) is not int or day < previous:
            raise ValueError('Working days must be nonnegative integers in chronological order.')
        previous = day
        kind = event['kind']
        if i == 0 and (kind, day, event['actor'], event['role']) != ('submitted', 0, 'Mira', 'Employee'):
            raise ValueError('Expected Mira to submit the claim on day 0.')
        key = 'decision' if kind in ('approved', 'returned') else kind
        if key in seen:
            raise ValueError(f'Expected a single claim with at most one {key} event.')
        seen[key] = event
    return seen


def review(source: str, events: list[dict]) -> dict:
    """Return bounded observations. Absence of an event alone proves no breach."""
    days = _deadline(source)
    seen = _timeline(events)
    decision = seen.get('decision')
    escalation = seen.get('escalated')
    payment = seen.get('paid')
    timely = decision and decision['day'] <= days
    checks = []

    def add(key, title, address, status, detail):
        checks.append(dict(key=key, title=title, address='claims#' + address,
                           status=status, detail=detail))

    if decision:
        status = 'pass' if timely else 'fail'
        detail = f"{decision['kind'].capitalize()} on day {decision['day']}. The limit was day {days}."
    else:
        status, detail = 'unknown', 'No decision is recorded.'
    add('deadline', 'Decision deadline', 'Requirements[DEADLINE]', status, detail)

    if escalation:
        if timely:
            status, detail = 'fail', 'The claim was escalated despite a timely decision.'
        elif escalation['actor'] != 'Finance' or escalation['role'] != 'Finance':
            status, detail = 'fail', 'Someone outside Finance escalated the claim.'
        elif escalation['day'] != days:
            status, detail = 'fail', f"Escalated on day {escalation['day']}. Escalation was due on day {days}."
        else:
            status, detail = 'pass', f'Finance escalated the undecided claim on day {days}.'
    elif timely:
        status, detail = 'na', 'The decision came before escalation was due.'
    elif decision:
        status, detail = 'unknown', f'Escalation was due on day {days}. No escalation is recorded.'
    else:
        status, detail = 'unknown', 'No escalation or decision is recorded.'
    add('escalation', 'Escalation', 'Trigger:ApprovalDeadline', status, detail)

    if not decision:
        status, detail = 'unknown', 'No decision identifies an approver.'
    elif decision['actor'] == seen['submitted']['actor']:
        status, detail = 'fail', 'The submitter decided their own claim.'
    elif decision['actor'] != 'Leo' or decision['role'] != 'Approver':
        status, detail = 'fail', 'The decision was made outside the approver role.'
    else:
        status, detail = 'pass', 'Mira submitted the claim and Leo decided it.'
    add('separation', 'Independent decision', 'Requirements[FAIR]', status, detail)

    if payment:
        if not decision or decision['kind'] != 'approved' or events.index(payment) < events.index(decision):
            status, detail = 'fail', 'Payment was recorded without a prior approval.'
        elif payment['actor'] != 'Finance' or payment['role'] != 'Finance':
            status, detail = 'fail', 'Someone outside Finance paid the claim.'
        else:
            status, detail = 'pass', f"Finance paid on day {payment['day']} after approval."
    elif decision and decision['kind'] == 'returned':
        status, detail = 'na', 'A returned claim does not proceed to payment.'
    else:
        status, detail = 'unknown', 'No payment is recorded.'
    add('payment', 'Payment after approval', 'State:ClaimStatus', status, detail)
    return {'days': days, 'checks': checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    try:
        packet = json.loads(args.evidence.read_text(encoding='utf-8'))
        if not isinstance(packet, dict) or not {'source', 'events'} <= packet.keys():
            raise ValueError('Expected a JSON object with source and events.')
        result = review(packet['source'], packet['events'])
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
