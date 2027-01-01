#!/usr/bin/env python3
# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Unarmed runtime120 Source430 inputs with historical RAW receipt provenance.

The sealed PR831 workflow is read from its old Git tree. The live workflow is
read from the current clean tree. Neither this join nor the RAW-only signature
authorizes Source430 issuance or execution at the current head.
"""
import argparse
import hashlib
import json
from pathlib import Path
import stat

import current_vector_source430_v3_inputs as old

ROOT = old.ROOT
RAW_HEAD = '338cd9f0c11f38d23b54ef251b871e5f0af7766f'
RAW_TREE = '86a79d6e8817fb9500964fa7936a4f96aea568c1'
WORKFLOW = '.github/workflows/build-compiler.yml'
RECEIPTS = {
    'batch/batch-report.json': '3d26d14ecd25749244397671477d8de90b9e1bc5070870183b1677f9d23820ed',
    'independent-audit/audit.json': '4467bd682925deb17e71a7a44bc4493744815f50e0c2ade21ef53a6a1467d4ac',
    'refusals/receipt.json': '5d593db033d683c85d5e8409ed903ec1738ede6ae0569f551a94fb96bb40a7ff',
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def retained(root, name, digest):
    path = root / name
    need(path.is_file() and path.resolve() == path, 'ordinary retained RAW receipt required')
    before = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                       s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 1024 * 1024,
         'bounded retained RAW receipt required')
    body = path.read_bytes()
    need(sha(body) == digest and stamp(path.lstat()) == stamp(before),
         'retained RAW receipt changed')
    return json.loads(body)


def inspect_unarmed(evidence_root):
    head, tree = old._identity()
    source = old.native.inspect_unarmed()
    need(source['state'] == 'UNARMED_SOURCE_DESCRIPTOR' and source['runtimeSources'] == 120
         and all(source[key] is False for key in ('qualified', 'source430Issued',
             'proofExecuted', 'nativeLinuxQualified')), 'unarmed runtime120 source required')
    table, authority = old.raw._v3_table()  # Checks the detached RAW-only signature.
    need(len(table['sources']) == 22 and len(table['owners']) == 25,
         'complete signed RAW table required')
    predecessor = {}
    for name, (size, digest) in old.PREDECESSOR.items():
        if name == WORKFLOW:
            body = old._git('show', RAW_HEAD + ':' + name)
            mode_head = RAW_HEAD
        else:
            body, physical = old.raw.v2._physical_file(name)
            need(physical == dict(path=name, bytes=size, sha256=digest, mode='100644')
                 and old._git('show', head + ':' + name) == body,
                 'sealed PR831 predecessor changed: ' + name)
            mode_head = head
        need(len(body) == size and sha(body) == digest
             and old.source.committed_mode(ROOT, mode_head, name) == '100644',
             'sealed PR831 predecessor differs: ' + name)
        predecessor[name] = dict(path=name, bytes=size, sha256=digest, mode='100644')
    current, workflow = old.raw.v2._physical_file(WORKFLOW)
    need(workflow == dict(path=WORKFLOW, bytes=len(current), sha256=sha(current), mode='100644')
         and old._git('show', head + ':' + WORKFLOW) == current
         and old.source.committed_mode(ROOT, head, WORKFLOW) == '100644',
         'live workflow differs from current Git')
    root = Path(evidence_root).absolute()
    need(root.resolve(strict=True) == root and root.is_dir() and not root.is_relative_to(ROOT),
         'external RAW receipt root required')
    batch, audit, refusals = (retained(root, name, digest) for name, digest in RECEIPTS.items())
    need(old._git('rev-parse', RAW_HEAD + '^{tree}').decode().strip() == RAW_TREE
         and all((v['head'], v['tree']) == (RAW_HEAD, RAW_TREE) for v in (batch, audit, refusals))
         and (batch['status'], batch['passed'], batch['ownerRows']) == ('passed', 22, 25)
         and audit['status'] == 'PASS_RAW_OUTPUT_ONLY_DARWIN_ARM64'
         and audit['signedAuthoritySHA256'] == sha(old.raw.v2._physical_file(old.raw.AUTHORITY)[0])
         and audit['raw']['batchSHA256'] == RECEIPTS['batch/batch-report.json']
         and audit['originalRefusals']['receiptSHA256'] == RECEIPTS['refusals/receipt.json']
         and refusals['status'] == 'PASS_TWO_EXACT_ORIGINAL_REFUSALS_DARWIN_ARM64',
         'historical exact-head RAW receipts differ')
    sources = {row['id']: row for row in table['sources']}
    owners = {row['id']: row['sourceID'] for row in table['owners']}
    batch_rows = {row['sourceID']: row for row in batch['sources']}
    audit_rows = {row['sourceID']: row for row in audit['raw']['rows']}
    need(len(sources) == len(batch_rows) == len(audit_rows) == 22
         and set(sources) == set(batch_rows) == set(audit_rows)
         and len(owners) == 25 and len(refusals['rows']) == 2,
         'complete historical RAW receipt roster required')
    for name, source_row in sources.items():
        observed, batch_row = audit_rows[name], batch_rows[name]
        need(observed['rawSHA256'] == source_row['currentRaw']['sha256']
             and observed['receiptSHA256'] == batch_row['receiptSHA256']
             and sorted(observed['ownerIDs']) == sorted(k for k, v in owners.items() if v == name)
             and batch_row['status'] == 'PASS_RAW_OUTPUT_ONLY' and batch_row['exit'] == 0,
             'historical RAW row differs from signed expectation: ' + name)
    need(old._identity() == (head, tree), 'source changed during unarmed join')
    return dict(schema='compact-vector-source430-v3-successor-unarmed-inputs/v1',
        status='UNARMED_HISTORICAL_RAW_INPUTS', head=head, tree=tree,
        compilerSource69SHA256=source['source69SHA256'], runtimeSources=120,
        historicalPR831=predecessor, currentWorkflow=workflow,
        rawAuthority=dict(subject=authority[0], signature=authority[1], grant='RAW_OUTPUT_EXPECTATIONS_ONLY'),
        historicalRawHead=RAW_HEAD, historicalRawTree=RAW_TREE, historicalRawReceipts=RECEIPTS,
        qualified=False, source430Issued=False, proofExecuted=False, nativeLinuxQualified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-evidence-root', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspect_unarmed(args.raw_evidence_root), sort_keys=True))
