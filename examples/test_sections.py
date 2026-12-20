"""AIM 8.2 checks sections against the facet's own vocabulary."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .check import check, report
else:
    from check import check, report


OPERATION = '## Operation: Decide\n### Summary\nDecide the claim.\n'
ASSESSMENT = '## Assessment: Review\n### Summary\nReview the claim.\n### Basis\nPolicy terms.\n'
PACKAGE = ('---\naim: appraisal\nkind: package\n---\n# Appraisal\n'
           '## Facet: Assessment\n### Origin\n- `Operation`\n### Summary\nEvaluate a claim.\n'
           '### Adds\n- `Basis` (optional, prose) — Grounds for the decision.\n')


class SectionTests(unittest.TestCase):
    def model(self, body, nature='subject', package=None, version='8.2'):
        config = 'packages: [appraisal]\norigins:\n  Assessment: Operation\n' if package else ''
        files = {'AGENTS.md': f'---\naim_version: "{version}"\n{config}---\n',
                 'aim/claims/claims.aim': (
                     f'---\naim: claims\nkind: intent\nnature: {nature}\n---\n# Claims\n'
                     '## Summary\nDecide claims.\n## Requirements\n- **LIMIT** — Decide within five days.\n'
                     + body)}
        if package == 'loaded':
            files['aim/specs/packages/appraisal.aim'] = PACKAGE
        return check(Path(__file__).parent, files)[0]

    def assert_invalid(self, model, title):
        self.assertEqual(len(model.errors), 1, model.errors)
        message = model.errors[0][2]
        self.assertIn('NATURE_SECTION_INVALID', message)
        self.assertIn(title, message)

    def test_operation_rejects_misspelled_heading_even_when_empty(self):
        for version in ('8.1', '8.2'):
            for content in ('', '- Decide within five days.\n'):
                with self.subTest(version=version, content=content):
                    model = self.model(OPERATION + '### Ensure\n' + content, version=version)
                    self.assert_invalid(model, 'Ensure')
                    path, line, msg = model.errors[0]
                    self.assertEqual(model.files[path].splitlines()[line - 1], '### Ensure')
                    self.assertIn('Ensures', msg)

    def test_promoted_operation_checks_lifted_headings(self):
        self.assert_invalid(self.model('## Steps\n1. Review.\n', nature='operation'), 'Steps')
        self.assertEqual(self.model('## Ensures\n- Decide on time.\n', nature='operation').errors, [])

    def test_heading_text_inside_a_fence_is_not_a_section(self):
        model = self.model(OPERATION + '```markdown\n### Ensure\n## Unexpected\n```\n### Ensures\n- Decide.\n')
        self.assertEqual(model.errors, [])

    def test_loaded_package_accepts_only_declared_additions(self):
        self.assertEqual(self.model(ASSESSMENT + '### Ensures\n- Decide.\n', package='loaded').errors, [])
        self.assert_invalid(self.model(ASSESSMENT.replace('Basis', 'Bsis'), package='loaded'), 'Bsis')

    def test_package_and_facet_names_keep_their_origin_across_markdown_spacing(self):
        model = self.model(ASSESSMENT + '### Ensures\n- Decide.\n', package='loaded')
        files = {path: text.replace('## Assessment: Review', '  ##\tAssessment:\tReview ##')
                 .replace('## Facet: Assessment', '   ##\tFacet:\tAssessment #')
                 .replace('### Origin', ' ###\tOrigin ##').replace('- `', ' -\t`')
                 for path, text in model.files.items()}
        reflowed = check(Path(__file__).parent, files)[0]
        self.assertEqual(reflowed.errors, [])
        self.assertEqual(reflowed.relations.types['Assessment'], 'Operation')
        self.assertIn('claims#Assessment:Review', reflowed.relations.nodes)

    def test_fallback_is_local_to_the_unavailable_specialization(self):
        model = self.model(ASSESSMENT + OPERATION + '### Ensure\n- Decide.\n', package='missing')
        self.assert_invalid(model, 'Ensure')
        self.assertTrue(any('PACKAGE_FALLBACK' in msg and 'Basis' in msg for _, _, msg in model.notes),
                        model.notes)

    def test_default_report_discloses_package_fallback_in_82(self):
        for version in ('8.1', '8.2'):
            with self.subTest(version=version), TemporaryDirectory() as root:
                model = self.model(ASSESSMENT, package='missing', version=version)
                for name, body in model.files.items():
                    path = Path(root, name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(body, encoding='utf-8')
                for notes in (False, True):
                    with redirect_stdout(io.StringIO()) as output:
                        self.assertTrue(report(root, notes=notes))
                    text = output.getvalue()
                    if version == '8.2':
                        self.assertIn('2 package fallback notices', text.splitlines()[0])
                    else:
                        self.assertNotIn('package fallback', text)
                    if notes or version == '8.2':
                        self.assertEqual(text.count('PACKAGE_FALLBACK:'), 2)
                        self.assertIn('claims.aim:11: PACKAGE_FALLBACK: Assessment as Operation', text)
                        self.assertIn('claims.aim:14: PACKAGE_FALLBACK: cannot check Basis', text)
                    else:
                        self.assertNotIn('PACKAGE_FALLBACK:', text)

    def test_promoted_fallback_is_checked_again_when_package_returns(self):
        body = '## Expects\n- Must be eligible.\n## Bassis\nPolicy terms.\n'
        fallback = self.model(body, nature='assessment', package='missing')
        self.assertEqual(fallback.errors, [])
        self.assertTrue(any('PACKAGE_FALLBACK' in msg and 'Bassis' in msg for _, _, msg in fallback.notes))
        self.assert_invalid(self.model(body, nature='assessment', package='loaded'), 'Bassis')

    def test_an_unavailable_package_without_a_cached_origin_is_an_error(self):
        files = self.model(ASSESSMENT, package='missing').files.copy()
        files['AGENTS.md'] = '---\naim_version: "8.2"\npackages: [appraisal]\n---\n'
        model, _ = check(Path(__file__).parent, files)
        self.assertTrue(any('PACKAGE_UNAVAILABLE' in msg for _, _, msg in model.errors))

    def test_sibling_facet_needs_the_same_declaration_as_an_inline_facet(self):
        path = 'aim/claims/claims.assessment.aim'
        for version in ('8.1', '8.2'):
            with self.subTest(version=version):
                files = self.model('', version=version).files.copy()
                files[path] = '---\naim: claims\nkind: assessment\n---\n# Assessments\n' + ASSESSMENT
                missing = f'---\naim_version: "{version}"\npackages: [appraisal]\n'
                files['AGENTS.md'] = missing + '---\n'
                model, _ = check(Path(__file__).parent, files)
                self.assertEqual(len(model.errors), 1, model.errors)
                self.assertEqual(model.errors[0][:2], (path, 3))
                self.assertIn('PACKAGE_UNAVAILABLE', model.errors[0][2])
                files['AGENTS.md'] = missing + 'origins: {Assessment: Operation}\n---\n'
                model, _ = check(Path(__file__).parent, files)
                self.assertEqual(model.errors, [])
                self.assertIn('claims#Assessment:Review', model.relations.nodes)
                self.assertTrue(any(p == path and 'PACKAGE_FALLBACK' in msg for p, _, msg in model.notes))
                files['aim/specs/packages/appraisal.aim'] = PACKAGE
                model, _ = check(Path(__file__).parent, files)
                self.assertEqual(model.errors + model.notes, [])
                self.assertIn('claims#Assessment:Review', model.relations.nodes)

    def test_package_file_kinds_are_not_sibling_facets(self):
        files = self.model('', package='loaded').files.copy()
        files['aim/specs/packages/appraisal.aim'] += '## File Kinds\n- `register` — list of assignments.\n'
        files['aim/claims/claims.register.aim'] = '---\naim: claims\nkind: register\n---\n# Register\n'
        self.assertEqual(check(Path(__file__).parent, files)[0].errors, [])

    def test_missing_package_does_not_hide_a_work_reference_with_unknown_type(self):
        body = OPERATION + '### Ensures\n- [invokes](aim:claims#UnknownReview:Verify)\n'
        model = self.model(body, package='missing')
        self.assertTrue(any('PACKAGE_UNAVAILABLE' in msg and 'claims#UnknownReview:Verify' in msg
                            for _, _, msg in model.errors), model.errors)

    def test_core_extension_requires_its_package_and_is_scoped_to_its_target(self):
        event = '## Event: Paid\n### Summary\nPaid.\n### Routing\n- Channel: claims\n'
        self.assert_invalid(self.model(event), 'Routing')
        files = self.model(event + OPERATION + '### Routing\n').files.copy()
        files['AGENTS.md'] = '---\naim_version: "8.2"\npackages: [software]\n---\n'
        model, _ = check(Path(__file__).parent, files)
        self.assert_invalid(model, 'Routing')
        self.assertIn('Operation:Decide', model.errors[0][2])
