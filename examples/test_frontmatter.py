"""Equivalent header forms must not change authority or the model being checked."""
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import check, test_requirement_sources as sources
else:
    import check
    import test_requirement_sources as sources


class FrontmatterTests(unittest.TestCase):
    def test_string_forms_keep_inferred_requirements_unconfirmed(self):
        for field in ('provenance: !!str inferred', "!!str 'provenance': !!str 'inferred' # draft",
                      '"proven\\u0061nce": "infe\\u0072red"', 'provenance:\n  inferred',
                      'provenance: |-\n  inferred', 'provenance: >\n  inferred',
                      'provenance: !!str |2- # draft\n  inferred', 'provenance: >+\n  inferred\n',
                      'provenance:\n  !!str |-\n    inferred'):
            with self.subTest(field=field):
                body = '\ufeff' + sources.MODEL.replace('nature: subject', f'nature: subject\n{field}')
                model = sources.RequirementSources().child_model(parent=body, label='COST')
                self.assertIn('claims.aim', model.relations.inferred)
                self.assertFalse(model.reusers)
                self.assertIsNone(model.confirmed_requirement('claims#Requirements[COST]'))
                self.assertIsNotNone(model.confirmed_requirement('claims#Requirements[SPEED]'))
                self.assertEqual(len(model.errors), 1, model.errors)
                self.assertIn('INVALID_REQUIREMENT_REUSE', model.errors[0][2])

    def test_top_level_flow_mapping_keeps_source_lines_and_nested_metadata(self):
        header = ('\ufeff--- # YAML\r\n{aim: claims, kind: intent, nature: subject,\r\n'
                  ' metadata: {provenance: confirmed, tags: [a, "b,c"]},\r\n'
                  ' "provenance": !!str inferred}\r\n---\r\n# Claims')
        meta, lines, offset = check.frontmatter(header)
        self.assertEqual(meta['provenance'], ('inferred', 4))
        self.assertEqual(meta['metadata'], ({'provenance': 'confirmed', 'tags': ['a', 'b,c']}, 3))
        self.assertEqual(lines[offset:], ['# Claims'])
        self.assertEqual(offset, 5)

    def test_block_and_flow_bootstraps_keep_package_names_and_quoted_paths(self):
        expected = {'aim_version': '8.10', 'aim_root': './work, #2/', 'packages': {'a': '', 'b': ''},
                    'aliases': {'Worker': 'a.Clerk'}, 'models': {'pay': '../cash, #1', 'hr': 'https://x/y#z'}}
        for body in (
                """'aim_version': !!str 8.10 # do not round
aim_root: './work, #2/' # path
packages: # unindented list
- a
- 'b' # item
aliases:
  "Worker": a.Clerk
models:
  pay: "../cash, #1"
  hr: https://x/y#z""",
                """aim_version: |-
  8.10
aim_root: "./work, #2/"
packages: [a, # one
  "b",] # two
aliases: {'Worker': a.Clerk}
models: {"pay": "../cash, #1", hr: https://x/y#z} # providers"""):
            with self.subTest(body=body):
                self.assertEqual(check.model_config('.', f'\ufeff---\n{body}\n---\n'), expected)

    def test_unindented_package_includes_are_loaded(self):
        files = {'AGENTS.md': '---\naim_version: "8.2"\npackages:\n- workspace\n---\n',
                 'aim/specs/packages/workspace.aim': '\ufeff---\naim: workspace\nkind: package\n'
                                                      'includes:\n- roles # required\nversion: "1.10"\n---\n',
                 'aim/specs/packages/roles.aim': '---\naim: roles\nkind: package\nversion: "1.0"\n---\n'}
        model, _ = check.check('.', files)
        self.assertEqual(model.errors, [])
        self.assertEqual(model.relations.package_versions, {'roles': '1.0', 'workspace': '1.10'})

    def test_ambiguous_provenance_neither_confirms_nor_crashes(self):
        for field in ('provenance: unknown', 'provenance: [inferred]', 'provenance: *status',
                      'provenance: !!map confirmed', 'provenance: !!str !!str confirmed',
                      'provenance: "inferred" junk', 'provenance: "unfinished',
                      'provenance: inferred\n"provenance": confirmed', '<<: {provenance: inferred}'):
            with self.subTest(field=field):
                body = sources.MODEL.replace('nature: subject', f'nature: subject\n{field}')
                model = sources.RequirementSources().child_model(parent=body, label='COST')
                self.assertTrue(any(path == 'claims.aim' and 'frontmatter' in msg
                                    for path, _, msg in model.errors), model.errors)
                self.assertFalse(model.reusers)
                self.assertIsNone(model.confirmed_requirement('claims#Requirements[COST]'))

    def test_invalid_bootstrap_reports_its_source_and_cannot_select_a_stale_model(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'aim').mkdir()
            (root / 'aim/claims.aim').write_text(sources.MODEL, encoding='utf-8')
            for problem in ('"aim_version": 8.1', 'aim_root: "broken', 'aim_root: "\\u0000"',
                            'aliases: {Agent: clerks.Broker, "Agent": staff.Helper}',
                            'aliases:{Agent: clerks.Broker}', 'aliases: {Agent: unqualified}',
                            'models: {pay: [../here, ../elsewhere]}', 'packages: [a, a]',
                            'packages: [missing', 'origins: &old {Agent: Persona}', 'aliases: *old'):
                with self.subTest(problem=problem):
                    (root / 'AGENTS.md').write_text(f'---\naim_version: "8.2"\n{problem}\n---\n', encoding='utf-8')
                    self.assertEqual(check.load(root), {})
                    with redirect_stdout(io.StringIO()) as output:
                        self.assertEqual(check.main([temp]), 1)
                    self.assertIn('AGENTS.md:3:', output.getvalue())
                    self.assertNotIn('passed', output.getvalue())
                    with self.assertRaises(check.FrontmatterError):
                        check.specification_for_edit(root)

    def test_invalid_cached_package_reports_the_offending_header(self):
        path = 'aim/specs/packages/roles.aim'
        files = {'AGENTS.md': '---\naim_version: "8.2"\npackages: [roles]\n---\n',
                 path: '---\naim: roles\nkind: package\nversion: "1.0"\nversion: "1.1"\n---\n'}
        model, _ = check.check('.', files)
        self.assertTrue(any((file, line) == (path, 5) and 'duplicate key' in msg
                            for file, line, msg in model.errors), model.errors)
        self.assertNotIn('roles', model.relations.package_versions)


if __name__ == '__main__':
    unittest.main()
