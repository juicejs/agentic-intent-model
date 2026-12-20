"""AIM 8.2 distinguishes an unavailable model from a broken reference."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

if __package__:
    from . import check
else:
    import check


CHECKOUT = """---
aim: checkout
kind: intent
nature: process
---
# Checkout
## Summary
Collect a deposit and the balance.
## Requirements
- **PAY** — Confirm the order only after both payments are authorized.
## Steps
1. Authorize the deposit — [invokes](aim:bank/payments#Operation:Authorize) — continues: Approved
2. Authorize the balance — [invokes](aim:bank/payments#Operation:Authorize) — continues: Approved
3. Confirm the order — [satisfies](aim:checkout#Requirements[PAY])
## Record: Order
### Summary
The order and its deposit.
### Schema
```schema
id: string required unique key
deposit: ref(bank/payments#Payment.id)
```
### Relations
- [about](aim:bank/payments#Record:Payment)
"""

PAYMENTS = """---
aim: payments
kind: intent
nature: subject
---
# Payments
## Summary
Authorize payments.
## Requirements
- **DECIDE** — Approve or decline each payment.
## Record: Payment
### Summary
A payment request.
### Schema
```schema
id: string required unique key
currency: string required
```
## Operation: Authorize
### Summary
Decide the payment request.
### Decides
- **Approved** — funds available
- **Declined** — insufficient funds
"""


class ExternalModelTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.checkout = self.root / 'checkout'
        self.write_project('checkout', CHECKOUT, 'models:\n  bank: ../payments\n')

    def write_project(self, name, model, config=''):
        base = self.root / name
        folder = base / 'aim' / name
        folder.mkdir(parents=True)
        (base / 'AGENTS.md').write_text(f'---\naim_version: "8.2"\n{config}---\n', encoding='utf-8')
        (folder / f'{name}.aim').write_text(model, encoding='utf-8')

    def test_default_report_lists_every_unchecked_reference(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertTrue(check.report(self.checkout, notes=False), output.getvalue())
        self.assertIn('4 unchecked external references', output.getvalue())
        notes = [line for line in output.getvalue().splitlines() if 'MODEL_UNVERIFIABLE' in line]
        self.assertEqual(len(notes), 4, notes)
        for line, text in enumerate(CHECKOUT.splitlines(), 1):
            if 'bank/' in text:
                address = 'bank/' + text.split('bank/')[1].split(')')[0]
                self.assertTrue(any(f'checkout.aim:{line}:' in note and address in note for note in notes), notes)

    def test_readable_model_resolves_operation_outcome_relation_and_unique_field(self):
        self.write_project('payments', PAYMENTS)
        model, _ = check.check(self.checkout)
        self.assertEqual(model.errors, [])
        self.assertFalse(any('MODEL_UNVERIFIABLE' in msg for _, _, msg in model.notes))

    def test_declared_root_wins_over_a_valid_stale_copy(self):
        (self.checkout / 'AGENTS.md').write_text(
            '---\n"aim_version": "8.2"\n\'aim_root\': ./intent/ # current model\n'
            '"models":\n  "bank": ../payments\n---\n', encoding='utf-8')
        current = copytree(self.checkout / 'aim', self.checkout / 'intent')
        (current / 'checkout/checkout.aim').write_text(
            CHECKOUT + '## Trigger: Reminder\n### Summary\nSend a reminder.\n', encoding='utf-8')
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertFalse(check.report(self.checkout, notes=False))
        self.assertIn('intent/checkout/checkout.aim', output.getvalue())
        self.assertIn('Fires', output.getvalue())
        self.assertNotIn('DANGLING_EDGE', output.getvalue())

    def test_dependency_uses_its_own_declared_root(self):
        self.write_project('payments', PAYMENTS, 'aim_root: ./records/\n')
        payments = (self.root / 'payments').rename(self.root / 'payments #2')
        (self.checkout / 'AGENTS.md').write_text(
            '---\naim_version: "8.2"\nmodels: {"bank": "../payments #2"} # current provider\n---\n',
            encoding='utf-8')
        current = copytree(payments / 'aim', payments / 'records')
        (current / 'payments/payments.aim').write_text(
            PAYMENTS.replace('Operation: Authorize', 'Operation: Retired'), encoding='utf-8')
        model, _ = check.check(self.checkout)
        self.assertEqual(sum('DANGLING_EDGE' in msg for _, _, msg in model.errors), 2, model.errors)
        self.assertFalse(any('MODEL_UNVERIFIABLE' in msg for _, _, msg in model.notes))

    def test_unsupported_dependency_cannot_silently_supply_targets(self):
        self.write_project('payments', PAYMENTS)
        (self.root / 'payments/AGENTS.md').write_text('---\n"aim_version": 8.10\n---\n', encoding='utf-8')
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertTrue(check.report(self.checkout, notes=False))
        notes = [line for line in output.getvalue().splitlines() if 'MODEL_UNVERIFIABLE' in line]
        self.assertEqual(len(notes), 4, output.getvalue())
        self.assertTrue(all('Unsupported aim_version' in line and '8.10' in line for line in notes))

    def test_dependency_needs_a_readable_supported_version(self):
        self.write_project('payments', PAYMENTS)
        config = self.root / 'payments/AGENTS.md'
        for header in ('\ufeff---\naim_version: "8.10"\n---\n', '---\naim_root: ./aim/\n---\n',
                       '---\naim_version: "8.2"\naim_version: 8.10\n---\n', ''):
            with self.subTest(header=header):
                config.write_text(header, encoding='utf-8')
                model, _ = check.check(self.checkout)
                self.assertEqual(model.errors, [])
                notes = [msg for _, _, msg in model.notes if 'MODEL_UNVERIFIABLE' in msg]
                self.assertEqual(len(notes), 4, notes)
                self.assertTrue(all('AGENTS.md' in msg for msg in notes))
        config.write_text('\ufeff---\naim_version: "8.2"\n---\n', encoding='utf-8')
        model, _ = check.check(self.checkout)
        self.assertEqual(model.errors + model.notes, [])

    def test_specs_cache_never_supplies_model_nodes(self):
        self.write_project('payments', PAYMENTS.partition('## Record: Payment')[0])
        provider = self.root / 'payments'
        cache = provider / 'aim/specs/snapshot/payments.aim'
        cache.parent.mkdir(parents=True)
        cache.write_text(PAYMENTS, encoding='utf-8')
        self.assertNotIn('aim/specs/snapshot/payments.aim', check.load(provider))
        model, _ = check.check(self.checkout)
        self.assertTrue(any('DANGLING_EDGE' in msg and 'Authorize' in msg for _, _, msg in model.errors))
        self.assertFalse(any('MODEL_UNVERIFIABLE' in msg for _, _, msg in model.notes))
        files = {'AGENTS.md': '---\naim_version: "8.2"\naim_root: ./intent/\n---\n',
                 'intent/specs/snapshot/payments.aim': PAYMENTS}
        self.assertNotIn('payments', check.check(provider, files)[0].intents)

    def test_consumer_discloses_dependency_fallback_once_with_its_source(self):
        self.write_project('payments', PAYMENTS.replace('Operation: Authorize', 'Approval: Authorize'),
                           'packages: [offline]\norigins: {Approval: Operation}\n')
        source = self.checkout / 'aim/checkout/checkout.aim'
        source.write_text(CHECKOUT.replace('#Operation:Authorize', '#Approval:Authorize'), encoding='utf-8')
        with redirect_stdout(io.StringIO()) as output:
            self.assertTrue(check.report(self.checkout, notes=False))
        notices = [line for line in output.getvalue().splitlines() if 'PACKAGE_FALLBACK:' in line]
        self.assertEqual(len(notices), 1, notices)
        self.assertIn('bank/aim/payments/payments.aim:', notices[0])
        self.assertIn('Approval as Operation', notices[0])

    def test_provider_persona_keeps_its_origin_under_an_81_alias(self):
        self.write_project('payments', PAYMENTS)
        provider = self.root / 'payments'
        cache = provider / 'aim/specs/packages'
        cache.mkdir(parents=True)
        (cache / 'clerks.aim').write_text(
            '---\naim: clerks\nkind: package\n---\n# Clerks\n## Facet: Liaison\n'
            '### Origin\n- `Persona`\n### Summary\nA human clerk.\n', encoding='utf-8')
        for alias in ('Broker', 'Agent'):
            (provider / 'AGENTS.md').write_text(
                '---\naim_version: "8.1"\npackages: [clerks]\n'
                f'aliases: {{{alias}: clerks.Liaison}}\n---\n', encoding='utf-8')
            for promoted in (False, True):
                with self.subTest(alias=alias, promoted=promoted):
                    body = (PAYMENTS.replace('nature: subject', f'nature: {alias.lower()}') if promoted else
                            PAYMENTS + f'## {alias}: Clerk\n### Role\n- Review deposits.\n')
                    (provider / 'aim/payments/payments.aim').write_text(body, encoding='utf-8')
                    target = 'bank/payments' + ('' if promoted else f'#{alias}:Clerk')
                    client = CHECKOUT + (f'## Persona: Buyer\n### Role\n- [plays](aim:{target})\n'
                                         f'### Relations\n- [acts-for](aim:{target})\n'
                                         f'## Organisation: Store\n### Summary\nShop.\n'
                                         f'### Relations\n- [same-as](aim:{target})\n')
                    model, _ = check.check(self.checkout, {'checkout.aim': client})
                    self.assertEqual(model.notes, [])
                    self.assertEqual(len(model.errors), 1, model.errors)
                    self.assertIn('RELATION_ENDPOINT_MISMATCH: checkout#Organisation:Store same-as ' + target,
                                  model.errors[0][2])
                    self.assertIn(('checkout#Persona:Buyer', 'acts-for', target, ''), model.relations.confirmed)

    def test_exact_package_targets_match_the_declaration_across_local_aliases(self):
        package = ('---\naim: clerks\nkind: package\n---\n# Clerks\n'
                   '## Facet: Liaison\n### Origin\n- `Persona`\n### Summary\nA human clerk.\n'
                   '## Relation: Represents\n### Origin\n- `acts-for`\n### Summary\nSpeaks for the clerk.\n'
                   '### From\n- `Persona`\n### To\n- `Liaison`\n')
        self.write_project('payments', PAYMENTS + '## Broker: Clerk\n### Role\n- Review deposits.\n',
                           'packages: [clerks]\naliases: {Broker: clerks.Liaison}\n')
        cache = self.root / 'payments/aim/specs/packages'
        cache.mkdir(parents=True)
        (cache / 'clerks.aim').write_text(package, encoding='utf-8')
        target = 'bank/payments#Broker:Clerk'
        for name, alias in [('clerks', 'Reviewer'), ('other', 'Broker')]:
            with self.subTest(package=name, alias=alias):
                client = CHECKOUT.replace('deposit: ref', f'clerk: modelref({alias})\ndeposit: ref')
                files = {
                    'AGENTS.md': ('---\naim_version: "8.2"\nmodels: {bank: ../payments}\n'
                                  f'packages: [{name}]\naliases: {{{alias}: {name}.Liaison}}\n---\n'),
                    f'aim/specs/packages/{name}.aim': package.replace('aim: clerks', f'aim: {name}'),
                    'checkout.aim': client + f'## Persona: Buyer\n### Relations\n- [represents](aim:{target})\n',
                    'checkout.Order.entries.aim': ('---\naim: checkout\nkind: entries\nrecord: checkout#Record:Order\n'
                                                   f'---\n# Orders\n## Order: A\n- clerk: [clerk](aim:{target})\n'),
                }
                model, _ = check.check(self.checkout, files)
                self.assertEqual(model.notes, [])
                if name == 'clerks':
                    self.assertEqual(model.errors, [])
                else:
                    self.assertEqual(len(model.errors), 2, model.errors)
                    self.assertTrue(any('RELATION_ENDPOINT_MISMATCH' in msg for _, _, msg in model.errors))
                    self.assertTrue(any('must link to a facet of type Broker' in msg for _, _, msg in model.errors))

    def test_work_uses_the_providers_alias_for_a_standalone_extension(self):
        self.write_project('payments', PAYMENTS + '## Gateway: Clearing\n### Summary\nProcess a deposit.\n',
                           'packages: [systems]\naliases: {Gateway: systems.Capability}\n')
        files = {'AGENTS.md': ('---\naim_version: "8.2"\nmodels: {bank: ../payments}\n'
                               'packages: [systems]\naliases: {Gateway: systems.Service}\n---\n'),
                 'checkout.aim': CHECKOUT + ('## Operation: Pay\n### Summary\nPay a deposit.\n'
                                              '### Ensures\n- [invokes](aim:bank/payments#Gateway:Clearing)\n')}
        model, _ = check.check(self.checkout, files)
        self.assertEqual(model.errors + model.notes, [])

    def test_record_relation_and_row_links_expand_shorthand_in_the_provider(self):
        body = PAYMENTS.replace('Record: Payment', 'Receipt: Payment').replace(
            '## Operation:', '### Rows\n- **P1**\n  - currency: EUR\n## Operation:')
        self.write_project('payments', body, 'packages: [ledger]\naliases: {Receipt: ledger.Deposit}\n')
        cache = self.root / 'payments/aim/specs/packages'
        cache.mkdir(parents=True)
        (cache / 'ledger.aim').write_text('---\naim: ledger\nkind: package\n---\n# Ledger\n'
                                          '## Facet: Deposit\n### Origin\n- `Record`\n', encoding='utf-8')
        target = 'bank/payments#Receipt:Payment'
        for field in ('ref(bank/payments#Payment.id)', 'list(bank/payments#Payment)',
                      'list(ref(bank/payments#Payment.id))'):
            with self.subTest(field=field):
                client = CHECKOUT.split('### Relations')[0].replace('ref(bank/payments#Payment.id)',
                                                                   f'{field} relation(about)')
                value = f'[payment](aim:{target}[P1])'
                if field.startswith('list'):
                    value = '\n  - ' + value
                files = {'checkout.aim': client,
                         'checkout.Order.entries.aim': ('---\naim: checkout\nkind: entries\n'
                                                        'record: checkout#Record:Order\n---\n# Orders\n'
                                                        f'## Order: A\n- deposit: {value}\n')}
                model, _ = check.check(self.checkout, files)
                self.assertEqual(model.errors + model.notes, [])
                self.assertIn(('checkout#Record:Order', 'about', target, ''), model.relations.confirmed)

    def test_external_positional_satisfies_preserves_the_model_prefix(self):
        self.write_project('payments', PAYMENTS)
        body = CHECKOUT.replace('checkout#Requirements[PAY]', 'bank/payments#Requirements[1]')
        model, _ = check.check(self.checkout, {'aim/checkout/checkout.aim': body})
        self.assertEqual(model.errors, [])
        self.assertEqual(set(model.satisfied_by), {'bank/payments#Requirements[DECIDE]'})

    def test_comparison_identifies_the_unavailable_side_without_presuming_a_change(self):
        source = 'bank/payments#Knowledge:Policy'
        self.write_project('payments', PAYMENTS + '## Knowledge: Policy\n### Summary\nCheck approval.\n')
        body = CHECKOUT.split('## Steps')[0].replace('authorized.', f'authorized. — from [{source}]')
        (self.checkout / 'aim/checkout/checkout.aim').write_text(body, encoding='utf-8')
        offline = copytree(self.checkout, self.root / 'offline' / 'checkout')
        for old, new, side in ((offline, self.checkout, 'previous'), (self.checkout, offline, 'current')):
            for options in ([], ['--notes']):
                with self.subTest(side=side, options=options):
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(check.main(['--against', str(old), str(new), *options]), 0)
                    notes = [line for line in output.getvalue().splitlines() if 'MODEL_UNVERIFIABLE' in line]
                    self.assertEqual(len(notes), 1, output.getvalue())
                    self.assertIn(side, notes[0])
                    self.assertIn('checkout.aim:10:', notes[0])
                    self.assertIn(source, notes[0])
                    self.assertNotIn('STALE_SOURCE', output.getvalue())

    def test_external_literal_uses_the_target_fields_type(self):
        payments = PAYMENTS.replace('currency: string required', 'payer: email unique')
        self.write_project('payments', payments.replace('## Operation:', '### Rows\n- **P1**\n'
                                                        '  - payer: "Ana@Example.org"\n## Operation:'))
        for payer, valid in [('Ana@EXAMPLE.org', True), ('ana@example.org', False)]:
            with self.subTest(payer=payer):
                body = CHECKOUT.replace('Payment.id', 'Payment.payer')
                body += f'### Rows\n- **A**\n  - deposit: "{payer}"\n'
                model, _ = check.check(self.checkout, {'aim/checkout/checkout.aim': body})
                self.assertEqual(bool(model.errors), not valid, model.errors)

    def test_invalid_targets_in_a_readable_model_are_errors(self):
        self.write_project('payments', PAYMENTS)
        for before, after in [('Operation:Authorize', 'Operation:Missing'),
                              ('Operation:Authorize', 'Record:Payment'),
                              ('continues: Approved', 'continues: Unknown'),
                              ('Record:Payment', 'Record:Missing'),
                              ('Payment.id', 'Payment.missing'),
                              ('Payment.id', 'Payment.currency')]:
            with self.subTest(target=after):
                files = {'aim/checkout/checkout.aim': CHECKOUT.replace(before, after, 1)}
                model, _ = check.check(self.checkout, files)
                line = CHECKOUT[:CHECKOUT.index(before)].count('\n') + 1
                self.assertIn(line, [number for _, number, _ in model.errors], model.errors)
                self.assertFalse(any('MODEL_UNVERIFIABLE' in msg for _, _, msg in model.notes))

    def test_undeclared_alias_does_not_get_an_availability_exception(self):
        files = {'aim/checkout/checkout.aim': CHECKOUT.replace('bank/', 'unknown/', 1)}
        model, _ = check.check(self.checkout, files)
        self.assertTrue(any('unknown' in msg for _, _, msg in model.errors), model.errors)

    def test_external_sources_and_entry_links_are_rechecked_when_available(self):
        body = CHECKOUT.replace('authorized.', 'authorized — from [bank/payments#Knowledge:Policy]')
        body = body.replace('deposit: ref', 'approval: modelref(Operation)\ndeposit: ref')
        files = {'aim/checkout/checkout.aim': body,
                 'aim/checkout/checkout.Order.entries.aim': (
                     '---\naim: checkout\nkind: entries\nrecord: checkout#Record:Order\n---\n'
                     '## Order: A\n- approval: [Authorize](aim:bank/payments#Operation:Authorize)\n'
                     '- deposit: [Deposit](aim:bank/payments#Record:Payment[P1])\n')}
        offline, _ = check.check(self.checkout, files)
        self.assertEqual(offline.errors, [])
        self.assertEqual(sum('MODEL_UNVERIFIABLE' in msg for _, _, msg in offline.notes), 7)
        self.write_project('payments', PAYMENTS.replace('## Operation:', '### Rows\n- **P1**\n'
                                                        '  - currency: EUR\n## Knowledge: Policy\n'
                                                        '### Summary\nCheck approval.\n## Operation:'))
        online, _ = check.check(self.checkout, files)
        self.assertEqual((online.errors, online.notes), ([], []))
        for before, after in [('Knowledge:Policy', 'Knowledge:Unknown'),
                              ('Knowledge:Policy', 'Requirements[DECIDE]'),
                              ('[Authorize](aim:bank/payments#Operation:Authorize)',
                               '[Authorize](aim:bank/payments#Record:Payment)'),
                              ('Payment[P1]', 'Payment[P2]')]:
            with self.subTest(target=after):
                broken = {path: text.replace(before, after) for path, text in files.items()}
                errors = check.check(self.checkout, broken)[0].errors
                self.assertEqual(len(errors), 1, errors)

    def test_unavailable_model_does_not_hide_a_local_error(self):
        files = {'aim/checkout/checkout.aim': CHECKOUT.replace('Requirements[PAY]', 'Requirements[MISSING]')}
        model, _ = check.check(self.checkout, files)
        self.assertTrue(any('SATISFIES_UNRESOLVED' in msg for _, _, msg in model.errors))
        self.assertEqual(sum('MODEL_UNVERIFIABLE' in msg for _, _, msg in model.notes), 4)
