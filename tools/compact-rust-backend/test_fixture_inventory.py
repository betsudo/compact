# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  	http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Source-role and consumer-origin controls; no compiler or Cargo execution."""
import copy
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile
import tomllib
import unittest
from unittest import mock

import fixture_inventory as inventory


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CurrentSourceRegistryTests(unittest.TestCase):
    def test_all_291_original_source_identities_and_bytes_stay_frozen(self):
        path = inventory.ROOT / 'tools/compact-rust-backend/tests/fixture-source-identities.94760.json'
        self.assertEqual(fingerprint(path),
                         'eb4a3f60b47a6dff5eae6e9ea0c6bdee7ad41361d9580f8c1c83a56ba9e714a7')
        originals = json.loads(path.read_text())['sources']
        rows = inventory.source_registry()
        self.assertEqual(len(originals), 291)
        self.assertEqual({row.source.relative_to(inventory.ROOT).as_posix(): row.source_sha256 for row in rows},
                         {row['source']: row['source_sha256'] for row in originals})
        for row in rows:
            self.assertEqual(fingerprint(row.source), row.source_sha256)

    def test_expression_extensions_preserve_every_accepted_ledger813_registration(self):
        directory = inventory.ROOT / 'tools/compact-rust-backend'
        baseline = json.loads((directory / 'fixture_registry.ledger-8.1.3.json').read_text())
        current = json.loads((directory / 'fixture_registry.json').read_text())
        registrations = {row.source.relative_to(inventory.ROOT).as_posix(): row
                         for row in inventory.source_registry()}
        for row in current['sources']:
            registration = registrations[row['source']]
            if registration.current_source is not None:
                self.assertEqual(row['current_source'],
                                 registration.current_source.relative_to(inventory.ROOT).as_posix())
                self.assertEqual(row['current_source_sha256'], fingerprint(registration.current_source))
                # Separate validated current metadata from the historical row.
                # Original source/path/hash values are never replaced.
                del row['current_source']
                del row['current_source_sha256']
        names = {'examples/rust_backend/constant_vector_projection.compact',
                 'examples/rust_backend/constant_valued_vector_indices.compact',
                 'examples/rust_backend/wide_zero_multiplication.compact',
                 'examples/rust_backend/map_size_expression.compact',
                 'examples/rust_backend/field_return_wrappers.compact',
                 'examples/rust_backend/tuple_return_wrappers.compact',
                 'examples/rust_backend/unit_mutation_initializers.compact',
                 'examples/rust_backend/third_party/did_functional_lifecycle/packages/contract/src/did.compact'}
        names.update(f'examples/rust_backend/direct_fold/{row["source"]}.compact'
                     for row in json.loads((directory / 'tests/direct_fold/sources.json').read_text()))
        # These intact original consumers are additive source owners, not
        # replacements for any accepted Ledger 8.1.3 registration.
        names.update({
            'tools/compact-rust-backend/fixtures/upstream-672/set-field-original/set_field.compact',
            'tools/compact-rust-backend/fixtures/upstream-672/set-field-exports/set_field.compact',
            'tools/compact-rust-backend/fixtures/upstream-672/list-field-original/list_field.compact',
            'tools/compact-rust-backend/fixtures/upstream-672/list-field-exports/list_field.compact',
            'tools/compact-rust-backend/fixtures/upstream-672/list-enum-original/list_enum.compact',
        })
        extension = [row for row in current['sources'] if row['source'] in names]
        self.assertEqual({row['source'] for row in extension}, names)
        self.assertEqual(len(extension), 34)
        current['sources'] = [row for row in current['sources'] if row not in extension]
        # Stateful arithmetic keeps the analyzed result maximum, and the
        # standard-library header shifts source-line metadata by ten lines.
        # Only complete current-source IR inputs were refreshed; their source,
        # consumers and historical registry stay put.
        refreshed = {
            'examples/rust_backend/effect_plan_wide_add.compact':
                '148ce2df4dc5ad0588f8e8c76281a46fb4edd8a7c3363023d9a1098b39436cb6',
            'examples/rust_backend/shielded_merge_oracle.compact':
                '89735970781d5173751ba5394fd88bd05ea53d6b3bbe407895b3ce9ff89ad243',
            'examples/rust_backend/shielded_receive_oracle.compact':
                '6e86c9934f31d6f0a0ee83136151c24a78ac4154583b90c53b333cc2a4220ee5',
            'examples/rust_backend/shielded_send_oracle.compact':
                '02de9b7cea15880cf6ef216fc3963bdd1b9763043b5e27320565808fe367b843',
            'examples/rust_backend/transient_receive_send_oracle.compact':
                '50628a2aff70d8157aa3675febb79e943f9a4cae6804103c89587b4e355c516b',
            'examples/rust_backend/zerocash_oracle.compact':
                '89f90014c7519de12208a3081e683b1829b005370ed21988a33382e55ded2e8d',
            'test-center/test-contracts/coracle.compact':
                '6af56bd824b7c9f97753b56a79e2dde501051f3c5aa074832079e0e403ae8630',
            'test-center/test-contracts/micro-dao.compact':
                '92d558c4967134901b3f3f1f742d36a47fb3c8e4b08c67b7f0309e6bd9917a8c',
        }
        # These wrappers expose their exact generated source to the v3 proof
        # admission check and carry the complete license header.
        refreshed_proof_wrappers = {
            'tests-rust-backend/field-observation-oracle/lib.rs':
                '328f4facdc1669b29d91d51aeff64d8d7def93fe6fa2bc67b22e3622adfb26ce',
            'tests-rust-backend/kernel-shielded-effects-oracle/lib.rs':
                '17d3ab2c3fca08c4a4409a76ddb35fb989663cc878422640decc47119bf3ad8a',
            'tests-rust-backend/shielded-receive-oracle/lib.rs':
                'fe141c7696554d7fc7ee0bb072b28eae86d88cfd7972655a521500aef28db65d',
            'tests-rust-backend/test-center-micro-dao/lib.rs':
                '561fec5d8db45fbd2f27320daf9f3b2163179482a5d9e4bd723f1329c10f856d',
        }
        self.assertEqual(
            fingerprint(directory / 'tests/micro-dao-source-pre-analyzed-bounds-schema20-ir.json'),
            '519e534e844b3cc4ee2f111f39e8634f199853aa9b888698cc2b58ef8f6c574b')
        originals = {row['source']: row for row in baseline['sources']}
        runtime_pins = tomllib.loads((inventory.ROOT / 'runtime-rs/Cargo.toml').read_text())['dependencies']
        migrated_manifest_inputs = set()
        migrated_proof_wrappers = set()
        current_libraries = {
            'examples/rust_backend/did_adoption/packages/contract/src/did.compact': (
                'tests-rust-backend/did-adoption/lib.rs',
                '4a2f3e9a0f022dcc10fe66822ec6acef45282a1dc1b65f66df829b2d5a45bc5a',
                'tests-rust-backend/did-adoption/current_generated.rs',
                '4a4631cd0855d80bc6f76f569a4acb307b78ac324692fbfd94479bc62e89a0fa'),
            'examples/rust_backend/vc_passport_adoption/src/digital-passport-credential.compact': (
                'tests-rust-backend/vc-passport-adoption/lib.rs',
                'aa87431e9778970a739221f88fbb83970412576e1a72819d7183613db2621009',
                'tests-rust-backend/vc-passport-adoption/current_generated.rs',
                '309e45c9569c0a198ff17ce9ba43d9c95a7c4d2e50fb5fc48c3fdfc6550dfd48'),
            'examples/rust_backend/did_digest_read_reducer/contract.compact': (
                'tests-rust-backend/did-digest-read-reducer/lib.rs',
                '5df9d759299caee60ce431ae3fc1f5a4825307e35a7787e52365270ce209f892',
                'tests-rust-backend/did-digest-read-reducer/current_generated.rs',
                '88aefe90da63c8ab85920a3948a3ed2be722b2ab40d6e6d871b3e266c0daf8a5'),
            'examples/rust_backend/jubjub_scalar_cell.compact': (
                'tests-rust-backend/jubjub-scalar-cell/lib.rs',
                '36ce4524978abbb04435a00b28a1a0ada8e3f0fce74239e235f7f504b3fd669c',
                'tests-rust-backend/jubjub-scalar-cell/current_generated.rs',
                '4f55e6b87f4bb801d43533a0b5e8e041aa78c071b378fbed737c178efb58e9aa'),
            'tools/compact-rust-backend/tests/map-composition/service_mutation.compact': (
                'tests-rust-backend/did-service-map-reducer/lib.rs',
                '25e45dad98301b127d4fa18dfbbaaf301ec2c65020327245d244b136c000f54a',
                'tests-rust-backend/did-service-map-reducer/current_generated.rs',
                'e970e69855dee2fbba9ffda6f9b4bd8a80985a04b7e207e321a76b79ef312dc1'),
            'tools/compact-rust-backend/tests/map-nested-product/nested-enum-wide.compact': (
                'tests-rust-backend/did-enum-map-reducer/lib.rs',
                '9378293f271a100274ccd33eb01bd55551d4d306db672d2a5f6aaccaeffe2c9c',
                'tests-rust-backend/did-enum-map-reducer/current_generated.rs',
                '049890267739abf891acd871fd2e04451cb35e747fd7589613eda98c9db3807d'),
            'tools/compact-rust-backend/tests/map-nested-product/nested-enum.compact': (
                'tests-rust-backend/did-nested-map-reducer/lib.rs',
                'b3e958f76a1a994a5a317dd0e42aa851247e670e02a357d03de329f8fe8b5287',
                'tests-rust-backend/did-nested-map-reducer/current_generated.rs',
                'ed7ebd52649514a12de87d44bd5e50b778eb147b95bb1fa3d8ad2aed3fd781ef'),
            'tools/compact-rust-backend/tests/map-point-composition/point_nested.compact': (
                'tests-rust-backend/did-point-map-reducer/lib.rs',
                '60386cfb2df4d64b77ae2907674b3cbe22dae857033ce71d61c5f343df49815b',
                'tests-rust-backend/did-point-map-reducer/current_generated.rs',
                'dfed779836d3949692fb326b3574706b71b41bcc0f5809b24d914d5d456b26cd'),
            'tools/compact-rust-backend/tests/point-composition/point_digest.compact': (
                'tests-rust-backend/did-point-digest-reducer/lib.rs',
                'cc38f0591388fb21b69813850cc5093c68686a4f2ecd3acdbc5f1b4f59d7384b',
                'tests-rust-backend/did-point-digest-reducer/current_generated.rs',
                '69e0ddb74842b3df28d28086d9de5f7de1e09c7eb50cd3b3addb36738a019c37'),
            'tools/compact-rust-backend/tests/point-composition/point_guard.compact': (
                'tests-rust-backend/did-point-guard-reducer/lib.rs',
                'cbaab1a50c9d07e38b35c7010e9c4b39ee8097da79ef99dc5733b61d4dc090a9',
                'tests-rust-backend/did-point-guard-reducer/current_generated.rs',
                '803ef64033abda98a9e424057997396421df492fdc111522cd4f42b5003c135e'),
            'tools/compact-rust-backend/tests/set-composition/opaque_digest.compact': (
                'tests-rust-backend/did-alias-digest-reducer/lib.rs',
                '14cfaa8dd77fa4e964d646b5f6c92b663a28eb0860eb2279830cfa9c453f3bde',
                'tests-rust-backend/did-alias-digest-reducer/current_generated.rs',
                '0845ed93d7d2767d9c28433db7012fbf0f6aaf1e4c4745f05825949fb5978432'),
            'tools/compact-rust-backend/tests/set-composition/pure_unit_guard.compact': (
                'tests-rust-backend/did-alias-guard-reducer/lib.rs',
                '11a5bcc2e36d39ad93d991c282f596176cf7b19907ffbf2e8522be6852501eff',
                'tests-rust-backend/did-alias-guard-reducer/current_generated.rs',
                '564d9c4b1ae23b1b78b55152ee70a1fb902fa51b337c713d4bcf25dae997eedf'),
            'tools/compact-rust-backend/tests/set-composition/set_string.compact': (
                'tests-rust-backend/did-alias-set-reducer/lib.rs',
                '62bf9fa7a582001a436c365c2d57ce2b7b9c70b09543f28b5f5e9ba2ac181dda',
                'tests-rust-backend/did-alias-set-reducer/current_generated.rs',
                '8d1d58df562e2ac33b00056c663edbfe5f2b597b79a5b9fb44321dfbe47a5ba6'),
        }
        # Current registration-only correction for the already-present source-aware
        # Merkle test-host relocation and byte-literal control. Published historical rows,
        # retained IR and GEN epoch identities remain exact historical inputs.
        merkle_build_input = 'tests-rust-backend/effect-plan-merkle-source/build.rs'
        merkle_build_sources = {
            'examples/rust_backend/effect_plan_merkle.compact',
            'examples/rust_backend/effect_plan_merkle_nested.compact',
        }
        migrated_merkle_build_sources = set()
        migrated_libraries = set()
        for row in current['sources']:
            original = originals[row['source']]
            if row['source'] == 'examples/adt/tests/set_enum.compact':
                # The original-body tests add only this exact module/consumer
                # input. Keep the general Cargo-only migration check strict.
                library = 'tests-rust-backend/adt-set-enum/lib.rs'
                tests = 'tests-rust-backend/adt-set-enum/original_tests.rs'
                expected_additions = {
                    library: '4dfff7e3305ab82043728b6bbd4f39a79475c428e48a7d7d55c39ef431d7e039',
                    tests: 'ceabd5f04bb47641a855d1e7a9c4bf338d98a6dc06c1e07b565df04b75d85a19',
                }
                self.assertNotIn('supplemental_build_inputs', original)
                self.assertEqual(row.pop('supplemental_build_inputs'), [tests])
                pins = row['consumer_input_sha256']
                self.assertEqual(set(pins), set(original['consumer_input_sha256']) | {tests})
                for path, expected in expected_additions.items():
                    self.assertEqual(fingerprint(inventory.ROOT / path), expected)
                    self.assertEqual(pins[path], expected)
                self.assertEqual(original['consumer_input_sha256'][library],
                                 '15a21a16a48e1e1fede51c6617355e7985406cde7b7aef024f396bb25f3ad100')
                pins[library] = original['consumer_input_sha256'][library]
                del pins[tests]
                note = (' Original-body native observer/refusal tests are appended on the current maintained source cohort; '
                        'their fresh integrated render and runtime qualification is pending. '
                        'Historical isolated SDK1 public observation evidence is not fresh current-cohort qualification.')
                self.assertEqual(row['qualification'], original['qualification'] + note)
                row['qualification'] = original['qualification']
            if row['source'] in current_libraries:
                historical_path, historical_sha, current_path, current_sha = current_libraries[row['source']]
                self.assertEqual(original['library'], historical_path)
                self.assertEqual(original['generated_library'], historical_path)
                self.assertEqual(row['library'], current_path)
                self.assertEqual(row['generated_library'], current_path)
                self.assertEqual(fingerprint(inventory.ROOT / historical_path), historical_sha)
                self.assertEqual(fingerprint(inventory.ROOT / current_path), current_sha)
                manifest = inventory.ROOT / row['manifest']
                selected = tomllib.loads(manifest.read_text())['lib']['path']
                self.assertEqual(selected, 'current_generated.rs')
                self.assertEqual((manifest.parent / selected).resolve(),
                                 (inventory.ROOT / current_path).resolve())
                migrated_libraries.add(row['source'])
                # Compare the rest of the accepted registration to its exact
                # historical row; the original oracle bytes above stay pinned.
                row['library'] = original['library']
                row['generated_library'] = original['generated_library']
            if row['source'] == 'examples/rust_backend/effect_plan_composite.compact':
                # Ledger 9 reserves emit. The renamed helper has a fresh source/IR
                # pair, while the Ledger 8 registry keeps the original identities.
                for key, expected in {
                    'source_sha256': 'd43043ff31791132d118744855b7aa8e32fa67140cd987c37f4c88ce4209ba3d',
                    'retained_ir': 'tools/compact-rust-backend/tests/effect-plan-composite-register-output-schema20-ir.json',
                    'retained_ir_sha256': 'c20bdef418b1b7fae555840c4ddf8c08b1bd6593cdc42e7e42aec7fcaa6dc0de',
                }.items():
                    self.assertEqual(row[key], expected)
                    row[key] = original[key]
                self.assertEqual(fingerprint(inventory.ROOT / original['retained_ir']),
                                 original['retained_ir_sha256'])
                for path, expected in {
                    'tests-rust-backend/effect-plan-composite-source/build.rs':
                        'dd25f546925fb42a9cf315e8d3022533949ff20cd2986cac5175989586ab92e2',
                    'tests-rust-backend/effect-plan-composite-source/fixture.rs':
                        '3a5bfbb347e152a11fd0926935c1ccc1188858ea76a131f1121ba6fca6841b48',
                }.items():
                    self.assertEqual(fingerprint(inventory.ROOT / path), expected)
                    self.assertEqual(row['consumer_input_sha256'][path], expected)
                    row['consumer_input_sha256'][path] = original['consumer_input_sha256'][path]
            if row['source'] in refreshed:
                self.assertEqual(row['retained_ir_sha256'], refreshed[row['source']])
                self.assertEqual(fingerprint(inventory.ROOT / row['retained_ir']),
                                 refreshed[row['source']])
                row['retained_ir_sha256'] = original['retained_ir_sha256']
            pins = row.get('build_binding', row).get('consumer_input_sha256', {})
            old_pins = original.get('build_binding', original).get('consumer_input_sha256', {})
            for path, pin in pins.items():
                if pin == old_pins[path]:
                    continue
                manifest = inventory.ROOT / path
                self.assertTrue(path.startswith('tests-rust-backend/'))
                self.assertEqual(fingerprint(manifest), pin)
                if path == merkle_build_input:
                    self.assertIn(row['source'], merkle_build_sources)
                    self.assertEqual(old_pins[path], '2b404e8b184bbece6a788aeb84add4bc1edcfd9ae0aeacaea8b84d20115d4b49')
                    self.assertEqual(pin, '99c02a33032b268f7592eb40a9bad010e552c4e71063ca9a7b3ef1fb424118b8')
                    migrated_merkle_build_sources.add(row['source'])
                    pins[path] = old_pins[path]
                    continue
                if path in refreshed_proof_wrappers:
                    self.assertEqual(pin, refreshed_proof_wrappers[path])
                    migrated_proof_wrappers.add(path)
                    pins[path] = old_pins[path]
                    continue
                if path == 'tests-rust-backend/opaque-observed-boundary-source/tests/nested.rs':
                    self.assertEqual(pin, '592298e93e1b572d4ac49b45d73472f6cb64e4e604d7d18b394aca2f7108ba17')
                    pins[path] = old_pins[path]
                    continue
                self.assertEqual(manifest.name, 'Cargo.toml')
                dependencies = tomllib.loads(manifest.read_text())['dev-dependencies']
                ledger = {name: spec for name, spec in dependencies.items() if name.startswith('midnight-')}
                self.assertTrue(ledger)
                for name, spec in ledger.items():
                    self.assertEqual(spec, runtime_pins[name]['version'])
                migrated_manifest_inputs.add(path)
                pins[path] = old_pins[path]
        self.assertEqual(migrated_merkle_build_sources, merkle_build_sources)
        self.assertEqual(len(migrated_manifest_inputs), 66)
        self.assertEqual(migrated_proof_wrappers, refreshed_proof_wrappers.keys())
        self.assertEqual(migrated_libraries, current_libraries.keys())
        self.assertEqual(current, baseline)

    def test_mixed_width_current_and_historical_ir_remain_distinct_exact_inputs(self):
        directory = inventory.ROOT / 'tools/compact-rust-backend/tests'
        self.assertEqual(fingerprint(directory / 'mixed-width-operand-pre-analyzed-bounds-schema20-ir.json'),
                         'a4eef2edb49e75a43356c9edc5bd76e1e04a5707bf781699c2922499d4e84ce9')
        self.assertEqual(fingerprint(directory / 'mixed-width-operand-schema20-ir.json'),
                         '3fcc1ae8b2e313a7a7389d07ecf5c6ed7f2db3c28269598eb77137a6e1dd49cb')

    def test_vector_projection_registers_complete_functional_flat_output(self):
        row = next(row for row in inventory.source_registry()
                   if row.source.name == 'constant_vector_projection.compact')
        self.assertEqual(row.frontend_flags, ('--rust-functional-ledger9',))
        self.assertEqual(row.role, inventory.SourceRole.FLAT_LIBRARY)
        self.assertEqual(row.library, row.generated_library)
        self.assertEqual(len(list((row.library.parent / 'checked-programs').glob('*.json'))), 5)

    def test_constant_valued_vector_indices_have_a_distinct_complete_source_binding(self):
        rows = {row.source.name: row for row in inventory.source_registry()}
        current = rows['constant_valued_vector_indices.compact']
        original = rows['constant_vector_projection.compact']
        self.assertEqual(current.frontend_flags, ('--rust-functional-ledger9',))
        self.assertEqual(current.role, inventory.SourceRole.FLAT_LIBRARY)
        self.assertEqual(current.library, current.generated_library)
        self.assertNotEqual(current.library, original.library)
        self.assertEqual(len(list((current.library.parent / 'checked-programs').glob('*.json'))), 5)

    def test_wide_zero_registers_complete_source_and_explicit_proof_result_carriers(self):
        row = next(row for row in inventory.source_registry()
                   if row.source.name == 'wide_zero_multiplication.compact')
        self.assertEqual(row.frontend_flags, ('--rust-functional-ledger9',))
        self.assertEqual(row.role, inventory.SourceRole.FLAT_LIBRARY)
        self.assertEqual(row.library, row.generated_library)
        fixture = row.library.parent
        self.assertEqual({p.name for p in (fixture / 'checked-programs').glob('*.json')},
                         {f'program-{i}.json' for i in range(4)})
        ir = json.loads((fixture / 'original-ir.json').read_text())
        rows = {c['name']: c['result'] for c in ir['stateful_circuits']}
        self.assertEqual(rows, {
            'multiplyRight': {'kind': 'unsigned', 'max': '255'},
            'multiplyLeft': {'kind': 'unsigned', 'max': '255'},
            'witnessedRight': {'kind': 'unsigned', 'max': '0'},
            'witnessedLeft': {'kind': 'unsigned', 'max': '0'},
        })

    def test_map_size_registers_complete_functional_flat_output(self):
        row = next(row for row in inventory.source_registry()
                   if row.source.name == 'map_size_expression.compact')
        self.assertEqual(row.frontend_flags, ('--rust-functional-ledger9',))
        self.assertEqual(row.role, inventory.SourceRole.FLAT_LIBRARY)
        self.assertEqual(row.library, row.generated_library)
        self.assertEqual(len(list((row.library.parent / 'checked-programs').glob('*.json'))), 8)

    def test_typed_pairs_register_complete_programs_and_mixed_result_domain(self):
        row = next(row for row in inventory.source_registry()
                   if row.source.name == 'tuple_return_wrappers.compact')
        self.assertEqual(row.frontend_flags, ('--rust-functional-ledger9',))
        self.assertEqual(row.role, inventory.SourceRole.FLAT_LIBRARY)
        self.assertEqual(row.library, row.generated_library)
        self.assertEqual(len(list((row.library.parent / 'checked-programs').glob('*.json'))), 8)
        ir = json.loads((row.library.parent / 'original-ir.json').read_text())
        self.assertEqual(ir['schema_version'], 20)
        circuits = {c['name']: c for c in ir['stateful_circuits']}
        self.assertEqual(set(circuits), {'inferred', 'explicit', 'nested', 'ordered',
                                      'checked_first', 'checked_second', 'mixed', 'folded'})
        self.assertEqual(circuits['mixed']['result'], {'kind': 'tuple', 'elements': [
            {'kind': 'unsigned', 'max': '255'}, {'kind': 'field'}]})

    def test_did_functional_lifecycle_retains_original_sources_and_all_programs(self):
        root = inventory.ROOT
        source = root / 'examples/rust_backend/third_party/did_functional_lifecycle/packages/contract/src/did.compact'
        row = next(row for row in inventory.source_registry() if row.source == source)
        self.assertEqual(row.frontend_flags, ('--rust-functional-ledger9',))
        self.assertEqual(row.role, inventory.SourceRole.FLAT_LIBRARY)
        self.assertEqual(row.library, row.generated_library)
        fixture = row.library.parent
        self.assertEqual(len(list((fixture / 'checked-programs').glob('*.json'))), 12)
        original = root / 'examples/rust_backend/did_adoption'
        copied = root / 'examples/rust_backend/third_party/did_functional_lifecycle'
        self.assertEqual(fingerprint(copied / 'source-manifest.json'),
                         'a5386c2d3cc8d2f3aa090599a6038efc638f36f20ede19a7067a1ba416610106')
        manifest = json.loads((original / 'source-manifest.json').read_text())
        self.assertEqual((copied / 'source-manifest.json').read_bytes(),
                         (original / 'source-manifest.json').read_bytes())
        for item in manifest['files']:
            self.assertEqual((copied / item['path']).read_bytes(),
                             (original / item['path']).read_bytes())
            self.assertEqual(fingerprint(copied / item['path']), item['sha256'])
        ir = json.loads((fixture / 'original-ir.json').read_text())
        self.assertEqual(ir['schema_version'], 20)
        reports = json.loads((fixture / 'rust-capabilities.json').read_text())['circuits']
        self.assertEqual(len(reports), 12)
        self.assertTrue(all(c['recorded'] and c['observed_call'] and c['proof_required']
                            for c in reports))
        oracle = json.loads((fixture / 'data/unit-composition.json').read_text())
        self.assertEqual(oracle['runtime_version'], '0.16.102')
        self.assertEqual(len(oracle['cases']), 12)
        self.assertTrue(all(c['source'] == 'did' for c in oracle['cases']))
        self.assertEqual(len({c['id'] for c in oracle['cases']}), 12)

    def test_unit_initializers_bind_all_programs_and_separate_nonproof_exports(self):
        row = next(row for row in inventory.source_registry()
                   if row.source.name == 'unit_mutation_initializers.compact')
        self.assertEqual(row.frontend_flags, ('--rust-functional-ledger9',))
        self.assertEqual(row.role, inventory.SourceRole.FLAT_LIBRARY)
        self.assertEqual(row.library, row.generated_library)
        folder = row.library.parent
        self.assertEqual({p.name for p in (folder / 'checked-programs').glob('*.json')},
                         {f'program-{i}.json' for i in range(15)})
        ir = json.loads((folder / 'original-ir.json').read_text())
        circuits = {c['name']: c for c in ir['stateful_circuits']}
        self.assertEqual(set(circuits), {'conditional','observed','sequential','nested',
                         'unit_result','unused','unit_witness_comparison',
                         'unit_witness_inequality','shadowed','statement_field','statement_unit',
                         'trailing_conditional','trailing_unconditional','statement_observed','statement_shadowed'})
        self.assertEqual(circuits['unit_result']['result'], {'kind': 'unit'})
        capabilities = json.loads((folder / 'rust-capabilities.json').read_text())['circuits']
        self.assertTrue(all(c['recorded'] and c['observed_call'] for c in capabilities))
        self.assertEqual({c['name'] for c in capabilities if not c['proof_required']},
                         {'unit_witness_comparison','unit_witness_inequality'})

    def test_statement_binding_cohort_reaches_mixed_nonunit_scope(self):
        folder = inventory.ROOT / 'tests-rust-backend/unit-mutation-initializers-source'
        ir = json.loads((folder / 'original-ir.json').read_text())
        circuit = next(c for c in ir['stateful_circuits'] if c['name'] == 'statement_observed')

        def nodes(value):
            if isinstance(value, dict):
                yield value
                for child in value.values():
                    yield from nodes(child)
            elif isinstance(value, list):
                for child in value:
                    yield from nodes(child)

        bindings = [(binding['name'], binding['ty']['kind'])
                    for node in nodes(circuit) if node.get('kind') == 'let'
                    for binding in node['bindings']]
        self.assertEqual(bindings, [('first', 'field'), ('inserted', 'unit'),
                                    ('following', 'field'), ('next', 'unit')])

        def assert_scope(first):
            def bound_action(node, name, kind):
                self.assertEqual(node['kind'], 'let')
                self.assertEqual([(b['name'], b['ty']['kind']) for b in node['bindings']], [(name, kind)])
                if kind == 'unit':
                    self.assertEqual(node['bindings'][0]['value'], {'kind': 'unit'})
                return node['action']

            def inserted_before_binding(sequence, value):
                self.assertEqual(sequence['kind'], 'sequence')
                self.assertEqual(len(sequence['actions']), 2)
                write = sequence['actions'][0]
                self.assertEqual(write['kind'], 'if')
                self.assertEqual(write['then'], {'kind': 'set_insert', 'field': 'values', 'index': 0,
                                                'value': {'kind': 'parameter', 'name': value}})
                self.assertEqual(write['otherwise'], {'kind': 'sequence', 'actions': []})
                return write, sequence['actions'][1]

            sequence = bound_action(first, 'first', 'field')
            write, inserted = inserted_before_binding(sequence, 'first')
            self.assertEqual(write['condition'], {'kind': 'parameter', 'name': 'selected'})
            following = bound_action(inserted, 'inserted', 'unit')
            sequence = bound_action(following, 'following', 'field')
            write, next_binding = inserted_before_binding(sequence, 'following')
            self.assertEqual(write['condition'], {'kind': 'equal',
                                                'left': {'kind': 'parameter', 'name': 'inserted'},
                                                'right': {'kind': 'unit'}})
            self.assertEqual(bound_action(next_binding, 'next', 'unit'), {'kind': 'sequence', 'actions': []})

        first = circuit['return_value']['body']['actions'][0]['then']
        assert_scope(first)
        # Each counterexample retains the former flat binding list. The scoped
        # control must reject the actual order/ownership defect independently.
        flattened = copy.deepcopy(first)
        inserted = flattened['action']['actions'].pop()
        flattened = {'kind': 'sequence', 'actions': [flattened, inserted]}
        late_first_write = copy.deepcopy(first)
        late_first_write['action']['actions'].reverse()
        late_second_write = copy.deepcopy(first)
        late_second_write['action']['actions'][1]['action']['action']['actions'].reverse()
        for bad in [flattened, late_first_write, late_second_write]:
            self.assertEqual([(b['name'], b['ty']['kind']) for n in nodes(bad) if n.get('kind') == 'let'
                              for b in n['bindings']], bindings)
            with self.assertRaises(AssertionError):
                assert_scope(bad)

    def test_direct_fold_registers_every_complete_source_family(self):
        definitions = json.loads((inventory.ROOT / 'tools/compact-rust-backend/tests/direct_fold/sources.json').read_text())
        rows = [row for row in inventory.source_registry() if row.source.parent.name == 'direct_fold']
        self.assertEqual({row.source.stem for row in rows}, {row['source'] for row in definitions})
        self.assertEqual(len(rows), 21)
        for row in rows:
            with self.subTest(source=row.source.stem):
                self.assertEqual(row.frontend_flags, ('--rust-functional-ledger9',))
                self.assertEqual(row.role, inventory.SourceRole.FLAT_LIBRARY)
                self.assertEqual(row.library, row.generated_library)
                self.assertEqual(len(list((row.library.parent / 'checked-programs').glob('*.json'))), 1)
                self.assertEqual(json.loads((row.library.parent / 'original-ir.json').read_text())['schema_version'], 20)

    def test_generated_wrappers_are_consumers_and_special_targets_stay_exact(self):
        registrations = inventory.source_registry()
        self.assertEqual(Counter(row.role for row in registrations), {
            inventory.SourceRole.FLAT_LIBRARY: 198,
            inventory.SourceRole.GENERATED_CONSUMER: 91,
            inventory.SourceRole.COMPILER_PROBE: 2,
        })
        self.assertEqual(sum(row.build_script is not None for row in registrations), 92)
        rows = {row.source: row for row in registrations}
        flat_sources = inventory.fixture_map()
        for source in ('examples/adt/tests/set_enum.compact',
                       'examples/adt/tests/set_qualified_coin_info.compact',
                       'test-center/test-contracts/bboard.compact',
                       'test-center/test-contracts/coracle.compact',
                       'test-center/test-contracts/micro-dao.compact',
                       'tools/compact-rust-backend/fixtures/upstream-672/set-field-original/set_field.compact',
                       'tools/compact-rust-backend/fixtures/upstream-672/set-field-exports/set_field.compact',
                       'tools/compact-rust-backend/fixtures/upstream-672/list-field-original/list_field.compact',
                       'tools/compact-rust-backend/fixtures/upstream-672/list-field-exports/list_field.compact',
                       'tools/compact-rust-backend/fixtures/upstream-672/list-enum-original/list_enum.compact'):
            row = rows[inventory.ROOT / source]
            with self.subTest(source=source):
                self.assertEqual(row.role, inventory.SourceRole.GENERATED_CONSUMER)
                self.assertIsNone(row.flat_fixture)
                self.assertEqual(row.library, inventory.extra_sources()[row.source])
                self.assertEqual(row.consumer, row.library)
                self.assertEqual(row.generated_artifact, 'contract.rs')
                self.assertTrue(row.retained_ir.is_file())
                self.assertNotIn(row.source, flat_sources)
        call = rows[inventory.ROOT / 'examples/rust_backend/call_arg_declared_type.compact']
        self.assertEqual(call.role, inventory.SourceRole.GENERATED_CONSUMER)
        self.assertIn(inventory.ROOT / 'tests-rust-backend/call-arg-declared-type/build/product.rs',
                      {path for path, _ in call.input_fingerprints})
        self.assertIn('synthetic product.rs', call.qualification)

    def test_missing_flat_destinations_are_real_consumers_or_accepted_probes(self):
        rows = {row.source.name: row for row in inventory.source_registry()}
        hashes = rows['effect_plan_aligned_hashes.compact']
        self.assertEqual(hashes.role, inventory.SourceRole.GENERATED_CONSUMER)
        self.assertEqual(hashes.package, 'compact-rust-effect-plan-aligned-hashes-source-fixture')
        self.assertEqual(hashes.library.name, 'fixture.rs')
        self.assertEqual(hashes.generated_artifact, 'contract.rs')
        self.assertIsNone(hashes.flat_fixture)
        self.assertTrue(hashes.retained_ir.is_file())
        keccak = rows['effect_plan_unit_keccak.compact']
        self.assertEqual(keccak.frontend_flags, ('--feature-zkir-v3',))
        for name in ('recorded_tuple12_result.compact', 'recorded_tuple13_result.compact'):
            probe = rows[name]
            self.assertEqual(probe.role, inventory.SourceRole.COMPILER_PROBE)
            self.assertIsNone(probe.manifest)
            self.assertIsNone(probe.library)
            self.assertIsNone(probe.flat_fixture)
            self.assertEqual(len(probe.compiler_tests), 2)
            self.assertIn('not a frontend-negative', probe.qualification)
        flat = rows['effectful_return_oracle.compact']
        self.assertEqual(flat.library.name, 'fixture.rs')
        self.assertEqual(flat.flat_fixture.name, 'lib.rs')
        self.assertNotEqual(flat.library, flat.flat_fixture)
        self.assertEqual(flat.generated_artifact, 'contract.rs')
        self.assertEqual(flat.consumer, flat.library)
        self.assertTrue(flat.build_script.is_file())
        self.assertTrue(flat.retained_ir.is_file())
        self.assertNotIn(hashes.source, inventory.fixture_map())
        self.assertEqual(inventory.fixture_map()[flat.source], flat.flat_fixture)

    def test_secondary_outputs_preserve_their_actual_host_placement(self):
        rows = {row.source.name: row for row in inventory.source_registry()}
        merkle = rows['effect_plan_merkle_nested.compact']
        self.assertEqual((merkle.generated_artifact, merkle.namespace), ('nested.rs', 'nested'))
        self.assertEqual(merkle.consumer.name, 'fixture.rs')
        opaque = rows['opaque_observed_nested.compact']
        self.assertEqual((opaque.generated_artifact, opaque.namespace), ('nested.rs', None))
        self.assertEqual(opaque.consumer.parts[-2:], ('tests', 'nested.rs'))
        constructor = rows['opaque_constructor_order.compact']
        self.assertEqual(constructor.generated_artifact, 'constructor_order.rs')
        self.assertEqual(constructor.consumer.parts[-2:], ('tests', 'constructor_order.rs'))


class Ledger813RegistryTransitionTests(unittest.TestCase):
    """The finite reviewed manifest migration cannot authorize other inputs."""

    def setUp(self):
        directory = inventory.ROOT / 'tools/compact-rust-backend'
        previous = directory / 'fixture_registry.ledger-8.0.3.json'
        current = directory / 'fixture_registry.ledger-8.1.3.json'
        transition = directory / 'fixture_registry.ledger-8.1.3-transition.json'
        self.assertEqual(fingerprint(previous),
                         '690e370bc4729f5d39918a1086e956e3fd5663a76f443f7fc7282d8385409c08')
        self.assertEqual(fingerprint(current),
                         '912b0ec66f313869b0df061233974316ee4b4069682a1be805ff5e6b6e194e35')
        self.assertEqual(fingerprint(transition),
                         '32b985bffdfaade21f57dfd36d5ba688e8a4a0fa8d0f0afb845f97fcb922791e')
        self.previous = json.loads(previous.read_text())
        self.current = json.loads(current.read_text())
        self.transition = json.loads(transition.read_text())
        self.assertEqual(self.transition['predecessor']['sha256'], fingerprint(previous))
        self.assertEqual(self.transition['successor']['sha256'], fingerprint(current))
        self.assertEqual(self.transition['reviewed_upgrade_commit'],
                         '535e4470e44cbed57e0cfe8db27a665d12c2093f')
        self.assertEqual(self.transition['pre_upgrade_commit'],
                         'f8450e32b4eabd462df42cbae024b12d690f0eea')

    def test_only_the_exact_73_manifest_pins_change(self):
        changes = {row['path']: row for row in self.transition['manifest_changes']}
        self.assertEqual(len(changes), 73)
        self.assertEqual(len(self.transition['manifest_changes']), len(changes))
        self.assertEqual(list(changes), sorted(changes))
        expected = copy.deepcopy(self.previous)
        affected = []
        for row in expected['sources']:
            binding = row.get('build_binding', row)
            for path, pin in binding.get('consumer_input_sha256', {}).items():
                if path not in changes:
                    continue
                change = changes[path]
                self.assertEqual(pin, change['before_sha256'])
                self.assertTrue(path.startswith('tests-rust-backend/'))
                self.assertEqual(Path(path).name, 'Cargo.toml')
                binding['consumer_input_sha256'][path] = change['after_sha256']
                affected.append(path)
        self.assertEqual(len(affected), 73)
        self.assertEqual(set(affected), set(changes))
        # Every source/IR pin, role, position and unrelated input stays exact.
        self.assertEqual(expected, self.current)
        self.assertEqual(len(self.current['sources']), 257)

    def test_historical_registry_cannot_authorize_the_current_manifest_cohort(self):
        historical = inventory.ROOT / 'tools/compact-rust-backend/fixture_registry.ledger-8.0.3.json'
        with self.assertRaisesRegex(ValueError, 'registry source binding changed'):
            inventory.source_registry(registry_path=historical)

    def test_each_manifest_has_only_the_official_ledger_and_msrv_delta(self):
        versions = {
            'midnight-onchain-state': ('=3.0.0', '=3.0.2'),
            'midnight-serialize': ('=1.0.0', '=1.1.1'),
            'midnight-storage': ('=2.0.1', '=2.0.3'),
            'midnight-base-crypto': ('=1.0.0', '=1.0.2'),
            'midnight-coin-structure': ('=2.0.1', '=2.0.2'),
            'midnight-transient-crypto': ('=2.0.1', '=2.1.1'),
            'midnight-zswap': ('=8.0.3', '=8.1.3'),
        }
        official = {'git': 'https://github.com/midnightntwrk/midnight-ledger',
                    'rev': 'b5d3e965a18e4cac17fac4f38446fc55c524439a'}
        self.assertEqual(self.transition['official_ledger'], official)
        counts = Counter()
        for change in self.transition['manifest_changes']:
            with self.subTest(manifest=change['path']):
                before = change['before_toml'].encode()
                self.assertEqual(hashlib.sha256(before).hexdigest(), change['before_sha256'])
                expected = tomllib.loads(before.decode())
                historical = before.decode()
                touched = []
                if expected['package'].get('rust-version') == '1.88':
                    expected['package']['rust-version'] = '1.89'
                    historical = historical.replace('rust-version = "1.88"', 'rust-version = "1.89"')
                    touched.append('minimum-rust-version')
                    counts['minimum_rust_version_manifests'] += 1
                dependencies = expected.get('dev-dependencies', {})
                for package, (old, new) in versions.items():
                    if package in dependencies:
                        self.assertEqual(dependencies[package], old)
                        dependencies[package] = {'version': new, **official}
                        replacement = (
                            f'{{ version = "{new}", git = "{official["git"]}", '
                            f'rev = "{official["rev"]}" }}'
                        )
                        historical, count = re.subn(
                            rf'^({re.escape(package)}\s*=\s*)"{re.escape(old)}"$',
                            lambda match: match[1] + replacement,
                            historical, flags=re.M,
                        )
                        self.assertEqual(count, 1)
                        touched.append(package)
                        counts[package] += 1
                self.assertTrue(touched)
                self.assertCountEqual(touched, change['reviewed_changes'])
                if any(package in versions for package in touched):
                    counts['dependency_manifests'] += 1
                self.assertEqual(hashlib.sha256(historical.encode()).hexdigest(),
                                 change['after_sha256'])
                # Whole-document equality excludes unrelated dependency,
                # feature, package, source, path or workspace changes.
                self.assertEqual(tomllib.loads(historical), expected)
        self.assertEqual(counts['minimum_rust_version_manifests'], 12)
        self.assertEqual(counts['dependency_manifests'], 66)
        self.assertEqual(sum(counts[name] for name in versions), 210)
        self.assertEqual(self.transition['counts']['dependency_entries_by_package'],
                         {name: counts[name] for name in versions})


class SourceRegistryRefusalTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.registry = self.root / 'registry.json'
        self.enterContext(mock.patch.object(inventory, 'SPECIAL_FIXTURES', {}))
        self.source = self.write('examples/rust_backend/example.compact', 'export pure circuit x(): Boolean { return true; }\n')
        self.ir = self.write('tests/example-ir.json', '{"schema_version":20}\n')
        self.manifest = self.write('consumer/Cargo.toml', '[package]\nname="fixture"\nversion="0.1.0"\n[lib]\npath="fixture.rs"\n')
        self.library = self.write('consumer/fixture.rs', 'include!(concat!(env!("OUT_DIR"), "/contract.rs"));\n')
        self.build = self.write('consumer/build.rs', '// reads retained IR and writes contract.rs\n')
        self.row = {
            'source': self.relative(self.source), 'source_sha256': fingerprint(self.source),
            'role': 'generated_consumer', 'frontend_outcome': 'accepted', 'frontend_flags': [],
            'qualification': 'Reviewed positive source consumer, not proof evidence.',
            'retained_ir': self.relative(self.ir), 'retained_ir_sha256': fingerprint(self.ir),
            'manifest': self.relative(self.manifest), 'library': self.relative(self.library),
            'build_script': self.relative(self.build), 'generated_artifact': 'contract.rs',
            'consumer': self.relative(self.library), 'namespace': None,
            'consumer_input_sha256': {
                self.relative(path): fingerprint(path)
                for path in (self.manifest, self.library, self.build)},
        }

    def write(self, relative, source):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        return path

    def relative(self, path):
        return str(path.relative_to(self.root))

    def registrations(self, rows=None):
        self.registry.write_text(json.dumps({'schema_version': 1, 'sources': rows or [self.row]}))
        return inventory.source_registry(self.root, registry_path=self.registry)

    def test_valid_consumer_keeps_origin_and_does_not_invent_a_flat_file(self):
        row, = self.registrations()
        self.assertEqual(row.retained_ir, self.ir)
        self.assertEqual(row.consumer, self.library)
        self.assertEqual(row.package, 'fixture')
        self.assertIsNone(row.flat_fixture)
        self.assertFalse((self.root / 'tests-rust-backend/example/lib.rs').exists())
        self.assertEqual({path for path, _ in row.input_fingerprints}, {
            self.source, self.ir, self.manifest, self.library, self.build})

    def test_manifest_bytes_remain_live_even_when_toml_semantics_are_unchanged(self):
        self.registrations()
        original = self.manifest.read_bytes()
        self.manifest.write_bytes(original + b'\n# unreviewed manifest change\n')
        with self.assertRaisesRegex(ValueError, 'registry source binding changed'):
            self.registrations()
        self.manifest.write_bytes(original)
        self.assertEqual(len(self.registrations()), 1)

    def test_flat_golden_cannot_hide_a_different_cargo_entry(self):
        golden = self.write('consumer/lib.rs', '// generated flat golden\n')
        row = {key: self.row[key] for key in ('source', 'source_sha256', 'role',
               'frontend_outcome', 'frontend_flags', 'qualification', 'manifest', 'library')}
        row.update(role='flat_library', generated_library=self.relative(golden))
        with self.assertRaisesRegex(ValueError, 'without a build binding'):
            self.registrations([row])
        row['build_binding'] = {key: self.row[key] for key in ('retained_ir',
            'retained_ir_sha256', 'build_script', 'generated_artifact', 'consumer',
            'namespace', 'consumer_input_sha256')}
        registration, = self.registrations([row])
        self.assertEqual(registration.flat_fixture, golden)
        self.assertEqual(registration.consumer, self.library)
        self.build.write_text('// drift\n')
        with self.assertRaisesRegex(ValueError, 'binding changed'):
            self.registrations([row])

    def test_out_dir_wrapper_cannot_be_registered_as_a_flat_golden(self):
        row = {key: self.row[key] for key in ('source', 'source_sha256', 'role',
               'frontend_outcome', 'frontend_flags', 'qualification', 'manifest', 'library')}
        row.update(role='flat_library', generated_library=self.relative(self.library))
        with self.assertRaisesRegex(ValueError, 'OUT_DIR wrapper is not a flat golden'):
            self.registrations([row])

    def test_special_source_accepts_actual_generated_library_and_rejects_substitution(self):
        special = self.write('test-center/test-contracts/example.compact', self.source.read_text())
        self.source.unlink()
        row = copy.deepcopy(self.row)
        row.update(source=self.relative(special), source_sha256=fingerprint(special))
        targets = {self.relative(special): self.relative(self.library)}
        with mock.patch.object(inventory, 'SPECIAL_FIXTURES', targets):
            registration, = self.registrations([row])
            self.assertEqual(registration.library, self.library)
            self.assertIsNone(registration.flat_fixture)
            self.assertEqual(inventory.extra_sources(self.root), {special: self.library})
            test = self.write('tests/probe.rs', '// probe cannot replace the consumer\n')
            keys = {'source', 'source_sha256', 'frontend_outcome', 'frontend_flags',
                    'qualification', 'retained_ir', 'retained_ir_sha256'}
            probe = {key: value for key, value in row.items() if key in keys}
            probe.update(role='compiler_probe', compiler_tests=[self.relative(test)],
                         compiler_test_sha256={self.relative(test): fingerprint(test)})
            with self.assertRaisesRegex(ValueError, 'special fixture consumer target changed'):
                self.registrations([probe])
        wrong = self.write('consumer/unrelated.rs', '// unrelated output\n')
        with mock.patch.object(inventory, 'SPECIAL_FIXTURES',
                               {self.relative(special): self.relative(wrong)}):
            with self.assertRaisesRegex(ValueError, 'special fixture consumer target changed'):
                self.registrations([row])

    def test_supplemental_build_input_is_pinned_and_drift_refuses(self):
        helper = self.write('consumer/build/helper.rs', '// package build helper\n')
        row = copy.deepcopy(self.row)
        row['supplemental_build_inputs'] = [self.relative(helper)]
        row['consumer_input_sha256'][self.relative(helper)] = fingerprint(helper)
        registration, = self.registrations([row])
        self.assertIn(helper, {path for path, _ in registration.input_fingerprints})
        helper.write_text('// changed helper\n')
        with self.assertRaisesRegex(ValueError, 'registry source binding changed'):
            self.registrations([row])

    def test_supplemental_authority_requires_both_declaration_and_exact_pin_set(self):
        helper = self.write('consumer/build/helper.rs', '// package build helper\n')
        undeclared = copy.deepcopy(self.row)
        undeclared['consumer_input_sha256'][self.relative(helper)] = fingerprint(helper)
        with self.assertRaisesRegex(ValueError, 'incomplete consumer input authority'):
            self.registrations([undeclared])
        unpinned = copy.deepcopy(self.row)
        unpinned['supplemental_build_inputs'] = [self.relative(helper)]
        with self.assertRaisesRegex(ValueError, 'incomplete consumer input authority'):
            self.registrations([unpinned])
        for paths, diagnostic in (([], 'invalid supplemental'),
                                  ([self.relative(helper)] * 2, 'invalid supplemental'),
                                  ([self.relative(self.library)], 'duplicate supplemental')):
            row = copy.deepcopy(self.row)
            row['supplemental_build_inputs'] = paths
            with self.subTest(paths=paths), self.assertRaisesRegex(ValueError, diagnostic):
                self.registrations([row])

    def test_new_source_requires_registration_even_if_a_flat_file_exists(self):
        self.write('examples/rust_backend/unreviewed.compact', 'new source\n')
        self.write('tests-rust-backend/unreviewed/lib.rs', '// plausible output\n')
        with self.assertRaisesRegex(ValueError, 'unclassified/missing'):
            self.registrations()

    def test_duplicate_source_or_artifact_roles_refuse(self):
        with self.assertRaisesRegex(ValueError, 'duplicate or invalid'):
            self.registrations([self.row, copy.deepcopy(self.row)])
        other = copy.deepcopy(self.row)
        source = self.write('examples/rust_backend/other.compact', 'other source\n')
        other.update(source=self.relative(source), source_sha256=fingerprint(source))
        with self.assertRaisesRegex(ValueError, 'duplicate generated consumer artifact'):
            self.registrations([self.row, other])

    def test_missing_library_is_not_reclassified_as_a_probe(self):
        self.library.unlink()
        with self.assertRaisesRegex(ValueError, 'missing registry input'):
            self.registrations()

    def test_unreviewed_negative_or_unknown_role_cannot_hide_a_positive_source(self):
        for key, value, diagnostic in (
                ('role', 'frontend_negative', 'unreviewed source role'),
                ('frontend_outcome', 'refused', 'only reviewed accepted'),
                ('frontend_flags', ['--skip-typecheck'], 'unreviewed frontend flags')):
            row = copy.deepcopy(self.row)
            row[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, diagnostic):
                self.registrations([row])

    def test_source_ir_and_consumer_drift_are_separate_binding_failures(self):
        for path in (self.source, self.ir, self.build):
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'source binding changed'):
                self.registrations()
            path.write_bytes(original)

    def test_partial_consumer_authority_and_wrong_manifest_library_refuse(self):
        row = copy.deepcopy(self.row)
        row['consumer_input_sha256'].pop(self.relative(self.build))
        with self.assertRaisesRegex(ValueError, 'incomplete consumer input authority'):
            self.registrations([row])
        self.manifest.write_text(self.manifest.read_text().replace('fixture.rs', 'another.rs'))
        row = copy.deepcopy(self.row)
        row['consumer_input_sha256'][self.relative(self.manifest)] = fingerprint(self.manifest)
        with self.assertRaisesRegex(ValueError, 'disagrees with Cargo manifest'):
            self.registrations([row])

    def test_compiler_probe_requires_test_authority_without_a_fake_consumer(self):
        test = self.write('tests/compiler_probe.rs', '// retained source acceptance law\n')
        keys = {'source', 'source_sha256', 'frontend_outcome', 'frontend_flags',
                'qualification', 'retained_ir', 'retained_ir_sha256'}
        row = {key: value for key, value in self.row.items() if key in keys}
        row.update(role='compiler_probe', compiler_tests=[self.relative(test)],
                   compiler_test_sha256={self.relative(test): fingerprint(test)})
        probe, = self.registrations([row])
        self.assertEqual(probe.compiler_tests, (test,))
        self.assertIsNone(probe.library)
        self.assertIsNone(probe.manifest)
        self.assertIsNone(probe.flat_fixture)
        row['compiler_test_sha256'].clear()
        with self.assertRaisesRegex(ValueError, 'compiler-probe authority required'):
            self.registrations([row])

    def test_artifact_namespace_and_input_paths_cannot_escape(self):
        for key, value, diagnostic in (
                ('generated_artifact', '../other.rs', 'invalid OUT_DIR artifact'),
                ('namespace', 'nested::extra', 'invalid generated namespace'),
                ('retained_ir', '../outside.json', 'unsafe registry path')):
            row = copy.deepcopy(self.row)
            row[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, diagnostic):
                self.registrations([row])
        outside = self.root.parent / (self.root.name + '-external.json')
        outside.write_text('{"schema_version":20}')
        self.addCleanup(outside.unlink)
        self.ir.unlink()
        self.ir.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'escapes root'):
            self.registrations()


if __name__ == '__main__':
    unittest.main()
