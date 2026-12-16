"""Fail-closed CI planning and deployed (not merely green) release baselines."""
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


with patch.object(sys, 'path', [str(ROOT / 'tools/ci'), *sys.path]):
    PLAN = module('tk2_scope_plan', ROOT / 'tools/ci/plan.py')
PUBLISHED = module('tk2_published_base', ROOT / 'tools/ci/published_base.py')


class Repository:
    def __init__(self, path):
        self.path = Path(path)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.email', 'ci@example.invalid')
        self.git('config', 'user.name', 'CI fixture')
        entries = [dict(id='mainland' + date, year=int(date[:3]), month=int(date[4:6]),
                        file='scenarios/' + date + '.json') for date in ('184-02', '194-06', '217-07')]
        self.write(PLAN.INDEX, dict(schema='tk2-campaign-sources-v1', default='mainland184-02', scenarios=entries))
        for row in entries:
            self.write('game/config/campaigns/' + row['file'], dict(
                schema='tk2-campaign-override-v1', id=row['id'], overrides={'set': {'title': row['id']}}))
            self.write('game/data/campaigns/' + Path(row['file']).name, dict(
                id=row['id'], title=row['id'], initial_owners={'city': 'wei'},
                travel_rules={'geometry_sha256': '0' * 64}))
        self.write('game/data/campaigns/index.json', dict(schema='tk2-campaign-index-v1',
            default='mainland184-02', catalogs=['campaigns/' + Path(row['file']).name for row in entries], summary=[]))
        self.write('game/config/route-geometry.json', dict(schema='fixture-route', routes=[1],
            sources={name: self.sha(name) for name in self.source_paths()}))
        self.write('README.md', 'Documentation\n')
        self.base = self.save('Published baseline')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.path), *args], stderr=subprocess.DEVNULL).decode().strip()

    def write(self, name, value):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, sort_keys=True) + '\n' if isinstance(value, (dict, list)) else value)

    def read(self, name):
        return json.loads((self.path / name).read_text())

    def sha(self, name):
        return hashlib.sha256((self.path / name).read_bytes()).hexdigest()

    def source_paths(self):
        return ['game/config/campaigns/' + row['file'] for row in self.read(PLAN.INDEX)['scenarios']]

    def save(self, message='Changes'):
        self.git('add', '-A')
        self.git('commit', '-q', '-m', message)
        return self.git('rev-parse', 'HEAD')

    def plan(self, head=None, **kwargs):
        return PLAN.make_plan(self.path, self.base, head or self.git('rev-parse', 'HEAD'), **kwargs)


class ScopePlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='tk2-ci-scope-')
        self.addCleanup(self.temp.cleanup)
        self.repo = Repository(self.temp.name)

    def changed(self, path, value='changed\n'):
        self.repo.write(path, value)
        return self.repo.save()

    def test_registered_studies_require_intact_producers_and_single_study_scope(self):
        for key, study in PLAN.STUDIES.items():
            with self.subTest(key=key):
                self.repo.git('reset', '--hard', self.repo.base)
                for path in study.checked | study.frozen:
                    self.repo.write(path, 'registered')
                source = self.repo.save()
                with patch.dict(PLAN.STUDIES, {key: replace(study, source=source)}):
                    selected = self.repo.plan()
                    self.assertEqual((selected['mode'], selected['study']), ('offline-evidence', key))
                    self.assertTrue(self.repo.plan(force_full=True)['full'])
                    self.changed('tools/economy-balance/' + study.results, 'new analysis')
                    self.assertEqual(self.repo.plan()['study'], key)
                    other = next(value for name, value in PLAN.STUDIES.items() if name != key)
                    for path in ('tools/browser-tests/transfer-city-rations.mjs', 'source/remake/travel.py',
                                 'tools/economy-balance/unregistered.py', other.protocol, study.protocol,
                                 'tools/economy-balance/' + study.producers[0]):
                        with self.subTest(path=path):
                            self.changed(path, 'changed')
                            self.assertTrue(self.repo.plan()['full'])
                            self.repo.git('reset', '--hard', source)
                    (self.repo.path / next(iter(study.checked))).unlink()
                    self.repo.save()
                    self.assertTrue(self.repo.plan()['full'])

    def test_docs_allowlist_is_nonvacuous_and_excludes_audit_json(self):
        self.changed('README.zh-TW.md', '說明\n')
        self.changed('docs/nested/design.md', 'Plan\n')
        self.changed('docs/scenario-history-audit-20261025.md', 'Historical report prose\n')
        self.changed('docs/ruler-affiliation-audit-20261027.md', 'Ruler report prose\n')
        self.changed('docs/retainer-affiliation-audit-20261027.md', 'Retainer report prose\n')
        result = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(result['mode'], 'docs')
        self.assertEqual(result['groups'], [])
        self.assertEqual(result['python_groups'], [])
        self.assertFalse(any(result[field] for field in ('web', 'native', 'rules', 'soak', 'resupply', 'publish')))
        self.changed('docs/unknown-audit.json', {})
        self.assertTrue(self.repo.plan()['full'])

    def test_generated_ruler_audit_uses_the_existing_report_consistency_scope(self):
        # The source-and-browser job checks generated reports. Changing only
        # their JSON must select that job without the full native/rule matrix;
        # their Markdown companions retain the ordinary documentation policy.
        for path in ('docs/officer-stat-scenarios-v1.json',
                     'docs/scenario-history-audit-20261025.json',
                     'docs/ruler-affiliation-audit-20261027.json',
                     'docs/retainer-affiliation-audit-20261027.json'):
            with self.subTest(path=path):
                self.changed(path, {})
                result = self.repo.plan()
                self.assertEqual(result['mode'], 'scoped', result['reasons'])
                self.assertIn('scenarios', result['groups'])
                self.assertTrue(result['web'])
                self.assertEqual(result['scenario_ids'],
                                 ['mainland184-02', 'mainland194-06', 'mainland217-07'])
                self.assertEqual(result['python_groups'], ['global'])
                self.assertFalse(any(result[field] for field in
                                     ('full', 'native', 'rules', 'soak', 'resupply')))

    def test_cover_audio_and_all_icon_sizes_have_small_scopes(self):
        for path in ('game/loading-cover.js', 'game/loading-cover.css',
                     'game/assets/loading/cover.png', 'game/assets/site-icon-32.png',
                     'game/favicon.svg', 'game/audio.js', 'game/assets/audio/title.ogg',
                     'tests/test_remake_loading_cover.cjs'):
            self.repo.write(path, 'asset\n')
        self.repo.save()
        result = self.repo.plan()
        self.assertEqual(result['mode'], 'scoped')
        self.assertEqual(result['groups'], ['boot', 'audio', 'cloud'])
        self.assertFalse(any(result[field] for field in ('native', 'rules', 'soak', 'resupply')))
        self.assertEqual(result['python_groups'], ['global'])

    def test_real_cover_plan_selects_five_browser_cases_and_ten_viewports(self):
        for path in ('game/loading-cover.js', 'game/loading-cover.css', 'game/audio.js'):
            self.repo.write(path, 'cover change\n')
        self.repo.save()
        plan = self.repo.plan()
        target = self.repo.path / 'cover-plan.json'
        target.write_text(json.dumps(plan))
        output = subprocess.check_output(['node', str(ROOT / 'tools/browser-tests/scope.cjs'),
                                          '--plan', str(target)], cwd=ROOT, text=True)
        selection = json.loads(output)
        self.assertEqual(selection['groups'], ['boot', 'audio', 'cloud'])
        self.assertEqual({row['id'] for row in selection['cases']},
                         {'title-cover', 'recovery-title', 'dialogs-save', 'boot-retry', 'first-session-guide'})
        self.assertEqual(len(selection['cases']) * 2, 10)

    def test_registered_event_replacement_selects_asset_checks_and_event_browser_cases(self):
        path = 'game/assets/event-scenes/drought.webp'
        self.repo.write('game/serve.py', "EVENT_SCENE_IDS = ('drought',)\n")
        self.repo.write(path, 'old image')
        self.repo.base = self.repo.save('Registered backdrop baseline')
        self.changed(path, 'new image')
        plan = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(plan['mode'], 'scoped', plan['reasons'])
        self.assertEqual(plan['groups'], ['boot', 'cloud', 'event-scenes'])
        self.assertEqual(plan['python_groups'], ['global', 'event-scenes'])
        self.assertTrue(plan['web'] and plan['publish'])
        self.assertFalse(any(plan[field] for field in ('native', 'rules', 'soak', 'resupply')))
        target = self.repo.path / 'event-plan.json'
        target.write_text(json.dumps(plan))
        output = subprocess.check_output(['node', str(ROOT / 'tools/browser-tests/scope.cjs'),
                                          '--plan', str(target)], cwd=ROOT, text=True)
        selected = {row['id'] for row in json.loads(output)['cases']}
        self.assertTrue({'drought','event-backdrop-decoding','dong-zhuo-relocation','liu-bei-three-visits'} <= selected)
        self.assertFalse({'opening-catalog-first','opening-catalog-second','soldier-orders'} & selected)
        self.changed('source/remake/events.py', 'rules change')
        self.assertTrue(self.repo.plan()['full'])

    def test_event_inventory_and_unregistered_replacements_require_full_checks(self):
        path = 'game/assets/event-scenes/drought.webp'
        unknown = 'game/assets/event-scenes/unlisted.webp'
        self.repo.write('game/serve.py', "EVENT_SCENE_IDS = ('drought',)\n")
        self.repo.write(path, 'old image')
        self.repo.write(unknown, 'existing but unregistered')
        self.repo.base = self.repo.save('Backdrop baseline')
        for kind in ('unregistered', 'addition', 'deletion', 'symlink'):
            with self.subTest(kind=kind):
                self.repo.git('reset', '--hard', self.repo.base)
                if kind=='unregistered':
                    self.repo.write(unknown, 'replacement')
                elif kind=='addition':
                    self.repo.write('game/assets/event-scenes/flood.webp', 'new image')
                else:
                    (self.repo.path / path).unlink()
                    if kind=='symlink':
                        (self.repo.path / path).symlink_to('unlisted.webp')
                self.repo.save()
                self.assertTrue(self.repo.plan()['full'])

    def test_scenario_source_and_generated_fingerprints_do_not_widen_gameplay_scope(self):
        path = 'game/config/campaigns/scenarios/194-06.json'
        source = self.repo.read(path)
        source['overrides']['set']['title'] = 'Reviewed194'
        self.repo.write(path, source)
        geometry = self.repo.read('game/config/route-geometry.json')
        geometry['sources'][path] = self.repo.sha(path)
        self.repo.write('game/config/route-geometry.json', geometry)
        for date in ('184-02', '194-06', '217-07'):
            path = 'game/data/campaigns/' + date + '.json'
            data = self.repo.read(path)
            data['travel_rules']['geometry_sha256'] = '1' * 64
            if date == '194-06':
                data['title'] = 'Reviewed194'
            self.repo.write(path, data)
        self.repo.save()
        result = self.repo.plan()
        self.assertFalse(result['full'], result['reasons'])
        self.assertEqual(result['scenario_ids'], ['mainland194-06'])
        self.assertTrue(result['native'])
        self.assertFalse(result['rules'])
        self.assertFalse(result['soak'])
        self.assertIn('scenarios', result['groups'])
        self.assertEqual(result['python_groups'], ['global', 'scenarios', 'compat'])

    def test_unexplained_generated_gameplay_or_route_changes_fail_closed(self):
        path = 'game/data/campaigns/194-06.json'
        data = self.repo.read(path)
        data['initial_owners']['city'] = 'lubu'
        self.changed(path, data)
        self.assertTrue(self.repo.plan()['full'])

    def test_actual_route_changes_require_the_complete_matrix(self):
        geometry = self.repo.read('game/config/route-geometry.json')
        geometry['routes'] = [2]
        self.changed('game/config/route-geometry.json', geometry)
        result = self.repo.plan()
        self.assertTrue(all(result[key] for key in ('full', 'native', 'rules', 'soak', 'resupply')))

    def test_scenario_filename_does_not_hide_shared_rule_overrides(self):
        path = 'game/config/campaigns/scenarios/194-06.json'
        source = self.repo.read(path)
        source['overrides']['update'] = {'travel_rules': {'set': {'speed': 999}}}
        self.changed(path, source)
        result = self.repo.plan()
        self.assertTrue(result['full'])
        self.assertTrue(result['rules'])

    def test_route_fingerprint_optimization_requires_exact_changed_source_bytes(self):
        path = 'game/config/campaigns/scenarios/194-06.json'
        source = self.repo.read(path)
        source['overrides']['set']['title'] = 'New title'
        self.repo.write(path, source)
        geometry = self.repo.read('game/config/route-geometry.json')
        geometry['sources'][path] = 'f' * 64
        self.changed('game/config/route-geometry.json', geometry)
        self.assertTrue(self.repo.plan()['full'])

    def test_route_fingerprint_optimization_cannot_remove_source_coverage(self):
        path = 'game/config/campaigns/scenarios/194-06.json'
        source = self.repo.read(path)
        source['overrides']['set']['title'] = 'New title'
        self.repo.write(path, source)
        geometry = self.repo.read('game/config/route-geometry.json')
        del geometry['sources'][path]
        self.changed('game/config/route-geometry.json', geometry)
        self.assertTrue(self.repo.plan()['full'])

    def test_malformed_derived_json_objects_fail_closed_with_a_valid_plan(self):
        self.changed('game/data/campaigns/index.json', [])
        result = self.repo.plan()
        self.assertEqual(result['schema'], 'tk2-test-plan-v1')
        self.assertTrue(result['full'])
        self.assertEqual(result['scenario_ids'], [])
        self.assertEqual(result['python_groups'], ['all'])

    def test_history_decision_rows_select_their_ids_without_replaying_all_rules(self):
        path = 'game/config/references/scenario-history-review.json'
        ledger = dict(schema='tk2-scenario-history-review-v1', revision='old',
                      fictional_excluded=[], scenarios=[dict(id='mainland194-06', notes=[])])
        self.repo.write(path, ledger)
        self.repo.base = self.repo.save('Published historical ledger')
        ledger['scenarios'][0]['notes'] = ['Reviewed']
        self.changed(path, ledger)
        result = self.repo.plan()
        self.assertFalse(result['full'])
        self.assertEqual(result['scenario_ids'], ['mainland194-06'])
        self.assertFalse(result['rules'])
        ledger['scenarios'][0]['id'] = 'unindexed'
        self.changed(path, ledger)
        self.assertTrue(self.repo.plan()['full'])

    def test_shared_unknown_and_selector_changes_always_select_full(self):
        for path in ('game/config/campaigns/people.json', 'game/config/campaigns/shared.json',
                     'source/remake/campaign.py', 'crates/march-core/src/lib.rs',
                     'tools/ci/plan.py', '.github/workflows/remake.yml', 'unexpected.txt'):
            self.repo.write(path, 'shared\n')
        self.repo.save()
        result = self.repo.plan()
        self.assertEqual(result['groups'], list(PLAN.GROUPS))
        self.assertTrue(all(result[field] for field in ('full', 'web', 'native', 'rules', 'soak', 'resupply')))
        self.assertEqual(result['scenario_ids'], [])

    def test_global_ui_has_all_browser_groups_without_full_rule_matrix(self):
        self.changed('game/app.js')
        result = self.repo.plan()
        self.assertEqual(result['groups'], list(PLAN.GROUPS))
        self.assertFalse(any(result[field] for field in ('full', 'native', 'rules', 'soak')))
        self.assertEqual(result['scenario_ids'], ['mainland184-02', 'mainland194-06', 'mainland217-07'])
        self.assertTrue(result['resupply'])
        self.assertEqual(result['python_groups'], ['global', 'event-scenes'])

    def test_logistics_ui_selects_resupply_without_native_rule_replay(self):
        self.changed('game/domestic.js')
        result = self.repo.plan()
        self.assertIn('logistics', result['groups'])
        self.assertTrue(result['resupply'])
        self.assertFalse(result['native'])

    def test_battlefield_pixels_evidence_and_loader_select_battle_and_map_only(self):
        for path in ('game/assets/battlefields/original-29.png',
                     'tools/battlefields/evidence/city05.png', 'game/battlefields.js'):
            with self.subTest(path=path):
                head = self.changed(path, 'display-only battlefield input\n')
                result = self.repo.plan()
                self.assertEqual(result['mode'], 'scoped', result['reasons'])
                self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'battle', 'map'})
                self.assertTrue(result['web'])
                self.assertEqual(result['python_groups'], ['global'])
                self.assertFalse(any(result[field] for field in
                                     ('full', 'native', 'rules', 'soak', 'resupply')))
                # Do not let a previous path accidentally supply the scope for
                # the next one: each case has its own exact published baseline.
                self.repo.base = head

    def test_map_disaster_projection_selects_route_recovery_and_save_checks(self):
        self.changed('game/map-disasters.js')
        result = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(result['mode'], 'scoped', result['reasons'])
        self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'map', 'economy', 'logistics', 'save'})
        self.assertTrue(result['resupply'])

    def test_campaign_map_artwork_selects_map_without_full_rules(self):
        for path in ('game/assets/map.png', 'game/assets/map-basin.png', 'game/assets/map-campaign.png',
                     'game/assets/map-clean.png', 'game/assets/map-road-centers.png',
                     'game/assets/map-western-range.png', 'game/config/terrain-art.json',
                     'game/map-source/approved-western-range-art.png',
                     'game/map-source/road-centers-render.json', 'game/map-source/terrain-art-render.json'):
            with self.subTest(path=path):
                head = self.changed(path)
                result = self.repo.plan(event_name='push', ref='refs/heads/main')
                self.assertEqual(result['mode'], 'scoped', result['reasons'])
                self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'map'})
                self.assertEqual(result['python_groups'], ['global'])
                self.assertTrue(result['web'] and result['publish'])
                self.assertFalse(any(result[field] for field in ('native', 'rules', 'soak', 'resupply')))
                self.repo.base = head

    def map_source_fixture(self):
        names = ('map.png', 'map-basin.png', 'map-campaign.png', 'map-clean.png',
                 'map-navigation.png', 'map-road-centers.png')
        for name in names:
            self.repo.write('game/assets/' + name, name + '\n')
        pins = {name: self.repo.sha('game/assets/' + name) for name in names}
        source = dict(schema='tk2-map-source-v1', approved_asset_sha256=pins,
                      anchors=dict(map_sha256=pins['map.png'], positions={'city': [1, 2]}),
                      presentation=dict(background_sha256=pins['map-basin.png'],
                                        campaign_background_sha256=pins['map-campaign.png']))
        self.repo.write(PLAN.MAP_SOURCE, source)
        geometry = self.repo.read('game/config/route-geometry.json')
        geometry['sources'][PLAN.MAP_SOURCE] = self.repo.sha(PLAN.MAP_SOURCE)
        self.repo.write('game/config/route-geometry.json', geometry)
        self.repo.base = self.repo.save('Approved map sources and route fingerprint')
        return source, geometry

    def test_map_repaint_with_exact_pin_and_route_fingerprints_stays_scoped(self):
        source, geometry = self.map_source_fixture()
        for name in ('map-basin.png', 'map-road-centers.png'):
            path = 'game/assets/' + name
            self.repo.write(path, 'Updated visual pixels\n')
            source['approved_asset_sha256'][name] = self.repo.sha(path)
        source['presentation']['background_sha256'] = source['approved_asset_sha256']['map-basin.png']
        self.repo.write(PLAN.MAP_SOURCE, source)
        geometry['sources'][PLAN.MAP_SOURCE] = self.repo.sha(PLAN.MAP_SOURCE)
        self.repo.write('game/config/route-geometry.json', geometry)
        catalog_path = 'game/data/campaigns/217-07.json'
        catalog = self.repo.read(catalog_path)
        catalog['travel_rules']['geometry_sha256'] = self.repo.sha('game/config/route-geometry.json')
        head = self.changed(catalog_path, catalog)
        result = self.repo.plan(head)
        self.assertEqual(result['mode'], 'scoped', result['reasons'])
        self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'map', 'scenarios'})
        self.assertEqual(result['python_groups'], ['global', 'scenarios', 'compat'])
        self.assertTrue(result['native'])
        self.assertFalse(result['rules'] or result['soak'])
        self.assertIn('Route source fingerprints only; retain global artifact and save compatibility checks',
                      result['reasons'])

        # A real route change or coordinate edit cannot ride the same repaint.
        geometry['routes'].append(2)
        self.changed('game/config/route-geometry.json', geometry)
        self.assertTrue(self.repo.plan()['full'])
        self.repo.git('reset', '--hard', head)
        source['anchors']['positions']['city'] = [3, 4]
        self.changed(PLAN.MAP_SOURCE, source)
        self.assertTrue(self.repo.plan()['full'])

    def test_stale_map_artwork_pin_and_unknown_or_authoritative_assets_keep_full_checks(self):
        source, _ = self.map_source_fixture()
        self.repo.write('game/assets/map-road-centers.png', 'Repaint\n')
        source['approved_asset_sha256']['map-road-centers.png'] = '0' * 64
        self.changed(PLAN.MAP_SOURCE, source)
        result = self.repo.plan()
        self.assertTrue(result['full'])
        self.assertTrue(any('Map bitmap fingerprint differs from changed pixels' in reason
                            for reason in result['reasons']))

        for path in ('game/assets/map-navigation.png', 'game/assets/city-positions.json',
                     'game/map-source/hydrology-ground.png', 'game/assets/map-unknown.png',
                     'game/map-source/unknown.png', 'source/remake/campaign.py'):
            with self.subTest(path=path):
                self.repo.git('reset', '--hard', self.repo.base)
                self.repo.write('game/assets/map-western-range.png', 'Repaint\n')
                self.changed(path)
                result = self.repo.plan()
                self.assertTrue(all(result[field] for field in ('full', 'native', 'rules', 'soak')),
                                result['reasons'])

    def test_white_portraits_keep_specialized_checks_without_campaign_replays(self):
        for path in ('game/assets/portraits/index.json',
                     'game/assets/portraits/white/san14-candidate-0898.png',
                     'game/config/portrait-white.json',
                     'tools/portraits/white-individual-redraws.json',
                     'art/portraits/hd-samples/zhuge-liang-preserved-v6/portrait-128x160.png',
                     'docs/portrait-enhancement.md'):
            self.repo.write(path, 'portrait update\n')
        self.repo.save()
        result = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(result['mode'], 'scoped', result['reasons'])
        self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'portraits'})
        self.assertEqual(result['python_groups'], ['global', 'portraits'])
        self.assertEqual(result['scenario_ids'], [])
        self.assertTrue(result['publish'])
        self.assertFalse(any(result[key] for key in ('native', 'rules', 'soak', 'resupply')))

    def test_portrait_studies_alone_do_not_publish_and_shared_inputs_remain_full(self):
        self.changed('art/portraits/hd-samples/zhuge-liang-v1/prompt.txt')
        result = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(result['mode'], 'scoped')
        self.assertIn('portraits', result['groups'])
        self.assertFalse(result['publish'])
        for path in ('source/remake/campaign.py', 'game/config/portrait-new.json',
                     'game/build_portrait_manifest.py',
                     'art/portraits/hd-samples/zhuge-liang-preserved-v6/new-tool.cjs',
                     'art/portraits/hd-samples/zhuge-liang-preserved-v8/portrait-128x160.png'):
            with self.subTest(path=path):
                self.repo.git('reset', '--hard', self.repo.base)
                self.repo.write('game/assets/portraits/white/san14-candidate-0898.png', 'portrait\n')
                self.changed(path)
                result = self.repo.plan()
                self.assertTrue(all(result[key] for key in ('full', 'native', 'rules', 'soak')),
                                result['reasons'])

    def test_portraits_do_not_displace_mixed_scenario_checks(self):
        self.repo.write('game/config/portrait-white.json', '{}\n')
        path = 'game/config/campaigns/scenarios/194-06.json'
        scenario = self.repo.read(path)
        scenario['overrides']['set']['title'] = 'New reviewed title'
        self.changed(path, scenario)
        result = self.repo.plan()
        self.assertEqual(result['mode'], 'scoped', result['reasons'])
        self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'scenarios', 'people', 'portraits'})
        self.assertEqual(result['python_groups'], ['global', 'scenarios', 'compat', 'portraits'])
        self.assertEqual(result['scenario_ids'], ['mainland194-06'])
        self.assertTrue(result['native'])

    def assert_soldier_action_scope(self, result, *, publish=False):
        self.assertEqual(result['mode'], 'scoped', result['reasons'])
        self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'battle'})
        self.assertEqual(result['python_groups'], ['global'])
        self.assertEqual(result['scenario_ids'], [])
        self.assertTrue(result['web'])
        self.assertFalse(any(result[field] for field in
                             ('full', 'docs_only', 'native', 'rules', 'soak', 'resupply')))
        self.assertEqual(result['publish'], publish)

    def test_duel_art_sources_configuration_and_regressions_keep_related_checks(self):
        for path in ('game/config/duel-appearances.json',
                     'tools/battle-enhancement/build.cjs',
                     'art/battle-enhancement-v1/studies/sword.png',
                     'art/battle-enhancement-v2/prompts/bow.txt',
                     'art/battle-enhancement-v2/generation.json',
                     'tests/test_remake_battle_enhancement.cjs',
                     'tests/test_remake_battle_scene.cjs',
                     'tests/test_remake_duel_appearance.cjs',
                     'tests/test_remake_battle_enhanced_static.py'):
            with self.subTest(path=path):
                head = self.changed(path, 'duel presentation-only input\n')
                result = self.repo.plan(event_name='push', ref='refs/heads/main')
                self.assertEqual(result['mode'], 'scoped', result['reasons'])
                self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'battle', 'people'})
                self.assertEqual(result['python_groups'], ['global'])
                self.assertFalse(any(result[field] for field in
                                     ('full', 'native', 'rules', 'soak', 'resupply')))
                self.assertTrue(result['web'])
                self.assertEqual(result['publish'], not path.startswith('art/'))
                self.repo.base = head

    def test_duel_source_allowlist_does_not_hide_unknown_generation_or_weapon_inputs(self):
        for path in ('art/battle-enhancement-v3/studies/sword.png',
                     'art/battle-enhancement-v2/prompts/unregistered-weapon.txt',
                     'art/battle-enhancement-v1/studies/bow.png',
                     'art/battle-enhancement-v2/studies/sword.txt',
                     'tools/battle-enhancement/new-tool.cjs',
                     'game/config/duel-rules.json'):
            with self.subTest(path=path):
                head = self.changed(path)
                self.assertTrue(self.repo.plan()['full'])
                self.repo.base = head

    def test_duel_builder_readme_is_documentation(self):
        self.changed('tools/battle-enhancement/README.md', 'Packing instructions\n')
        result = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(result['mode'], 'docs')
        self.assertFalse(result['web'])

    def test_offline_balance_harness_only_keeps_global_smoke_without_publication(self):
        for path in ('tools/campaign-balance/run.py', 'tests/test_remake_campaign_balance.py'):
            head = self.changed(path, 'bounded observer helper\n')
            result = self.repo.plan(event_name='push', ref='refs/heads/main')
            self.assertEqual(result['mode'], 'scoped', result['reasons'])
            self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS)
            self.assertEqual(result['python_groups'], ['global'])
            self.assertFalse(any(result[field] for field in ('full', 'native', 'rules', 'soak', 'resupply', 'publish')))
            self.repo.base = head
        self.changed('tools/campaign-balance/unknown_runner.py')
        self.assertTrue(self.repo.plan()['full'])

    def test_natural_checkpoint_helper_requires_native_compatibility_without_long_replays(self):
        for path in ('tools/campaign-checkpoints/run.py', 'tools/campaign-checkpoints/replay_saved.py',
                     'tools/campaign-checkpoints/parallel_saved.py', 'tests/test_remake_natural_checkpoints.py'):
            head = self.changed(path, 'bounded checkpoint helper\n')
            result = self.repo.plan(event_name='push', ref='refs/heads/main')
            self.assertEqual(result['mode'], 'scoped', result['reasons'])
            self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS)
            self.assertEqual(result['python_groups'], ['global', 'scenarios', 'compat'])
            self.assertEqual(result['scenario_ids'], ['mainland217-07'])
            self.assertTrue(result['native'])
            self.assertFalse(any(result[field] for field in ('full', 'rules', 'soak', 'resupply', 'publish')))
            self.repo.base = head
        self.changed('tools/campaign-checkpoints/run.py', 'updated checkpoint helper\n')
        self.changed('game/loading-cover.js', 'changed runtime cover\n')
        mixed = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(mixed['python_groups'], ['global', 'scenarios', 'compat'])
        self.assertEqual(mixed['scenario_ids'], ['mainland217-07'])
        self.assertIn('audio', mixed['groups'])
        self.assertTrue(mixed['native'])
        self.assertTrue(mixed['publish'], 'A mixed runtime edit retains its deployment gate')
        self.changed('tools/campaign-checkpoints/unknown_runner.py')
        self.assertTrue(self.repo.plan()['full'])

    def test_natural_checkpoint_helper_can_request_complete_verification_without_publication(self):
        self.changed('tools/campaign-checkpoints/run.py', 'stratified checkpoint observer\n')
        result = self.repo.plan(event_name='workflow_dispatch', ref='refs/heads/codex/candidate', force_full=True)
        self.assertEqual(result['mode'],'full')
        self.assertEqual(result['python_groups'],['all'])
        self.assertEqual(set(result['groups']),set(PLAN.GROUPS))
        self.assertTrue(all(result[field] for field in ('full','native','rules','soak','resupply','web')))
        self.assertFalse(result['publish'])

    def test_battle_view_and_tutorial_are_explicit_browser_modules(self):
        head = self.changed('game/battle-view.js')
        result = self.repo.plan()
        self.assertEqual(result['mode'], 'scoped')
        self.assertEqual(set(result['groups']), PLAN.BASE_GROUPS | {'battle', 'audio'})
        self.repo.base = head
        self.changed('game/tutorial.js')
        result = self.repo.plan()
        self.assertEqual(result['groups'], list(PLAN.GROUPS))
        self.assertFalse(result['full'])

    def assert_full_scope(self, result, *, publish=False):
        self.assertEqual(result['mode'], 'full', result['reasons'])
        self.assertEqual(result['groups'], list(PLAN.GROUPS))
        self.assertEqual(result['python_groups'], ['all'])
        self.assertEqual(result['scenario_ids'], [])
        self.assertTrue(all(result[field] for field in
                            ('full', 'web', 'native', 'rules', 'soak', 'resupply')))
        self.assertEqual(result['publish'], publish)

    def test_soldier_action_sources_keep_battle_and_global_checks_without_publishing(self):
        for path in ('art/soldier-combat-actions-v1/prompts/infantry.txt',
                     'art/soldier-combat-actions-v1/prompts/infantry-v2.txt',
                     'art/soldier-combat-actions-v1/references/archer-native-gray.png',
                     'art/soldier-combat-actions-v1/studies/general.png',
                     'art/soldier-combat-actions-v1/studies/0-safe_name-v2.png'):
            with self.subTest(path=path):
                head = self.changed(path, 'soldier animation source\n')
                result = self.repo.plan(event_name='push', ref='refs/heads/main')
                self.assertEqual(result['changed_files'], [path])
                # Active media sources still run the canonical artifact build
                # and real battle UI checks instead of becoming docs-only.
                self.assert_soldier_action_scope(result)
                self.repo.base = head

    def test_all_twelve_soldier_action_outputs_use_battle_scope_and_publish(self):
        outputs = ['index.json', 'provenance.json'] + [
            action + '-' + side + '.png'
            for action in ('infantry-melee', 'archer-melee', 'archer-ranged',
                           'cavalry-melee', 'general-melee')
            for side in ('friendly', 'enemy')]
        for name in outputs:
            path = 'game/assets/soldier-combat-actions-v1/' + name
            with self.subTest(path=path):
                head = self.changed(path, 'published soldier animation\n')
                result = self.repo.plan(event_name='push', ref='refs/heads/main')
                self.assertEqual(result['changed_files'], [path])
                self.assert_soldier_action_scope(result, publish=True)
                self.repo.base = head

    def test_soldier_action_builder_is_scoped_and_its_exact_readme_is_documentation(self):
        self.changed('tools/soldier-combat-actions/README.md', 'Animation build instructions\n')
        docs = self.repo.plan(event_name='push', ref='refs/heads/main')
        self.assertEqual(docs['mode'], 'docs')
        self.assertFalse(docs['web'])
        self.assertFalse(docs['publish'])
        self.repo.base = self.repo.git('rev-parse', 'HEAD')
        self.changed('tools/soldier-combat-actions/build.cjs', 'generator change\n')
        self.assert_soldier_action_scope(
            self.repo.plan(event_name='push', ref='refs/heads/main'), publish=True)

    def test_soldier_action_source_mixed_with_markdown_keeps_checks_without_publishing(self):
        for path in ('art/soldier-combat-actions-v1/prompts/cavalry.txt',
                     'art/soldier-combat-actions-v1/references/cavalry-native-gray.png',
                     'art/soldier-combat-actions-v1/studies/cavalry.png',
                     'README.zh-TW.md', 'docs/animation/review.md',
                     'tools/soldier-combat-actions/README.md'):
            self.repo.write(path, 'source and reviewed documentation\n')
        self.repo.save()
        self.assert_soldier_action_scope(
            self.repo.plan(event_name='push', ref='refs/heads/main'))

    def test_soldier_action_source_mixed_with_runtime_output_publishes(self):
        for path in ('art/soldier-combat-actions-v1/studies/infantry-v2.png',
                     'game/assets/soldier-combat-actions-v1/infantry-melee-friendly.png',
                     'docs/animation/review.md'):
            self.repo.write(path, 'reviewed source and runtime animation\n')
        self.repo.save()
        self.assert_soldier_action_scope(
            self.repo.plan(event_name='push', ref='refs/heads/main'), publish=True)

    def test_soldier_action_sources_cannot_hide_shared_rules_or_ci_policy_changes(self):
        source = 'art/soldier-combat-actions-v1/prompts/infantry.txt'
        for path in ('source/remake/session.py', 'game/config/campaigns/shared.json',
                     'tools/ci/plan.py', '.github/workflows/remake.yml',
                     'tests/test_remake_ci_scope.py', 'tests/test_remake_browser_scope.cjs'):
            with self.subTest(path=path):
                self.repo.write(source, 'media change mixed with ' + path + '\n')
                head = self.changed(path, 'shared rules or verification policy\n')
                result = self.repo.plan(event_name='push', ref='refs/heads/main')
                self.assertEqual(set(result['changed_files']), {source, path})
                self.assert_full_scope(result, publish=True)
                self.repo.base = head

    def test_soldier_action_allowlists_fail_closed_for_unknown_paths(self):
        unknown = (
            'art/soldier-combat-actions-v1/prompts/infantry.png',
            'art/soldier-combat-actions-v1/references/infantry.txt',
            'art/soldier-combat-actions-v1/studies/infantry.webp',
            'art/soldier-combat-actions-v1/studies/Infantry.png',
            'art/soldier-combat-actions-v1/studies/_infantry.png',
            'art/soldier-combat-actions-v1/studies/.infantry.png',
            'art/soldier-combat-actions-v1/studies/infantry.v2.png',
            'art/soldier-combat-actions-v1/studies/infantry name.png',
            'art/soldier-combat-actions-v1/studies/步兵.png',
            'art/soldier-combat-actions-v1/studies/nested/infantry.png',
            'art/soldier-combat-actions-v1/exports/infantry.png',
            'art/soldier-combat-actions-v1/README.md',
            'art/soldier-combat-actions-v2/studies/infantry.png',
            'art/soldier-combat-actions-v10/studies/infantry.png',
            'game/assets/soldier-combat-actions-v1/infantry-melee-neutral.png',
            'game/assets/soldier-combat-actions-v1/general-ranged-friendly.png',
            'game/assets/soldier-combat-actions-v1/infantry-melee-friendly.webp',
            'game/assets/soldier-combat-actions-v1/Infantry-melee-friendly.png',
            'game/assets/soldier-combat-actions-v1/extra.json',
            'game/assets/soldier-combat-actions-v1/README.md',
            'game/assets/soldier-combat-actions-v1/nested/index.json',
            'game/assets/soldier-combat-actions-v2/index.json',
            'game/assets/soldier-combat-actions-v10/index.json',
            'tools/soldier-combat-actions/build.js',
            'tools/soldier-combat-actions/check.cjs',
            'tools/soldier-combat-actions/readme.md',
            'tools/soldier-combat-actions/nested/README.md',
            'tools/soldier-combat-actions-v1/build.cjs',
        )
        for path in unknown:
            with self.subTest(path=path):
                head = self.changed(path, 'unregistered animation input\n')
                self.assert_full_scope(self.repo.plan(event_name='push', ref='refs/heads/main'),
                                       publish=True)
                self.repo.base = head

    def test_deleted_known_soldier_action_inputs_and_outputs_keep_their_scopes(self):
        for path, publish in (
                ('art/soldier-combat-actions-v1/prompts/infantry.txt', False),
                ('art/soldier-combat-actions-v1/references/infantry-native-gray.png', False),
                ('art/soldier-combat-actions-v1/studies/infantry.png', False),
                ('game/assets/soldier-combat-actions-v1/index.json', True),
                ('game/assets/soldier-combat-actions-v1/infantry-melee-friendly.png', True),
                ('tools/soldier-combat-actions/build.cjs', True)):
            with self.subTest(path=path):
                self.repo.write(path, 'tracked animation input\n')
                self.repo.base = self.repo.save('Published animation fixture')
                (self.repo.path / path).unlink()
                head = self.repo.save('Delete animation input')
                result = self.repo.plan(event_name='push', ref='refs/heads/main')
                self.assertEqual(result['changed_files'], [path])
                # This tests path planning. The retained canonical build is
                # responsible for rejecting any resulting broken artifact.
                self.assert_soldier_action_scope(result, publish=publish)
                self.repo.base = head

    def test_soldier_action_renames_classify_both_endpoints(self):
        pairs = (
            ('art/soldier-combat-actions-v1/studies/infantry.png',
             'art/soldier-combat-actions-v1/studies/infantry-v2.png', False, False),
            ('game/assets/soldier-combat-actions-v1/archer-melee-friendly.png',
             'game/assets/soldier-combat-actions-v1/archer-melee-enemy.png', False, True),
            ('art/soldier-combat-actions-v1/prompts/general.txt',
             'art/soldier-combat-actions-v1/prompts/general.json', True, True),
            ('art/soldier-combat-actions-v1/studies/cavalry.webp',
             'art/soldier-combat-actions-v1/studies/cavalry.png', True, True),
            ('game/assets/soldier-combat-actions-v1/general-melee-friendly.png',
             'game/assets/soldier-combat-actions-v2/general-melee-friendly.png', True, True),
        )
        for old, new, full, publish in pairs:
            with self.subTest(old=old, new=new):
                self.repo.write(old, 'unchanged bytes for rename detection\n')
                self.repo.base = self.repo.save('Published rename source')
                target = self.repo.path / new
                target.parent.mkdir(parents=True, exist_ok=True)
                (self.repo.path / old).rename(target)
                head = self.repo.save('Rename animation input')
                self.assertEqual(PLAN.changes(self.repo.path, self.repo.base, head),
                                 [('R100', [old, new])])
                result = self.repo.plan(event_name='push', ref='refs/heads/main')
                self.assertEqual(set(result['changed_files']), {old, new})
                if full:
                    self.assert_full_scope(result, publish=publish)
                else:
                    self.assert_soldier_action_scope(result, publish=publish)
                self.repo.base = head

    def test_soldier_action_sources_do_not_override_forced_or_scheduled_full_checks(self):
        self.changed('art/soldier-combat-actions-v1/prompts/infantry.txt')
        self.assert_full_scope(self.repo.plan(event_name='workflow_dispatch', ref='refs/heads/main',
                                             force_full=True, publish=True), publish=True)
        self.assert_full_scope(self.repo.plan(event_name='schedule', ref='refs/heads/main'))

    def test_tactical_grid_bindings_generator_and_learning_tables_require_full_rules(self):
        for path in ('game/assets/battlefields/index.json',
                     'game/config/battlefield-city-bindings.json',
                     'tools/battlefields/build.py',
                     'game/config/references/original-battle-tactics-v1.json'):
            with self.subTest(path=path):
                head=self.changed(path,'authoritative tactical input\n')
                result=self.repo.plan()
                self.assertEqual(result['mode'],'full',result['reasons'])
                self.assertTrue(all(result[field] for field in ('full','native','rules','soak')))
                self.repo.base=head

    def test_battlefield_display_scope_cannot_hide_shared_combat_or_route_rule_changes(self):
        self.changed('game/config/battlefield-city-bindings.json', 'display-only binding\n')
        for path in ('source/remake/campaign.py', 'source/remake/session.py',
                     'game/config/campaigns/shared.json', 'crates/march-core/src/lib.rs'):
            with self.subTest(path=path):
                head = self.changed(path, 'shared game rule\n')
                result = self.repo.plan()
                self.assertEqual(result['groups'], list(PLAN.GROUPS))
                self.assertTrue(all(result[field] for field in
                                    ('full', 'web', 'native', 'rules', 'soak', 'resupply')))
                self.assertEqual(result['python_groups'], ['all'])
                self.repo.base = head

    def test_accumulated_undeployed_changes_use_deployed_base_not_push_before(self):
        first = self.changed('game/audio.js')
        head = self.changed('game/domestic.js')
        event = dict(ref='refs/heads/main', before=first)
        result = self.repo.plan(head, event_name='push', event=event)
        self.assertEqual(result['base'], self.repo.base)
        self.assertIn('audio', result['groups'])
        self.assertIn('logistics', result['groups'])
        self.assertTrue(result['publish'])

    def test_added_renamed_and_deleted_ids_keep_provenance_but_run_full_current_set(self):
        index = self.repo.read(PLAN.INDEX)
        old = index['scenarios'][1]
        (self.repo.path / 'game/config/campaigns' / old['file']).unlink()
        index['scenarios'][1] = dict(id='mainland195-06', year=195, month=6, file='scenarios/195-06.json')
        self.repo.write(PLAN.INDEX, index)
        self.repo.write('game/config/campaigns/scenarios/195-06.json', dict(
            schema='tk2-campaign-override-v1', id='mainland195-06', overrides={}))
        self.repo.save()
        result = self.repo.plan()
        self.assertTrue(result['full'])
        self.assertEqual(result['scenario_ids'], [])
        self.assertEqual(result['removed_scenario_ids'], ['mainland194-06'])
        self.assertTrue({'mainland194-06', 'mainland195-06'} <= set(result['affected_scenario_ids']))
        # A new unindexed file must not be silently treated as an unrelated JSON.
        self.changed('game/config/campaigns/scenarios/205-01.json', dict(id='mainland205-01'))
        self.assertTrue(self.repo.plan()['full'])

    def test_deleted_scenario_without_index_update_and_invalid_index_fail_closed(self):
        (self.repo.path / 'game/config/campaigns/scenarios/194-06.json').unlink()
        self.repo.save()
        self.assertTrue(self.repo.plan()['full'])
        self.changed(PLAN.INDEX, dict(schema='unknown', scenarios=[]))
        self.assertTrue(self.repo.plan()['full'])

    def test_missing_invalid_nonancestor_and_empty_baselines_never_use_head_parent(self):
        head = self.changed('game/audio.js')
        for base in (None, '0' * 40, head):
            result = PLAN.make_plan(self.repo.path, base, head)
            self.assertTrue(result['full'], (base, result))
            self.assertFalse(result['docs_only'])
        self.repo.git('checkout', '-q', '--orphan', 'unrelated')
        self.repo.write('other.txt', 'other\n')
        other = self.repo.save()
        self.assertTrue(PLAN.make_plan(self.repo.path, other, head)['full'])

    def test_pull_request_uses_merge_base_not_unrelated_main_tip_changes(self):
        self.repo.git('checkout', '-q', '-b', 'feature', self.repo.base)
        feature = self.changed('game/audio.js')
        self.repo.git('checkout', '-q', 'main')
        main = self.changed('game/domestic.js')
        result = PLAN.make_plan(self.repo.path, None, feature, event_name='pull_request',
                               event={'pull_request': {'base': {'sha': main}}})
        self.assertEqual(result['base'], self.repo.base)
        self.assertEqual(result['changed_files'], ['game/audio.js'])
        self.assertFalse(result['publish'])

    def test_scheduled_and_manual_full_publish_policies(self):
        self.changed('README.md', 'docs\n')
        for event, ref, full, publish, expected in (
                ('schedule', 'refs/heads/main', False, False, False),
                ('workflow_dispatch', 'refs/heads/main', True, True, True),
                ('workflow_dispatch', 'refs/heads/feature', True, True, False),
                ('workflow_dispatch', 'refs/heads/main', True, False, False),
                ('pull_request', 'refs/heads/main', True, True, False)):
            result = self.repo.plan(event_name=event, ref=ref, force_full=full, publish=publish)
            self.assertTrue(result['full'])
            self.assertEqual(result['publish'], expected)

    def test_cli_fetches_deployed_base_and_emits_only_json(self):
        self.changed('game/audio.js')
        self.changed('game/domestic.js')
        helper = SimpleNamespace(resolve_published_base=lambda *args, **kwargs: {'sha': self.repo.base})
        output = io.StringIO()
        with patch.dict(sys.modules, {'published_base': helper}), \
                patch.object(PLAN.Path, 'cwd', return_value=self.repo.path), redirect_stdout(output):
            self.assertEqual(PLAN.main(['--head', self.repo.git('rev-parse', 'HEAD'), '--event-name',
                                        'push', '--ref', 'refs/heads/main', '--repository', 'owner/repo']), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result['base'], self.repo.base)
        self.assertTrue({'audio', 'logistics'} <= set(result['groups']))

    def test_cli_missing_deployment_history_never_uses_event_before(self):
        head = self.changed('game/audio.js')
        def unavailable(*args, **kwargs):
            raise RuntimeError('No actual deployment')
        helper = SimpleNamespace(resolve_published_base=unavailable)
        output = io.StringIO()
        with patch.dict(sys.modules, {'published_base': helper}), \
                patch.object(PLAN.Path, 'cwd', return_value=self.repo.path), redirect_stdout(output):
            PLAN.main(['--head', head, '--event-name', 'push', '--ref',
                       'refs/heads/main', '--repository', 'owner/repo'])
        result = json.loads(output.getvalue())
        self.assertTrue(result['full'])
        self.assertIsNone(result['base'])
        self.assertIn('No actual deployment', result['reasons'])


class PublishedBaselineTests(unittest.TestCase):
    repository = 'owner/repo'

    def fixture(self, *, skipped_latest=False):
        sha = 'a' * 40
        newer = 'b' * 40
        deployments = [dict(id=2, environment='github-pages', sha=newer),
                       dict(id=1, environment='github-pages', sha=sha)]
        def api(endpoint):
            prefix = 'repos/owner/repo'
            if endpoint.startswith(prefix + '/deployments?'):
                return deployments
            for ident, head in ((1, sha), (2, newer)):
                if endpoint.startswith(f'{prefix}/deployments/{ident}/statuses?'):
                    return [dict(state='success', log_url=f'https://github.com/owner/repo/actions/runs/{ident}',
                                 created_at=f'2026-10-{20 + ident:02}T00:00:00Z')]
                if endpoint == f'{prefix}/actions/runs/{ident}':
                    return dict(head_sha=head, head_branch='main', event='workflow_run', status='completed',
                                path='.github/workflows/pages.yml', run_attempt=1,
                                head_repository={'full_name': self.repository}, conclusion='success')
                if endpoint.startswith(f'{prefix}/actions/runs/{ident}/attempts/1/jobs?'):
                    return {'jobs': [dict(id=ident * 10, name='deploy', status='completed',
                        conclusion='skipped' if skipped_latest and ident == 2 else 'success',
                        steps=[dict(name='Deploy verified artifact', conclusion='success')])]}
            raise AssertionError('Unexpected or mutating API: ' + endpoint)
        return api

    def test_green_workflow_with_skipped_deploy_is_not_the_published_baseline(self):
        result = PUBLISHED.resolve_published_base(self.repository, api=self.fixture(skipped_latest=True))
        self.assertEqual(result['sha'], 'a' * 40)
        self.assertEqual(result['job_id'], 10)

    def test_latest_actual_deployment_and_current_head_exclusion(self):
        self.assertEqual(PUBLISHED.resolve_published_base(self.repository, api=self.fixture())['sha'], 'b' * 40)
        result = PUBLISHED.resolve_published_base(self.repository, exclude_head='b' * 40, api=self.fixture())
        self.assertEqual(result['sha'], 'a' * 40)

    def test_fresh_artifact_retry_is_a_baseline_only_if_deploy_succeeds(self):
        original = self.fixture()
        for conclusion, expected in (('success', 'b'), ('failure', 'a')):
            def api(endpoint):
                value = original(endpoint)
                if '/runs/2/attempts/' in endpoint:
                    job = value['jobs'][0]
                    job['conclusion'] = conclusion
                    job['steps'] = [
                        dict(name='Deploy verified artifact', conclusion='failure'),
                        dict(name='Deploy fresh verified artifact', conclusion=conclusion),
                    ]
                return value
            with self.subTest(conclusion=conclusion):
                result = PUBLISHED.resolve_published_base(self.repository, api=api)
                self.assertEqual(result['sha'], expected * 40)

    def test_stops_after_first_trustworthy_active_deployment(self):
        original = self.fixture()
        calls = []
        def api(endpoint):
            calls.append(endpoint)
            return original(endpoint)
        result = PUBLISHED.resolve_published_base(self.repository, api=api)
        self.assertEqual(result['api_requests'], 4)
        self.assertEqual(len(calls), 4)
        self.assertFalse(any('/deployments/1/' in endpoint for endpoint in calls))

    def test_pending_new_deployment_preserves_active_previous_release(self):
        original = self.fixture()
        def api(endpoint):
            value = deepcopy(original(endpoint))
            if '/deployments/2/statuses?' in endpoint:
                value[0]['state'] = 'in_progress'
            return value
        result = PUBLISHED.resolve_published_base(self.repository, api=api)
        self.assertEqual(result['sha'], 'a' * 40)
        self.assertEqual(result['api_requests'], 5)

    def test_inactive_historical_success_is_not_an_active_baseline(self):
        original = self.fixture()
        def api(endpoint):
            value = deepcopy(original(endpoint))
            if '/statuses?' in endpoint:
                historical = deepcopy(value[0])
                value[0]['state'] = 'inactive'
                value.append(historical)
            return value
        with self.assertRaises(PUBLISHED.BaselineUnavailable):
            PUBLISHED.resolve_published_base(self.repository, api=api)

    def test_rollback_accepts_older_deployment_reactivated_with_latest_success(self):
        original = self.fixture()
        def api(endpoint):
            value = deepcopy(original(endpoint))
            if '/deployments/2/statuses?' in endpoint:
                value[0]['state'] = 'inactive'
            if '/deployments/1/statuses?' in endpoint:
                value[0]['created_at'] = '2026-10-25T12:00:00Z'
            return value
        result = PUBLISHED.resolve_published_base(self.repository, api=api)
        self.assertEqual(result['deployment_id'], 1)
        self.assertEqual(result['status_created_at'], '2026-10-25T12:00:00Z')

    def test_history_lookup_has_a_hard_read_budget(self):
        calls = []
        def api(endpoint):
            calls.append(endpoint)
            if '/deployments?' in endpoint:
                return [dict(id=i, environment='github-pages', sha='a' * 40) for i in range(1, 11)]
            return [dict(state='pending')]
        with self.assertRaisesRegex(PUBLISHED.BaselineUnavailable, 'exceeded24'):
            PUBLISHED.resolve_published_base(self.repository, api=api)
        self.assertEqual(len(calls), 24)

    def test_deployment_status_and_exact_deploy_step_must_both_succeed(self):
        original = self.fixture()
        for broken in ('status', 'step', 'repository'):
            def api(endpoint):
                value = deepcopy(original(endpoint))
                if broken == 'status' and '/deployments/2/statuses?' in endpoint:
                    value[0]['state'] = 'failure'
                if broken == 'step' and '/runs/2/attempts/' in endpoint:
                    value['jobs'][0]['steps'][0]['conclusion'] = 'skipped'
                if broken == 'repository' and endpoint.endswith('/runs/2'):
                    value['head_repository'] = None
                return value
            with self.subTest(broken=broken):
                result = PUBLISHED.resolve_published_base(self.repository, api=api)
                self.assertEqual(result['sha'], 'a' * 40)

    def test_missing_untrusted_or_inaccessible_baselines_fail_explicitly(self):
        with self.assertRaises(PUBLISHED.BaselineUnavailable):
            PUBLISHED.resolve_published_base(self.repository, api=lambda endpoint: [])
        with self.assertRaises(PUBLISHED.BaselineUnavailable):
            PUBLISHED.resolve_published_base('../repo', api=lambda endpoint: [])
        self.assertIsNone(PUBLISHED._run_id('https://evil.invalid/owner/repo/actions/runs/1', self.repository))
        with patch.object(PUBLISHED.subprocess, 'run', side_effect=OSError('denied')):
            with self.assertRaises(PUBLISHED.BaselineUnavailable):
                PUBLISHED.gh_api('repos/owner/repo/deployments')

    def test_gh_requests_are_get_only(self):
        with patch.object(PUBLISHED.subprocess, 'run', return_value=SimpleNamespace(stdout='[]')) as request:
            self.assertEqual(PUBLISHED.gh_api('repos/owner/repo/deployments'), [])
        self.assertEqual(request.call_args.args[0][:4], ['gh', 'api', '--method', 'GET'])


if __name__ == '__main__':
    unittest.main()
