"""Package source selection must not silently change who can act."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import check, test_work_graph as work
else:
    import check
    import test_work_graph as work


SOFTWARE = (Path(work.ROOT).parent / 'packages/software.aim').read_text(encoding='utf-8')
LEGACY = ''.join(line for line in SOFTWARE.splitlines(keepends=True)
                 if not line.startswith('- **Optional actions')).replace('version: "1.1"', 'version: 1.0')


def package(name, includes):
    return f'---\naim: {name}\nkind: package\nversion: "1.0"\nincludes: {includes}\n---\n# {name}\n'


class PackageSourceTests(unittest.TestCase):
    def setUp(self):
        project = TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name)
        self.view = work.OptionalViewActionTests()
        self.files = self.view.example().files.copy()

    def put(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding='utf-8')

    def model(self, packages, config=''):
        self.files['AGENTS.md'] = f'---\naim_version: "8.2"\npackages: {packages}\n{config}---\n'
        return check.check(self.root, self.files)[0]

    def callers(self, model):
        return model.eligible_performers(self.view.work, optional_action_on=self.view.view)

    def assert_version(self, model, version):
        self.assertEqual(model.errors, [])
        self.assertEqual(model.relations.package_versions['software'], version)
        self.assertIn('systems', model.relations.packages)
        supported = version in ('1.1', '1.1.0')
        self.assertEqual(self.callers(model), {self.view.employee, self.view.manager} if supported else set())
        notices = [msg for _, _, msg in model.notes if 'Optional View actions' in msg]
        self.assertEqual(len(notices), 0 if supported else 1)
        if notices:
            self.assertIn('loaded version ' + version, notices[0])

    def test_explicit_local_source_survives_direct_and_nested_declarations(self):
        self.put('desk.aim', package('desk', '{software: ./software.aim}'))
        self.put('vendor/pack.aim', package('pack', '\n  desk: ./apps/desk.aim'))
        self.put('vendor/apps/desk.aim', package('desk', "{software: '../library, #2/software.aim'}"))
        for version in ('1.0', '1.1', '1.10'):
            source = SOFTWARE if version == '1.1' else LEGACY.replace('version: 1.0', 'version: ' + version)
            self.put('software.aim', source)
            self.put('vendor/library, #2/software.aim', source)
            self.put('aim/specs/packages/software.aim', LEGACY if version == '1.1' else SOFTWARE)
            for name in ('software', 'desk', 'pack'):
                with self.subTest(version=version, package=name):
                    path = 'vendor/pack.aim' if name == 'pack' else f'{name}.aim'
                    self.assert_version(self.model(f'{{{name}: ./{path}}}'), version)

    def test_explicit_source_overrides_bare_requests_in_either_order(self):
        self.files['aim/specs/packages/desk.aim'] = package('desk', '{software: ./old/software.aim}')
        self.files['aim/specs/packages/old/software.aim'] = LEGACY
        self.files['aim/specs/packages/software.aim'] = SOFTWARE
        for packages in ('[software, desk]', '[desk, software]',
                         '{desk: "", software: ./aim/specs/packages/old/software.aim}'):
            with self.subTest(packages=packages):
                self.assert_version(self.model(packages), '1.0')

    def test_only_dependencies_of_the_selected_source_are_loaded(self):
        self.files['shop.aim'] = work.intent('shop', 'subject', '# Shop\n## Summary\nA shop.')
        self.files['aim/specs/packages/desk.aim'] = package('desk', '[software]')
        self.files['aim/specs/packages/office.aim'] = package('office', '{desk: ./other/desk.aim}')
        self.files['aim/specs/packages/other/desk.aim'] = package('desk', '[systems]')
        for packages in ('[office, desk]', '[desk, office]'):
            with self.subTest(packages=packages):
                model = self.model(packages)
                self.assertEqual(model.errors, [])
                self.assertNotIn('software', model.relations.packages)
                self.assertIn('systems', model.relations.packages)

    def test_conflicting_explicit_sources_never_select_a_version_by_order(self):
        self.put('desk.aim', package('desk', '{software: ./old/software.aim}'))
        self.put('office.aim', package('office', '{software: ./new/software.aim}'))
        self.put('old/software.aim', LEGACY)
        self.put('new/software.aim', SOFTWARE)
        for second in ('software: ./new/software.aim', 'office: ./office.aim'):
            for packages in (f'{{desk: ./desk.aim, {second}}}', f'{{{second}, desk: ./desk.aim}}'):
                with self.subTest(packages=packages):
                    model = self.model(packages)
                    self.assertTrue(any('old/software.aim' in msg and 'new/software.aim' in msg
                                        for _, _, msg in model.errors), model.errors)
                    self.assertNotIn('software', model.relations.package_versions)
                    self.assertEqual(self.callers(model), set())

    def test_self_replacing_include_cannot_enable_an_optional_action(self):
        self.files['aim/specs/packages/desk.aim'] = package('desk', '{desk: ./other/desk.aim}')
        self.files['aim/specs/packages/other/desk.aim'] = package('desk', '[software]')
        model = self.model('[desk]')
        self.assertTrue(any('PACKAGE_CYCLE' in msg for _, _, msg in model.errors), model.errors)
        self.assertEqual(self.callers(model), set())

    def test_self_include_and_two_package_cycle_cannot_supply_software(self):
        self.put('office.aim', package('office', '{desk: ./desk.aim}'))
        for included in ('desk', 'office'):
            with self.subTest(included=included):
                self.put('desk.aim', package('desk', f'{{{included}: ./{included}.aim, software: ""}}'))
                model = self.model('{desk: ./desk.aim, legal: ""}')
                self.assertTrue(any(path in ('desk.aim', 'office.aim') and no == 5 and 'PACKAGE_CYCLE' in msg
                                    for path, no, msg in model.errors), model.errors)
                self.assertIn('legal', model.relations.packages)
                self.assertNotIn('software', model.relations.package_versions)
                self.assertEqual(self.callers(model), set())

    def test_cycle_in_shadowed_cache_does_not_invalidate_selected_source(self):
        self.files['aim/specs/packages/desk.aim'] = package('desk', '[desk]')
        self.put('office.aim', package('office', '{desk: ./desk.aim}'))
        self.put('desk.aim', package('desk', '[software]'))
        self.assert_version(self.model('{office: ./office.aim, desk: ""}'), '1.1')

    def test_software_cannot_authorize_callers_through_its_own_cycle(self):
        self.put('software.aim', SOFTWARE.replace('  - systems', '  - systems\n  - software'))
        model = self.model('{software: ./software.aim}')
        self.assertTrue(any('PACKAGE_CYCLE: software -> software.' in msg for _, _, msg in model.errors))
        self.assertEqual(self.callers(model), set())

    def test_unknown_url_and_missing_path_do_not_load_the_bundled_version(self):
        for source in ('https://example.invalid/software.aim', './missing/software.aim'):
            with self.subTest(source=source):
                self.put('desk.aim', package('desk', f'{{software: {source}}}'))
                if source.startswith('./'):
                    self.files['aim/specs/packages/software.aim'] = SOFTWARE
                else:
                    self.files.pop('aim/specs/packages/software.aim', None)
                model = self.model('{desk: ./desk.aim}')
                self.assertIn('software', model.relations.unloaded)
                self.assertTrue(any('PACKAGE_UNAVAILABLE' in msg for _, _, msg in model.errors), model.errors)
                self.assertEqual(self.callers(model), set())

    def test_bad_included_header_reports_the_file_without_substitution(self):
        self.put('desk.aim', package('desk', '{software: ./old/software.aim}'))
        self.put('aim/specs/packages/software.aim', SOFTWARE)
        path = 'old/software.aim'
        for bad, line in ((LEGACY.replace('aim: software', 'aim: other'), 1),
                          (LEGACY.replace('version: 1.0', 'version: 1.0\nversion: 1.1'), 5)):
            with self.subTest(line=line):
                self.put(path, bad)
                model = self.model('{desk: ./desk.aim}')
                self.assertIn((path, line), [(file, no) for file, no, _ in model.errors])
                self.assertIn('software', model.relations.unloaded)
                self.assertEqual(self.callers(model), set())

    def test_bare_and_url_includes_keep_project_cache_and_catalog_fallback(self):
        cache = 'intent/specs/packages/software.aim'
        for includes in ('[software]', '{software: https://intentmodel.org/packages/software.aim}',
                         '{software: https://example.invalid/software.aim}'):
            with self.subTest(includes=includes):
                self.put('desk.aim', package('desk', includes))
                self.files[cache] = LEGACY
                self.assert_version(self.model('{desk: ./desk.aim}', 'aim_root: ./intent/\n'), '1.0')
                del self.files[cache]
                if 'example.invalid' not in includes:
                    self.assert_version(self.model('{desk: ./desk.aim}', 'aim_root: ./intent/\n'), '1.1')

    def test_missing_domain_include_keeps_cached_core_origin(self):
        self.put('desk.aim', package('desk', '{clerks: ./unavailable/clerks.aim}'))
        self.files['shop.aim'] = work.intent('shop', 'subject', '## Clerk: Liaison\n### Role\n- A human.')
        model = self.model('{desk: ./desk.aim}', 'origins: {Clerk: Persona}\n')
        self.assertEqual(model.errors, [])
        self.assertEqual(model.relations.types['Clerk'], 'Persona')
        self.assertTrue(any('PACKAGE_FALLBACK: Clerk as Persona' in msg for _, _, msg in model.notes))


if __name__ == '__main__':
    unittest.main()
