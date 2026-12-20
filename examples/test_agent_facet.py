"""Use the 8.1 review example in memory to exercise the 8.2 actor boundary."""
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import check
else:
    import check


ROOT = Path(__file__).parent / 'pr-review'
FILE = 'aim/pr_review/pr_review.aim'
AGENT = 'pr_review#Agent:ReviewAgent'
HUMAN = 'pr_review#Persona:Maintainer'
AUDIT = 'pr_review#Operation:AuditDiff'
CLEAR = 'pr_review#Operation:ClearRiskGate'
GATE = f'### Authz\n- `{HUMAN}`\n\n'


def review_blocks(model):
    return {(holder, block): [text for _, text, _ in lines if text.strip()]
            for holder, _, _, block, lines in model.relations.blocks}


class AgentFacetTests(unittest.TestCase):
    def setUp(self):
        self.files = check.load(ROOT)
        config = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
        self.files['AGENTS.md'] = config.replace('aim_version: 8.1', 'aim_version: "8.2"')
        body = self.files[FILE].replace('## Persona: ReviewAgent', '## Agent: ReviewAgent')
        before, gate = body.split('## Operation: ClearRiskGate\n')
        self.files[FILE] = before + '## Operation: ClearRiskGate\n' + gate.replace(
            '### Ensures', GATE + '### Ensures', 1)

    def test_agent_reviews_and_human_clears(self):
        model, _ = check.check(ROOT, self.files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.relations.nodes[AGENT], 'Agent')
        self.assertEqual(model.relations.nodes[HUMAN], 'Persona')
        self.assertEqual(model.eligible_performers(AUDIT), {AGENT})
        self.assertEqual(model.eligible_performers(CLEAR), {HUMAN})

    def test_short_authz_requires_the_exact_maintainer_role(self):
        for role in ('#Persona:Maintainer', '#Persona:Maintianer', '#Agent:Maintainer',
                     'pr_review#Persona:Maintianer', 'pr_review#Agent:Maintainer'):
            with self.subTest(role=role):
                body = self.files[FILE].replace(GATE, GATE.replace(HUMAN, role))
                model, _ = check.check(ROOT, {**self.files, FILE: body})
                if role == '#Persona:Maintainer':
                    self.assertEqual(model.errors, [])
                    self.assertEqual(model.eligible_performers(CLEAR), {HUMAN})
                else:
                    line = body.splitlines().index(f'- `{role}`') + 1
                    self.assertEqual(model.errors, [(FILE, line, f'UNRESOLVED_ROLE: {role} must name an actor.')])
                    self.assertEqual(model.eligible_performers(CLEAR), set())
                self.assertEqual(model.eligible_performers(AUDIT), {AGENT})

    def test_short_handoff_links_resolve_by_type_and_name(self):
        cleared = 'pr_review#Event:RiskGateCleared'
        process = 'pr_review#Process:RunCodeReview'
        for verb, full, short, error in (
                ('invokes', CLEAR, '#Operation:ClearRiskGate', None),
                ('invokes', CLEAR, '#Contract:ClearRiskGate', None),
                ('invokes', CLEAR, '#Operation:ClearRiskGtae', 'DANGLING_EDGE'),
                ('invokes', CLEAR, '#Process:ClearRiskGate', 'ADDRESS_TYPE_MISMATCH'),
                ('invokes', CLEAR, '#Invalid:Ghost', 'DANGLING_EDGE'),
                ('subscribes', cleared, '#Event:RiskGateCleared', None),
                ('subscribes', cleared, '#Event:RiskGateCleard', 'DANGLING_EDGE')):
            with self.subTest(target=short):
                body = self.files[FILE].replace(f'[{verb}](aim:{full})', f'[{verb}](aim:{short})')
                self.assertNotEqual(body, self.files[FILE])
                model, _ = check.check(ROOT, {**self.files, FILE: body})
                if error:
                    self.assertTrue(any(f'{error}: {short}' in msg for _, _, msg in model.errors), model.errors)
                else:
                    self.assertEqual(model.errors, [])
                assigned = set() if error and verb == 'invokes' else {HUMAN}
                self.assertEqual(model.eligible_performers(CLEAR), assigned)
                self.assertEqual(process in model.inbound[cleared], not (error and verb == 'subscribes'))

    def test_review_criteria_and_summary_format(self):
        model, _ = check.check(ROOT)
        self.assertEqual(model.errors, [])
        blocks = review_blocks(model)
        fields = model.records['pr_review#Record:PullRequest'].fields
        for operation, flag, yes, no in [
                ('pr_review#Operation:CheckBuildAndScope', 'checksGreen', 'Ready', 'Blocked'),
                (AUDIT, 'touchesSensitiveArea', 'HighRisk', 'Standard')]:
            self.assertEqual(fields[flag].scalar, 'boolean')
            self.assertEqual(blocks[operation, 'Input'], ['reviewId: ref(pr_review#PullRequest.id) required'])
            self.assertEqual(blocks[operation, 'Criteria'],
                             [f'{yes} when [reviewId.{flag}] = true', f'otherwise {no}'])
        self.assertEqual(blocks['pr_review#Result:ReviewSummary', 'Format'], ['- text — Markdown'])

    def test_only_the_cleared_review_can_post(self):
        """Simulate the example's wait using its actual step links and resolved row references."""
        model, _ = check.check(ROOT, self.files)
        self.assertEqual(model.errors, [])
        process = 'pr_review#Process:RunCodeReview'
        blocks = review_blocks(model)

        def link(line, verb):
            target, = [address for name, address in check.RELATION_TOKEN.findall(line) if name == verb]
            return target

        def reference(holder, block, row):
            target, = model.schema_refs[holder, block, 'reviewId']
            self.assertEqual(target, 'pr_review#PullRequest.id')
            self.assertIn(f'reviewId: ref({target}) required', blocks[holder, block])
            return target, row[model.schema_fields[target][1].name]

        def emit(line, row):
            event = link(line, 'emits')
            return event, reference(event, 'Payload', row)

        build, audit, wait, post = blocks[process, 'Steps']
        self.assertEqual(link(build, 'invokes'), 'pr_review#Operation:CheckBuildAndScope')
        self.assertEqual(link(audit, 'invokes'), AUDIT)
        self.assertIn('HighRisk', audit.split('continues: ')[1].split(', '))
        gate = link(wait, 'subscribes')
        self.assertEqual(gate, 'pr_review#Event:RiskGateCleared')
        high, = [line for line in blocks[AUDIT, 'Decides'] if line.startswith('- **HighRisk**')]
        clear, = blocks[CLEAR, 'Ensures']
        self.assertEqual(model.eligible_performers(CLEAR), {HUMAN})

        # Two high-risk runs are waiting on different revisions of the same PR.
        rows = [dict(id=run, repo='shop', number=42, author='Kai', checksGreen=True,
                     touchesSensitiveArea=True, status='AwaitingMaintainer')
                for run in ('first', 'second')]
        waiting = {row['id']: (gate, reference(process, 'Input', row)) for row in rows}
        events = [emit(high, row) for row in rows]
        resumed = []

        def advance_waits():
            for run, subscription in list(waiting.items()):
                if subscription in events:
                    del waiting[run]
                    resumed.append((run, link(post, 'invokes')))

        advance_waits()
        self.assertEqual(resumed, [])
        # The maintainer answers the second request first. Match the event against both waits.
        request, requested_review = events[1]
        self.assertEqual(request, 'pr_review#Event:MaintainerSignOffRequested')
        selected, = [row for row in rows if reference(CLEAR, 'Input', row) == requested_review]
        events.append(emit(clear, selected))
        advance_waits()
        self.assertEqual(resumed, [('second', 'pr_review#Operation:PostReviewSummary')])
        self.assertEqual(set(waiting), {'first'})

    def test_agent_process_with_plain_work_and_human_clearance(self):
        process = 'pr_review#Process:ReviewRisk'
        self.files[FILE] = self.files[FILE].replace(
            '### Access\n', f'### Access\n- [invokes](aim:{process})\n', 1)
        self.files[FILE] += (
            '\n## Process: ReviewRisk\n### Summary\nReview a high-risk change.\n'
            '### Steps\n1. Summarize the risks.\n'
            f'2. Obtain clearance — [invokes](aim:{CLEAR})\n')
        model, _ = check.check(ROOT, self.files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.eligible_performers(process), {AGENT})
        self.assertIn(process, model.inbound[CLEAR])
        self.assertEqual(model.eligible_performers(CLEAR), {HUMAN})

    def test_acts_for_neither_assigns_work_nor_bypasses_authz(self):
        body = self.files[FILE].replace('## Persona: Maintainer',
                                       f'### Relations\n- [acts-for](aim:{HUMAN})\n\n## Persona: Maintainer')
        self.files[FILE] = body.replace(GATE, '')
        delegated, _ = check.check(ROOT, self.files)
        self.assertEqual(delegated.errors, [])
        self.assertIn((AGENT, 'acts-for', HUMAN, ''), delegated.relations.outbound(AGENT))
        self.assertEqual(delegated.eligible_performers(CLEAR), {HUMAN})
        self.files[FILE] = body.replace('### Access\n', f'### Access\n- [invokes](aim:{CLEAR})\n', 1)
        restricted, _ = check.check(ROOT, self.files)
        self.assertEqual(restricted.errors, [])
        self.assertTrue(any(AGENT in msg and 'Authz excludes' in msg for _, _, msg in restricted.notes))
        self.assertEqual(restricted.eligible_performers(CLEAR), {HUMAN})
        self.files[FILE] = self.files[FILE].replace(GATE, '')
        self.assertEqual(check.check(ROOT, self.files)[0].eligible_performers(CLEAR), {AGENT, HUMAN})

    def test_promoted_agent_can_play_an_agent_without_inheriting_its_work(self):
        self.files['aim/pr_review/bot/pr_review.bot.aim'] = (
            '---\naim: pr_review.bot\nkind: intent\nnature: agent\nparent: pr_review\n---\n'
            '# Audit helper\n## Summary\nInspect the diff.\n## Requirements\n'
            '- `pr_review#Requirements[EVIDENCE-ONLY]`\n'
            f'## Role\n- [plays](aim:{AGENT})\n## Access\n- [invokes](aim:{AUDIT})\n')
        model, _ = check.check(ROOT, self.files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.relations.nodes['pr_review.bot'], 'Agent')
        self.assertEqual(model.eligible_performers(AUDIT), {AGENT, 'pr_review.bot'})
        self.assertEqual(model.eligible_performers('pr_review#Operation:PostReviewSummary'), {AGENT})

    def test_plays_cannot_cross_the_human_agent_boundary(self):
        for heading, target in [('## Agent: ReviewAgent', HUMAN), ('## Persona: Maintainer', AGENT)]:
            with self.subTest(actor=heading):
                before, after = self.files[FILE].split(heading)
                body = before + heading + after.replace('### Role\n', f'### Role\n- [plays](aim:{target})\n', 1)
                model, _ = check.check(ROOT, {**self.files, FILE: body})
                self.assertTrue(any('ILLEGAL_EDGE' in msg and 'plays' in msg for _, _, msg in model.errors),
                                model.errors)

    def test_agent_is_not_a_core_facet_in_81(self):
        del self.files['AGENTS.md']  # Use the example's original 8.1 declaration.
        model, _ = check.check(ROOT, self.files)
        self.assertNotIn(AGENT, model.relations.nodes)
        self.assertTrue(any('Agent' in msg for _, _, msg in model.errors), model.errors)

    def test_upgrading_cannot_turn_a_package_persona_into_a_core_agent(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / 'intent/orders'
            folder.mkdir(parents=True)
            (folder / 'orders.aim').write_text(
                '---\naim: orders\nkind: intent\nnature: subject\n---\n'
                '# Orders\n## Summary\nApprove orders.\n## Requirements\n- A clerk approves every order.\n'
                '## Agent: Clerk\n### Role\n- Human clerk.\n### Access\n- [invokes](aim:orders#Operation:Approve)\n'
                '## Operation: Approve\n### Summary\nApprove an order.\n### Authz\n- `orders#Agent:Clerk`\n',
                encoding='utf-8')
            bootstrap = ('---\naim_version: "8.1"\naim_root: ./intent/\n'
                         '"packages": ["clerks"]\n"origins": {"Agent": "Persona"}\n---\n')
            for online in (False, True):
                with self.subTest(package_available=online):
                    if online:
                        cache = root / 'intent/specs/packages'
                        cache.mkdir(parents=True)
                        (cache / 'clerks.aim').write_text(
                            '---\naim: clerks\nkind: package\nversion: "1.0"\n---\n'
                            '# Clerks\n## Facet: Agent\n### Origin\n- `Persona`\n', encoding='utf-8')
                    (root / 'AGENTS.md').write_text(bootstrap, encoding='utf-8')
                    old, _ = check.check(root)
                    self.assertEqual(old.errors, [])
                    self.assertEqual(old.relations.types['Agent'], 'Persona')
                    self.assertEqual('Agent' in old.relations.fallback, not online)
                    (root / 'AGENTS.md').write_text(bootstrap.replace('8.1', '8.2'), encoding='utf-8')
                    new, _ = check.check(root)
                    self.assertTrue(any('PACKAGE_FACET_COLLISION' in msg for _, _, msg in new.errors), new.errors)
                    self.assertEqual(new.eligible_performers('orders#Operation:Approve'), set())

    def test_upgrade_uses_the_previous_graph_when_the_role_package_disappears(self):
        body = ('---\naim: orders\nkind: intent\nnature: subject\n---\n# Orders\n'
                '## Summary\nApprove orders.\n## Requirements\n- **APPROVE** — A clerk approves every order.\n'
                '## Agent: Clerk\n### Role\n- Human clerk.\n### Access\n- [invokes](aim:orders#Operation:Approve)\n'
                '## Operation: Approve\n### Summary\nApprove.\n### Authz\n- `orders#Agent:Clerk`\n')
        config = '---\naim_version: "8.1"\npackages: [clerks]\n---\n'
        cache = 'aim/specs/packages/clerks.aim'
        path = 'aim/orders/orders.aim'
        files = {'AGENTS.md': config, path: body,
                 cache: '---\naim: clerks\nkind: package\nversion: "1.0"\n---\n'
                        '# Clerks\n## Facet: Agent\n### Origin\n- `Persona`\n'}
        earlier, _ = check.check(ROOT, files)
        self.assertEqual(earlier.errors, [])
        target = {'AGENTS.md': config.replace('8.1', '8.2'), path: body}
        work = 'orders#Operation:Approve'
        with TemporaryDirectory() as temp:
            for name, snapshot in [('old', files), ('new', target)]:
                for relative, content in snapshot.items():
                    dest = Path(temp, name, relative)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(content, encoding='utf-8')
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(check.main(['--against', str(Path(temp, 'old')), str(Path(temp, 'new'))]), 1)
            self.assertIn('PACKAGE_FACET_COLLISION: orders#Agent:Clerk', out.getvalue())
            self.assertIn('clerks.Agent (Persona)', out.getvalue())
        # A newly declared Agent may act. The collision belongs only to the unchanged Clerk.
        extra = ('## Agent: Assistant\n### Access\n- [invokes](aim:orders#Operation:Approve)\n')
        target[path] = body.split('### Authz')[0] + extra
        after, _ = check.check(ROOT, target, previous=earlier)
        self.assertEqual(after.eligible_performers(work), {'orders#Agent:Assistant'})
        target[path] = target[path].replace('## Agent: Clerk', '## Persona: Clerk')
        resolved, _ = check.check(ROOT, target, previous=earlier)
        self.assertEqual(resolved.errors, [])
        self.assertEqual(resolved.eligible_performers(work), {'orders#Persona:Clerk', 'orders#Agent:Assistant'})

        # The same spelling also survives as the nature of a promoted actor.
        prefix, rest = body.split('## Agent: Clerk\n')
        clerk, op = rest.split('## Operation: Approve\n')
        target[path] = (prefix + '## Operation: Approve\n' + op.replace('orders#Agent:Clerk', 'orders.clerk')
                        + '## Children\n- [clerk](./clerk/orders.clerk.aim)\n')
        target['aim/orders/clerk/orders.clerk.aim'] = (
            '---\naim: orders.clerk\nkind: intent\nparent: orders\nnature: agent\n---\n# Clerk\n'
            + clerk.replace('### ', '## ') + '## Requirements\n- `orders#Requirements[APPROVE]`\n')
        with self.assertRaisesRegex(ValueError, 'same-type'):
            check.follow_modelrefs(earlier, target, {'orders#Agent:Clerk': 'orders.clerk'}, approved_version='8.2')
        child = 'aim/orders/clerk/orders.clerk.aim'
        target[child] = target[child].replace('`orders#Requirements[APPROVE]`', 'Approve orders.')
        old, _ = check.check(ROOT, {**target, 'AGENTS.md': config, cache: files[cache]})
        self.assertEqual(old.errors, [])
        self.assertIn('orders.clerk', old.relations.nodes)
        after, _ = check.check(ROOT, target, previous=old)
        self.assertTrue(any('PACKAGE_FACET_COLLISION: orders.clerk' in msg for _, _, msg in after.errors))
        self.assertFalse(after.eligible_performers(work))

    def test_package_origin_change_cannot_transfer_existing_human_roles(self):
        work = 'orders#Operation:Approve'
        package = ('---\naim: clerks\nkind: package\nversion: "1.0"\n---\n'
                   '# Clerks\n## Facet: Clerk\n### Origin\n- `Persona`\n')
        access = f'### Access\n- [invokes](aim:{work})\n'
        orders = ('---\naim: orders\nkind: intent\nnature: subject\n---\n# Orders\n'
                  '## Summary\nApprove orders.\n## Requirements\n- Clerks approve orders.\n'
                  '## Clerk: Jo\n' + access + '## Persona: Supervisor\n' + access +
                  '## Operation: Approve\n### Summary\nApprove.\n### Authz\n'
                  '- `#Clerk:Jo`\n- `orders.kai`\n- `#Persona:Supervisor`\n'
                  '## Children\n- [Kai](./kai/orders.kai.aim)\n')
        kai = ('---\naim: orders.kai\nkind: intent\nnature: clerk\nparent: orders\n---\n# Kai\n'
               '## Summary\nApprove.\n## Requirements\n- Approve orders.\n' + access.replace('### ', '## '))

        def snapshot(version, origin, online):
            files = {'orders.aim': orders, 'orders.kai.aim': kai}
            config = f'---\naim_version: "{version}"\npackages: [clerks]\n'
            if online:
                files['aim/specs/packages/clerks.aim'] = package.replace('Persona', origin)
            else:
                config += f'origins: {{Clerk: {origin}}}\n'
            files['AGENTS.md'] = config + '---\n'
            return files

        clerks = {'orders#Clerk:Jo', 'orders.kai'}
        for version in ('8.1', '8.2'):
            for online in (True, False):
                with self.subTest(previous=version, online=online):
                    old, _ = check.check(ROOT, snapshot(version, 'Persona', online))
                    self.assertEqual(old.errors, [])
                    same, _ = check.check(ROOT, snapshot('8.2', 'Persona', online), previous=old)
                    self.assertEqual(same.errors, [])
                    self.assertEqual(same.eligible_performers(work), clerks | {'orders#Persona:Supervisor'})
                    target = snapshot('8.2', 'Agent', online)
                    target['orders.aim'] = orders.replace('## Children', '- `#Clerk:Bot`\n## Clerk: Bot\n'
                                                          + access + '## Children')
                    new, _ = check.check(ROOT, target, previous=old)
                    for address in clerks:
                        self.assertTrue(any(f'{address} changed from Persona to Agent' in msg
                                            for _, _, msg in new.errors), new.errors)
                    self.assertEqual(new.eligible_performers(work), {'orders#Persona:Supervisor', 'orders#Clerk:Bot'})

    def test_promoted_nature_change_with_and_without_retained_authority(self):
        actor = 'pr_review.helper'
        path = 'aim/pr_review/helper/pr_review.helper.aim'
        helper = ('---\naim: pr_review.helper\nkind: intent\nnature: persona\nparent: pr_review\n---\n'
                  '# Helper\n## Summary\nHelp review.\n## Requirements\n- Review the request.\n')
        access = f'## Access\n- [invokes](aim:{CLEAR})\n'
        permission = f'- `{actor}`\n'
        body = self.files[FILE].replace(GATE, GATE.rstrip() + '\n' + permission)
        old, _ = check.check(ROOT, {**self.files, FILE: body, path: helper + access})
        self.assertEqual(old.errors, [])
        self.assertEqual(old.eligible_performers(CLEAR), {HUMAN, actor})
        for assigned, allowed in ((True, True), (True, False), (False, True), (False, False)):
            with self.subTest(assigned=assigned, allowed=allowed):
                current = helper.replace('nature: persona', 'nature: agent') + (access if assigned else '')
                files = {**self.files, FILE: body if allowed else self.files[FILE], path: current}
                new, _ = check.check(ROOT, files, previous=old)
                self.assertEqual(bool(new.errors), assigned or allowed, new.errors)
                self.assertEqual(new.eligible_performers(CLEAR), {HUMAN})

    def test_offline_alias_cannot_turn_a_human_clerk_into_an_agent(self):
        package = ('---\naim: clerks\nkind: package\nversion: "1.0"\n---\n'
                   '# Clerks\n## Facet: Broker\n### Origin\n- `Persona`\n')
        body = ('---\naim: orders\nkind: intent\nnature: subject\n---\n# Orders\n'
                '## Summary\nApprove orders.\n## Requirements\n- A clerk approves every order.\n'
                '## Agent: Clerk\n### Access\n- [invokes](aim:orders#Operation:Approve)\n'
                '## Operation: Approve\n### Summary\nApprove.\n### Authz\n- `orders#Agent:Clerk`\n')
        for declaration in ('packages: [clerks]', 'packages:\n- clerks'):
            header = f'---\naim_version: "8.1"\n{declaration}\naliases: {{Agent: clerks.Broker}}\n---\n'
            files = {'orders.aim': body, 'AGENTS.md': header, 'aim/specs/packages/clerks.aim': package}
            old, _ = check.check(ROOT, files)
            self.assertEqual(old.errors, [])
            self.assertEqual(old.relations.types['Agent'], 'Persona')
            files['AGENTS.md'] = header.replace('8.1', '8.2')
            for online in (True, False):
                with self.subTest(declaration=declaration, online=online):
                    if not online:
                        del files['aim/specs/packages/clerks.aim']
                    new, _ = check.check(ROOT, files)
                    self.assertTrue(any('PACKAGE_FACET_COLLISION' in msg for _, _, msg in new.errors))
                    self.assertEqual(new.eligible_performers('orders#Operation:Approve'), set())

    def test_official_package_performers_respect_assignments_and_authz(self):
        for facet, alias in [('Service', 'Service'), ('Software', 'Software'), ('Service', 'Provider')]:
            with self.subTest(facet=facet, alias=alias):
                config = '---\naim_version: "8.2"\npackages: [software]\n'
                if alias != facet:
                    config += f'aliases:\n  {alias}: systems.{facet}\n'
                actor = f'pr_review#{alias}:AuditTool'
                body = self.files[FILE] + (f'\n## {alias}: AuditTool\n### Access\n'
                                           f'- [invokes](aim:{AUDIT})\n- [invokes](aim:{CLEAR})\n')
                body = body.replace('## Operation: AuditDiff\n',
                                    f'## Operation: AuditDiff\n### Authz\n- `{actor}`\n')
                model, _ = check.check(ROOT, {**self.files, 'AGENTS.md': config + '---\n', FILE: body})
                self.assertEqual(model.errors, [])
                self.assertEqual(model.eligible_performers(AUDIT), {actor})
                self.assertEqual(model.eligible_performers(CLEAR), {HUMAN})

    def test_explicit_agent_permission_still_needs_an_assignment(self):
        body = self.files[FILE].replace(GATE, GATE.rstrip() + f'\n- `{AGENT}`\n\n')
        self.files[FILE] = body
        model, _ = check.check(ROOT, self.files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.eligible_performers(CLEAR), {HUMAN})
        self.files[FILE] = body.replace('### Access\n', f'### Access\n- [invokes](aim:{CLEAR})\n', 1)
        model, _ = check.check(ROOT, self.files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.eligible_performers(CLEAR), {HUMAN, AGENT})

    def test_agent_cannot_double_as_a_record(self):
        self.files[FILE] = self.files[FILE].replace('## Agent: ReviewAgent', '## Agent: ReviewAgent\n### Schema')
        model, _ = check.check(ROOT, self.files)
        self.assertTrue(any('NATURE_SECTION_INVALID' in msg for _, _, msg in model.errors))

    def test_agent_is_a_distinct_modelref_target(self):
        self.files[FILE] += ('\n## Record: Note\n### Schema\n```schema\n'
                             'id: string required unique key\nreviewer: modelref(Agent)\n```\n')
        path = 'aim/pr_review/pr_review.Note.entries.aim'
        self.files[path] = ('---\naim: pr_review\nkind: entries\nrecord: pr_review#Record:Note\n---\n'
                            f'## Note: review\n- reviewer: [Reviewer](aim:{AGENT})\n')
        self.assertEqual(check.check(ROOT, self.files)[0].errors, [])
        self.files[path] = self.files[path].replace(AGENT, HUMAN)
        self.assertTrue(any('type Agent' in msg for _, _, msg in check.check(ROOT, self.files)[0].errors))
