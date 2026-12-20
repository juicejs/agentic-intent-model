"""Offline claims authoring. A proposal is a complete snapshot, never an approval."""
import re
from pathlib import Path
from typing import Optional

if __package__ and '.' in __package__:
    from ..check import RELATION_TOKEN, check
else:  # Running the demo or discovering tests from examples/
    from check import RELATION_TOKEN, check


BASELINE = ('An employee submits a claim. An approver has five working days to decide. '
            'Finance pays approved claims and escalates overdue ones.')
_EXAMPLE = Path(__file__).resolve().parents[1] / 'claims'
_FILE = 'aim/claims/claims.aim'
PREVIEW = '---\naim_version: "8.2"\naim_root: ./aim/\npackages: [software]\n---\n'
# Give the independent demo a label that survives subsequent deadline changes.
_TEMPLATE = (_EXAMPLE / _FILE).read_text(encoding='utf-8').replace('FIVE-DAYS', 'DEADLINE')
_WORDS = 'one two three four five six seven eight nine ten'.split()
_LIMIT = 'Specify one decision deadline of 1 to 10 working days, for example “Decide within three working days.”'

# Match the entire request. Recognizing a number alone could silently discard a
# change to permissions, the payment rule, or the meaning of the deadline.
_JOIN = r'(?:[.,;] *(?:and |then )?| (?:and|then) )'
_CLAIM = r'(?:(?:a|an|the) )?(?:expense )?claims?'
_SUBMIT = rf'(?:(?:an|the) )?employees? (?:submits?|files?|hands? in) {_CLAIM}'
_ACTOR = r'(?:(?:an|the) )?approvers?'
_DECIDE = rf'(?:decide|make a decision|approve or return)(?: (?:on )?(?:it|them|{_CLAIM}))?'
_DECISION = (rf'{_ACTOR} (?:(?:has|have) @ to {_DECIDE}|'
             rf'(?:checks? the receipts and )?(?:(?:must|shall) )?{_DECIDE} within @|'
             rf'decides(?: (?:it|{_CLAIM}))? within @)')
_PAY = r'finance pays? (?:only )?(?:(?:an|the) )?approved (?:expense )?claims?'
_ESCALATE = r'(?:finance )?escalates? (?:the )?(?:overdue|late) (?:ones|claims?)'
_DESCRIPTION = re.compile(rf'{_SUBMIT}{_JOIN}{_DECISION}{_JOIN}{_PAY}{_JOIN}{_ESCALATE}')
_EDIT = re.compile(
    rf'(?:please )?(?:{_DECISION}|{_DECIDE} within @|give {_ACTOR} @ to {_DECIDE}|'
    rf'{_CLAIM} (?:must be|is|are) decided within @|'
    r'(?:require a decision|a decision (?:is due|must be made)) within @|'
    r'(?:set|change|update) (?:the )?(?:(?:approval|decision) )?deadline to @|'
    r'(?:the )?(?:decision|approval) deadline is @)(?: (?:of|after|from) submission)?')


def _deadline(text):
    words = ' '.join(text.lower().split()).removesuffix('.')
    matches = list(re.finditer(r'\b([a-z]+|[0-9]+)[ -](?:working|business)[ -]days?\b', words))
    if len(matches) != 1:
        raise ValueError(_LIMIT)
    match = matches[0]
    number = match[1]
    if number in _WORDS:
        days = _WORDS.index(number) + 1
    elif re.fullmatch(r'[1-9]|10', number):
        days = int(number)
    else:
        raise ValueError(_LIMIT)
    request = words[:match.start()] + '@' + words[match.end():]
    if not (_EDIT.fullmatch(request) or _DESCRIPTION.fullmatch(request)):
        raise ValueError('This demo can only change the decision deadline in the example claims policy. ' + _LIMIT)
    return days


def _render(days):
    duration = _WORDS[days - 1] + (' working day' if days == 1 else ' working days')
    if _TEMPLATE.count('five working days') != 3 or _TEMPLATE.count('5 business-days after') != 1:
        raise ValueError('The example deadline has changed. Check the claims template before authoring.')
    return (_TEMPLATE.replace('five working days', duration)
            .replace('5 business-days after', f'{days} business-days after'))


def propose(text: str, current: Optional[str] = None) -> str:
    """Stage a deadline edit or a complete AIM handoff under the same policy."""
    if current is not None:
        inspect_model(current)  # Never overwrite an unknown or inconsistent snapshot.
    if not isinstance(text, str) or not text.strip():
        raise ValueError(_LIMIT)
    if text.startswith('---'):
        source = text.replace('\r\n', '\n').rstrip('\n') + '\n'
    else:
        source = _render(_deadline(text))
    inspect_model(source)
    return source


def _target(line, verb):
    targets = [target for name, target in RELATION_TOKEN.findall(line) if name == verb]
    if len(targets) != 1:
        raise ValueError(f'Expected one {verb} link in the claims example.')
    return targets[0]


def inspect_model(source: str) -> dict:
    """Check the closed demo policy and derive its presentation from AIM work links."""
    schedule = re.search(r'^- ([1-9]|10) business-days after ', source, re.M) if isinstance(source, str) else None
    if not schedule or source != _render(int(schedule[1])):
        raise ValueError('Use the complete demo model. Only the decision deadline may change, '
                         'and its requirement, guarantee, summary and schedule must agree.')
    days = int(schedule[1])
    model, _ = check(_EXAMPLE, {'AGENTS.md': PREVIEW, _FILE: source})
    if model.errors:
        raise ValueError('AIM check failed. ' + model.errors[0][2])
    blocks = {(holder, block): [text for _, text, fenced in lines if text.strip() and not fenced]
              for holder, _, _, block, lines in model.relations.blocks}
    steps = []
    for line in blocks['claims#Process:ReimburseClaim', 'Steps']:
        operation = _target(line, 'invokes')
        actors = model.eligible_performers(operation)
        if len(actors) != 1:
            raise ValueError(f'Expected one eligible performer for {operation}.')
        steps.append({'name': operation.split(':')[-1], 'actor': next(iter(actors)).split(':')[-1],
                      'text': line.partition('. ')[2].partition(' — ')[0]})
    trigger = _target(blocks['claims#Trigger:ApprovalDeadline', 'Fires'][0], 'triggers')
    requirement = _target(blocks['claims#Operation:ApproveClaim', 'Ensures'][0], 'satisfies')
    if (model.eligible_performers(trigger) != {'claims#Persona:Finance'}
            or requirement != 'claims#Requirements[DEADLINE]'):
        raise ValueError('The example escalation or decision requirement has changed.')
    return {'days': days, 'steps': steps, 'trigger': trigger.split(':')[-1],
            'requirement': requirement, 'source': source}
