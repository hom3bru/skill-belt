"""Independent fixtures for blocked reuse and a separately gated original build."""
import copy
import tempfile
import unittest
from pathlib import Path
from test_aa import aa, fixture


class LicenceBuildOwn(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.run, self.record = fixture(Path(self.temp.name))
        self.item = self.record['items'][0]
        self.legal = self.item['ledger']['legal']
        # The captured donor describes behavior but supplies no LICENSE grant.
        self.legal.update(flag='RED', route='discard', license_parts=['No LICENSE: no permission to copy.'])
        self.item['decision'].update(result='DISCARD')
        self.item['decision'].pop('transfer')

    def errors(self):
        return ' '.join(aa.validate(self.record, self.run))

    def companion(self):
        self.legal['parts'] = [dict(id='original', part='Original retry implementation', flag='GREEN',
            route='idea-only', basis='Public behavior contract only; no protected expression.',
            patent_signal='none', terms_restriction='none')]
        self.legal['build_own'] = dict(legal_part='original', behavior='Retry with a stable request ID.',
            own_tests='Author a timeout-after-acceptance test; disconnect stable IDs to make it fail.', no_copy=True)

    def test_missing_licence_cannot_silently_discard(self):
        self.assertIn('build_own', self.errors())

    def test_unknown_without_new_classification_cannot_bypass(self):
        self.legal['flag'] = 'UNKNOWN'
        self.assertIn('build_own', self.errors())

    def test_original_build_validates_and_reports_before_reuse(self):
        self.companion()
        self.assertEqual(self.errors(), '')
        report = aa.render(self.record, self.run)
        self.assertIn('Build our own:', report)
        self.assertLess(report.index('Build our own:'), report.index('Whole tool:'))
        self.assertIn('DISCARD (tool only)', report)
        self.assertTrue(aa.check_output(self.record, self.run, report))
        with self.assertRaises(aa.Invalid):
            aa.check_output(self.record, self.run, report.replace('Build our own:', 'Reuse:'))

    def test_broken_companions_fail(self):
        self.companion()
        good = copy.deepcopy(self.legal)
        for field, value in [('legal_part', 'missing'), ('no_copy', False), ('own_tests', ''), ('behavior', '')]:
            with self.subTest(field=field):
                self.legal.clear(); self.legal.update(copy.deepcopy(good))
                self.legal['build_own'][field] = value
                self.assertTrue(self.errors())

    def test_every_blocked_part_requires_coverage(self):
        self.companion()
        self.legal['parts'].append(dict(id='assets', part='Unlicensed assets', flag='RED', route='discard', basis='No grant'))
        self.assertIn('build_own', self.errors())

    def test_named_blockers_only(self):
        for kind in ('patent', 'terms', 'trademark', 'hard-line'):
            self.legal['build_own_blocker'] = dict(kind=kind, basis='Specific unresolved restriction on the proposed build.')
            self.assertEqual(self.errors(), '')
        self.legal['build_own_blocker']['kind'] = 'licence'
        self.assertIn('blocker', self.errors())

    def test_hard_line_cannot_use_companion(self):
        self.companion()
        self.legal['hard_line_hit'] = True
        self.assertIn('hard line', self.errors())

    def test_companion_does_not_clear_terms_or_patents(self):
        self.companion()
        for field, value in [('terms_restriction', 'unknown'), ('patent_signal', 'hit')]:
            part = self.legal['parts'][0]
            part[field] = value
            self.assertTrue(self.errors())
            part[field] = 'none'

    def test_clean_room_requires_firewall(self):
        self.companion()
        self.legal['parts'][0]['route'] = 'clean-room'
        self.assertIn('firewall', self.errors())
        self.legal['build_own']['firewall'] = dict(implementer_unexposed=True,
            separation_evidence='Separate spec/implementer contexts; only behavior spec crossed; logged Q&A and hashes.')
        self.assertEqual(self.errors(), '')
        self.legal['build_own']['firewall']['implementer_unexposed'] = False
        self.assertIn('unexposed', self.errors())

    def test_blocked_render_is_explicit(self):
        self.legal['build_own_blocker'] = dict(kind='trademark', basis='Required donor mark cannot be used; choose independent branding before proceeding.')
        report = aa.render(self.record, self.run)
        self.assertIn('Build our own blocked — trademark:', report)
        self.assertNotIn('Build our own:', report)

    def test_malformed_fields_and_self_companion_fail(self):
        self.companion()
        good = copy.deepcopy(self.legal)
        for key in ('build_own', 'build_own_blocker'):
            for value in (None, [], 'proposed', {}):
                self.legal.clear(); self.legal.update(copy.deepcopy(good))
                self.legal.pop('build_own')
                self.legal[key] = value
                with self.subTest(key=key, value=value):
                    self.assertTrue(self.errors())
        self.legal.clear(); self.legal.update(good)
        self.legal['parts'][0].update(flag='RED', build_own=copy.deepcopy(self.legal['build_own']))
        self.assertTrue(self.errors())

    def test_blank_blocker_basis_fails(self):
        self.legal['build_own_blocker'] = dict(kind='terms', basis='  ')
        self.assertTrue(self.errors())

    def test_yellow_companion_requires_explicit_prerequisite(self):
        self.companion()
        part = self.legal['parts'][0]
        for field in ('patent_signal', 'terms_restriction'):
            for value in ('unknown', 'hit' if field == 'patent_signal' else 'present'):
                part.update(patent_signal='none', terms_restriction='none', flag='YELLOW')
                part[field] = value
                self.legal['escalate_to_lawyer'] = True
                self.legal['build_own'].pop('prerequisite', None)
                self.assertIn('prerequisite', self.errors())
                self.legal['build_own']['prerequisite'] = 'Resolve the named patent/terms restriction before implementation; counsel for patent hit.'
                self.assertEqual(self.errors(), '')

    def test_waived_unknown_still_needs_build_own(self):
        self.legal.update(flag='UNKNOWN', waiver=dict(by='owner', covers='licence', text='Allow conditional reuse of unclear licence.', date='2026-11-06'))
        self.assertIn('build_own', self.errors())
        self.companion()
        self.assertEqual(self.errors(), '')
