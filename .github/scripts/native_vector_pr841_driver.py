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

"""Run the original Vector owners for a separately admitted PR841 epoch.

Run inside an externally bounded, network-none Linux execution environment. This
entrypoint does not issue Source69, arm a proof epoch, or authorize a workflow.
Whole target/output bytes are deferred for independent Data and owned cleanup.
"""
import argparse
import ast
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import tomllib
import traceback

SOURCE69 = 'd2ea6bf0e0cf3ca193da57f176fec353d739d2ee37583009ae7cf6325f5f216f'
PR831_PROFILE='pr831-cohort-v1'
PR841_PROFILE='pr841-runtime120-v1'
PR831_SOURCE69='352ee3b73bef8ba3db222b60b9693f49d7413980df407077e5295eb61ba1ecfc'
CURRENT_SOURCE69='8460b9a651c97b0a65f113aef16211cc3c340d6b5938400ecaa158bf1161f73c'
PR841_REFUSAL = {'path': 'tools/compact-rust-backend/tests/vector-family-current/refusals/refusals-current-v3.json', 'bytes': 1354, 'sha256': 'f0ee8b1f1dca6ac6704ebfd3d0d8daeea8d61e85ede00008e05c98a6e4684559', 'mode': '100644'}
CURRENT_RAW = dict(path='tools/compact-rust-backend/tests/current-readable-raw-v2/manifest.json',
    bytes=1501, sha256='9786b595e1372e9606d3febfb044c1a5626785842ba212e201199ce49a42662b', mode='100644')
# Finite child imports reached by the original product owner at module load.
# Current profile only; their reviewed bodies are held before any child launch.
PR831_CHILD_HELPERS = {
    'tools/compact-rust-backend/check_constant_vector_projection.py': dict(bytes=24598, sha256='26deced7b3ecb55b98294ed4b2a9f414c281174fbd7f5cf18147d2f626f8ef44', mode=0o644),
    'tools/compact-rust-backend/current_extended_sources.py': dict(bytes=15466, sha256='696d2a2c1847c5348e44d5c806d655a1ff6ae1c5dbe14e65a1e22c9059c1ffcd', mode=0o644),
}
# Separately reviewed current imports; the historical PR831 facts stay above.
CURRENT_CHILD_HELPERS = {
    'tools/compact-rust-backend/check_constant_vector_projection.py': dict(bytes=24598, sha256='26deced7b3ecb55b98294ed4b2a9f414c281174fbd7f5cf18147d2f626f8ef44', mode=0o644),
    'tools/compact-rust-backend/current_extended_sources.py': dict(bytes=15120, sha256='fa652bbab1a4acd1ccf9377d387e2a2d4e29cae12e0dea31cc60cbc6b3d4747f', mode=0o644),
}
GENERATOR = 'tools/compact-rust-backend/tests/vector-family-current/legacy-harness/prepare_legacy_harness.py'
EXPECTED = {'product': (25, 32, 1, 124), 'literal': (31, 50, 0, 200)}
GLOBAL_SECONDS = 1800
TARGET_CAP = 4*1024**3
OUTPUT_CAP = 512*1024**2
HOME_CAP = 1024**3

PREFIX = "tools/compact-rust-backend/tests/vector-family-current/legacy-harness/"
# Versioned current-v3 transition only; all frozen 4ccb authority stays exact.
CURRENT_OWNER_PREINVERSE = {'tools/compact-rust-backend/check_stateful_product_vector_widening.py': {'currentBytes': 32171, 'currentSHA256': '6d36e81998cc9acaadc583a9e18db6b7095626d5caef91f8d8b5813b669a3559', 'priorBytes': 31832, 'priorSHA256': 'b8a3a1499e150c9d94f9e1777901631a6bafeee0de054f7fef4906277b565adb'}, 'tools/compact-rust-backend/check_direct_stateful_vector_literal_returns.py': {'currentBytes': 28906, 'currentSHA256': '72a5aae26470e2d2f379f5ae8d48f63e075053b818371a35226a135bb27a350f', 'priorBytes': 28567, 'priorSHA256': '315c1ed4e71ac2af9771f6df4df8309464e6a10f49fba5b70c53452409bc44ad'}}
CURRENT_OWNER_OPTIN = b'    parser.add_argument("--current-readable-raw", action="store_true")\n    args = parser.parse_args()\n    if args.current_readable_raw:\n        import current_readable_raw\n        current_readable_raw.activate(True, os.environ)\n    else:\n        require("COMPACT_CURRENT_READABLE_RAW_EPOCH" not in os.environ,\n                "explicit --current-readable-raw required")\n'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def physical(path):
    path = Path(path).absolute()
    need(path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode), 'canonical ordinary file required')
    return path


def pinned(row):
    need(set(row) == {'path', 'bytes', 'sha256'}, 'whole file pin required')
    path = physical(row['path'])
    need(path.stat().st_size == row['bytes'] and sha(path) == row['sha256'], 'whole file pin mismatch: '+str(path))
    return path


def pin(path):
    path = physical(path)
    return dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path))


def execution_context(mode, head, env, system=None, machine=None, uid=None, event=None, parents=None):
    need(re.fullmatch('[0-9a-f]{40}', head) is not None, 'full execution Git head required')
    system = system or platform.system()
    machine = machine or platform.machine()
    uid = os.geteuid() if uid is None else uid
    need(system == 'Linux' and uid != 0, 'non-root Linux execution required')
    if mode == 'local-linux-arm64':
        need(machine == 'aarch64', 'local ARM64 is not native X64')
        return dict(platform='LOCAL_LINUX_ARM64', native=False, qualified=False)
    need(mode == 'native-linux-x64' and machine == 'x86_64', 'native X64 physical tool target required')
    need(env.get('RUNNER_OS') == 'Linux' and env.get('RUNNER_ARCH') == 'X64', 'native runner identity required')
    event_name=env.get('GITHUB_EVENT_NAME')
    need(event_name in ('pull_request','schedule','workflow_dispatch'), 'supported build-compiler event required')
    need(re.fullmatch('[0-9a-f]{40}',env.get('GITHUB_SHA','')) is not None and env.get('SOURCE_SHA') == head, 'explicit current checkout/producer execution SHA required')
    checkout_role='event_commit'
    pr_head=None;pr_base=None
    if event_name=='pull_request':
        pr_head=(event or {}).get('pull_request',{}).get('head',{}).get('sha')
        need(type(pr_head) is str and re.fullmatch('[0-9a-f]{40}',pr_head) is not None, 'actual PR head identity required')
        pr_base=(event or {}).get('pull_request',{}).get('base',{}).get('sha')
        need(type(pr_base) is str and re.fullmatch('[0-9a-f]{40}',pr_base) is not None, 'actual PR base identity required')
        need(head==env['GITHUB_SHA'] and head!=pr_head and parents==[pr_base,pr_head], 'actual PR merge checkout must have exact [base,head] parents')
        checkout_role='pull_request_merge'
    else:
        need(head==env['GITHUB_SHA'], 'scheduled/manual event commit differs from execution source')
    for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'):
        need(re.fullmatch('[1-9][0-9]*', env.get(key, '')) is not None, 'native run identity required')
    repository = env.get('GITHUB_REPOSITORY', '')
    need(re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository) is not None and all(x not in ('.', '..') for x in repository.split('/')), 'native repository identity required')
    return dict(platform='NATIVE_LINUX_X64', native=True, qualified=False,
                sourceHead=head, eventName=event_name,eventSHA=env['GITHUB_SHA'],prHeadSHA=pr_head,prBaseSHA=pr_base,checkoutRole=checkout_role,
                serviceHeadSHA=pr_head or head,
                repository=repository, runId=env['GITHUB_RUN_ID'], runAttempt=env['GITHUB_RUN_ATTEMPT'],
                nativeIssuerAdmissionRequired=True)


def commit_parents(raw):
    # Raw commit headers preserve ancestry even when checkout is shallow.
    header=raw.split(b'\n\n',1)[0].splitlines()
    need(header and re.fullmatch(b'tree [0-9a-f]{40}',header[0]) is not None,'actual commit header required')
    parents=[]
    for line in header:
        if line.startswith(b'parent '):
            need(re.fullmatch(b'parent [0-9a-f]{40}',line) is not None,'full parent object ID required')
            parents.append(line[7:].decode('ascii'))
    return parents


def fixed_source69(fixed_profile, admitted_source69=None):
    need(fixed_profile in ("d2",PR831_PROFILE,PR841_PROFILE),"explicit fixed native source profile required")
    if fixed_profile == 'd2':
        need(admitted_source69 in (None, SOURCE69), 'd2 cannot select a successor compiler domain')
        return SOURCE69
    if fixed_profile == PR841_PROFILE:
        need(admitted_source69 in (None,CURRENT_SOURCE69),
             'PR841 cannot select historical compiler source')
        return CURRENT_SOURCE69
    need(admitted_source69 in (None, PR831_SOURCE69, CURRENT_SOURCE69),
         'explicit known admitted compiler domain required')
    return PR831_SOURCE69 if admitted_source69 is None else admitted_source69


def admitted_cohort_source69(root, cohort_pin, admission_pin, *, qualification=None):
    """Select only from physically pinned parent admission and closed q shape."""
    def value(row):
        path = pinned(row)
        need(path.stat().st_size <= 4*1024**2, 'bounded cohort/admission metadata required')
        body = path.read_bytes()
        need(len(body) == row['bytes'] and hashlib.sha256(body).hexdigest() == row['sha256'],
             'parsed cohort/admission bytes differ from physical pin')
        return json.loads(body)
    cohort = value(cohort_pin)
    admitted = value(admission_pin)
    if qualification is None:
        # The native closed finder already pins this name and ignores ambient
        # path additions. Ordinary direct preparation uses this same repo role.
        sys.path.insert(0, str(root/'tools/compact-rust-backend'))
        import current_vector_qualification as qualification
    need(qualification.ROOT == root and qualification.PR831_PROFILE == PR831_PROFILE
         and qualification.PR831_SOURCE69 == PR831_SOURCE69
         and qualification.CURRENT_SOURCE69 == CURRENT_SOURCE69
         and qualification.CURRENT_RAW == CURRENT_RAW,
         'closed qualification/compiler domain differs')
    qualification.cohort_shape(cohort)
    need(admitted.get('profile') == PR831_PROFILE and admitted.get('cohortContext') == cohort_pin,
         'native driver context differs from verified parent admission')
    return fixed_source69(PR831_PROFILE, cohort['currentCompilerSource69'])


def admitted_pr841_source69(root, cohort_pin, admission_pin):
    """Require the parent caller's signed-delegation result before owner launch."""
    cohort = json.loads(pinned(cohort_pin).read_bytes())
    admission = json.loads(pinned(admission_pin).read_bytes())
    transfer = json.loads(pinned(admission['source430Transfer']).read_bytes())
    need(cohort.get('schema') == 'fixed-pr841-runtime120-native-cohort/v1'
         and cohort.get('profile') == PR841_PROFILE
         and cohort.get('source69SHA256') == CURRENT_SOURCE69
         and cohort.get('runtime120SHA256') ==
         '1b08e84a9ae17d4886f4879c77d2b8512d18428e614a331a116f87c2afb2e549'
         and cohort.get('counts',{}).get('originalVectorCases') == 56
         and cohort.get('qualified') is False
         and cohort.get('refusalTable') == PR841_REFUSAL
         and set(cohort.get('source430',{})) == {'subject','signature','expectedRoles'}
         and all(cohort['source430'].get(name) == admission.get('source430Authority',{}).get('roles',{}).get(name)
                 for name in ('subject','signature','expectedRoles')),
         'exact PR841 69+120/56 source cohort required')
    need(admission.get('profile') == PR841_PROFILE
         and admission.get('cohortContext') == cohort_pin
         and admission.get('rootGO') is True
         and admission.get('source69SHA256') == CURRENT_SOURCE69
         and admission.get('source430Authority',{}).get('verified') is True
         and transfer.get('schema') ==
             'pr841-source430-cross-job-transfer-receipt/v1'
         and admission.get('delegation',{}).get('verificationMethod') ==
         'GPGV_EXACT_PINNED_PUBLIC_KEYRING',
         'PR841 signed parent/Source430 admission required')
    return CURRENT_SOURCE69


def source69(root,*,fixed_profile="d2",admitted_source69=None):
    expected = fixed_source69(fixed_profile, admitted_source69)
    listed = json.loads(physical(root/'.github/scheme-ci/current.json').read_bytes())['source69']
    need(len(listed) == 69 and len({row['path'] for row in listed}) == 69, 'exact69 compiler source domain')
    rows = []
    for row in listed:
        name = row['path']
        need(not Path(name).is_absolute() and all(part not in ('', '.', '..') for part in name.split('/')), 'confined compiler source role')
        path = physical(root/name)
        need(stat.S_IMODE(path.stat().st_mode) == row['mode'], 'compiler source mode differs')
        rows.append(dict(path=name, bytes=path.stat().st_size, sha256=sha(path)))
    need(canonical(sorted(rows,key=lambda row:row['path'])) == expected, 'actual69 compiler bodies fixed profile required')
    return rows


def size(root):
    total = 0
    for base, dirs, names in os.walk(root, followlinks=False):
        for name in names:
            path = Path(base)/name
            try:
                value = path.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISREG(value.st_mode):
                total += value.st_size
    return total


def tree(root):
    rows = {}
    for path in sorted(root.rglob('*')):
        value = path.lstat()
        need(not stat.S_ISLNK(value.st_mode), 'protected tree alias refused')
        if stat.S_ISREG(value.st_mode):
            rows[str(path)] = dict(bytes=value.st_size, sha256=sha(path), mode=stat.S_IMODE(value.st_mode))
        else:
            need(stat.S_ISDIR(value.st_mode), 'ordinary protected namespace required')
    return rows


def externals(path):
    rows = {}
    for package in tomllib.loads(path.read_text())['package']:
        if package.get('source'):
            key = (package['name'], package['version'], package['source'])
            need(key not in rows, 'duplicate external lock identity')
            rows[key] = package.get('checksum')
    return rows


def validate_lock(root_lock, private_lock):
    original, derived = externals(root_lock), externals(private_lock)
    need(all(key in original and original[key] == value for key, value in derived.items()), 'new/changed external lock identity or checksum')


def select_artifact(path, name, target, machine):
    selected = []
    for line in path.read_text().splitlines():
        if line.startswith('{'):
            row = json.loads(line)
            if row.get('reason') == 'compiler-artifact' and row.get('target', {}).get('name') == name and row.get('executable'):
                selected.append(row)
    need(len(selected) == 1, 'one exact Cargo binary artifact required')
    row = selected[0]
    actual = physical(row['executable'])
    need(actual.is_relative_to(target), 'Cargo executable outside owned target')
    with actual.open('rb') as stream:
        header = stream.read(20)
    need(header[:6] == b'\x7fELF\x02\x01' and int.from_bytes(header[18:20], 'little') == machine, 'actual native-target ELF mismatch')
    return dict(pin(actual), cargoPackageId=row['package_id'], cargoTarget=row['target'], elfMachine=machine)


def validate_owner(receipt, family, head, tree_hash):
    expected = EXPECTED[family]
    need(receipt['status'] == 'legacy_ast_passed' and receipt['head'] == head and receipt['tree'] == tree_hash, 'original owner source/outcome differs')
    need((len(receipt['sources']), receipt['rust_tests'], receipt['pure_routes'], receipt['stateful_routes']) == expected, 'complete unchanged original owner cases/routes required')


class Phases:
    """Existing local phase policy: raw logs first, process-group drain, final caps."""
    def __init__(self, root, output, target, home, env, guard, seconds=GLOBAL_SECONDS):
        self.root, self.output, self.target, self.home = root, output, target, home
        self.env, self.guard = env, guard
        self.deadline = time.monotonic()+seconds
        self.steps = []

    def limits(self):
        need(size(self.target) <= TARGET_CAP and self.output_size() <= OUTPUT_CAP and size(self.home) <= HOME_CAP, 'target4GiB/output512MiB/CargoHome1GiB cap')
        need(shutil.disk_usage(self.output).free >= 30*1024**3, 'user live30GiB floor')
        need(time.monotonic() < self.deadline, 'strict whole1800s deadline')

    def output_size(self):
        return size(self.output)+sum(size(self.output.parent/name) for name in ('tmp','home','harness','owners'))

    def save(self, name, value):
        path = self.output/name
        raw = (json.dumps(value, indent=2)+'\n').encode()
        need(self.output_size()+len(raw)-(path.stat().st_size if path.exists() else 0) <= OUTPUT_CAP, 'receipt/output cap')
        path.write_bytes(raw)

    @staticmethod
    def group_members(pgid):
        if platform.system() != 'Linux':
            # Preserve strict killpg(0) behavior on hosts without Linux procfs.
            try:
                os.killpg(pgid, 0)
            except ProcessLookupError:
                return []
            return [dict(pid=pgid, pgid=pgid, state='unknown')]
        members = []
        for path in Path('/proc').iterdir():
            if not path.name.isdigit():
                continue
            try:
                raw = (path/'stat').read_text()
            except (FileNotFoundError, ProcessLookupError):
                continue  # A process disappearing during enumeration is ordinary.
            end = raw.rfind(')')
            tail = raw[end+2:].split()
            need(end >= 0 and len(tail) >= 20 and raw.split(' ', 1)[0] == path.name,
                 'invalid procfs process identity')
            group = int(tail[2])
            if group == pgid:
                need(len(tail[0]) == 1, 'invalid procfs process state')
                members.append(dict(pid=int(path.name), ppid=int(tail[1]), pgid=group,
                                    state=tail[0], startTicks=int(tail[19])))
        return sorted(members, key=lambda row: row['pid'])

    @staticmethod
    def drain(child, evidence=None, reap_adopted=False):
        evidence = evidence if evidence is not None else {}
        evidence.update(pgid=child.pid, snapshots=[], errors=[])

        def snapshot(stage, record=True):
            try:
                members = Phases.group_members(child.pid)
            except Exception as error:
                evidence['errors'].append(dict(stage=stage, error=repr(error)))
                members = None
            if record:
                evidence['snapshots'].append(dict(stage=stage, members=members))
            return members

        def signal_group(value):
            try:
                os.killpg(child.pid, value)
            except ProcessLookupError:
                pass
            except Exception as error:
                evidence['errors'].append(dict(signal=int(value), error=repr(error)))

        snapshot('before-TERM')
        signal_group(signal.SIGTERM)
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
        snapshot('after-wait')
        signal_group(signal.SIGKILL)
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired as error:
            evidence['errors'].append(dict(stage='wait-after-KILL', error=repr(error)))
        current = snapshot('after-KILL')
        until = time.monotonic()+3
        evidence['reapedAdoptedChildren'] = []
        while True:
            if reap_adopted and child.returncode is not None:
                # Negative PGID selects only this phase's adopted direct children.
                while time.monotonic() < until:
                    try:
                        pid, status = os.waitpid(-child.pid, os.WNOHANG)
                    except ChildProcessError:
                        break
                    except Exception as error:
                        evidence['errors'].append(dict(stage='reap-owned-PGID', error=repr(error)))
                        break
                    if pid == 0:
                        break
                    evidence['reapedAdoptedChildren'].append(dict(pid=pid, waitStatus=status))
                current = snapshot('after-reap', record=False)
            if current is None or not any(reap_adopted or row['state'] != 'Z' for row in current) or time.monotonic() >= until:
                break
            time.sleep(.05)
            current = snapshot('drain-poll', record=False)
        final = snapshot('final')
        need(not evidence['errors'] and final is not None, 'owned process group enumeration/drain failed')
        need(child.returncode is not None and not any(row['state'] != 'Z' for row in final),
             'owned process group remains active')
        need(not reap_adopted or not final, 'owned owner group retains unreaped children')

    def run(self, label, argv, seconds):
        self.guard(); self.limits()
        began = time.monotonic(); limit = min(seconds, self.deadline-began)
        child = None; reason = None; process_group = {}; subreaper = None; libc = None
        stdout, stderr = self.output/(label+'.stdout'), self.output/(label+'.stderr')
        try:
            with stdout.open('xb') as out, stderr.open('xb') as err:
                if platform.system() == 'Linux' and label in ('product-owner', 'literal-owner'):
                    need(os.getpid() != 1, 'owner subreaper must never alter PID1')
                    libc = ctypes.CDLL(None, use_errno=True)
                    previous = ctypes.c_int()
                    need(libc.prctl(37, ctypes.byref(previous), 0, 0, 0) == 0, 'cannot read owner subreaper state')
                    subreaper = previous.value
                    process_group['subreaper'] = dict(previous=subreaper, restored=None)
                    need(libc.prctl(36, 1, 0, 0, 0) == 0, 'cannot enable owner child subreaper')
                child = subprocess.Popen([str(v) for v in argv], cwd=self.root, env=self.env,
                                         stdout=out, stderr=err, start_new_session=True)
                next_scan = began
                while child.poll() is None:
                    need(time.monotonic()-began < limit, 'command/whole deadline')
                    need(stdout.stat().st_size+stderr.stat().st_size <= 64*1024**2, 'stdio64MiB cap')
                    if time.monotonic() >= next_scan:
                        self.limits(); next_scan = time.monotonic()+2
                    time.sleep(.1)
        except BaseException as ex:
            reason = repr(ex)
        finally:
            try:
                if child is not None:
                    try:
                        self.drain(child, process_group, reap_adopted=subreaper is not None)
                    except BaseException as ex:
                        reason = reason or repr(ex)
            finally:
                if subreaper is not None:
                    try:
                        need(libc.prctl(36, subreaper, 0, 0, 0) == 0, 'cannot restore owner subreaper state')
                        restored = ctypes.c_int()
                        need(libc.prctl(37, ctypes.byref(restored), 0, 0, 0) == 0 and restored.value == subreaper,
                             'owner subreaper restoration differs')
                        process_group['subreaper']['restored'] = restored.value
                    except BaseException as ex:
                        process_group['subreaper']['restoreError'] = repr(ex)
                        reason = reason or repr(ex)
        row = dict(label=label, argv=[str(v) for v in argv], exit=None if child is None else child.returncode,
                   seconds=time.monotonic()-began, reason=reason, processGroup=process_group, stdout=pin(stdout), stderr=pin(stderr))
        self.steps.append(row); self.save('commands.json', self.steps)
        need(reason is None and child is not None and child.returncode == 0 and row['seconds'] < limit, 'bounded phase failed: '+label)
        self.guard(); self.limits()
        return stdout


class CurrentChildHelpers:
    """Two exact PR831 imports, held through the original owner's final guard."""
    @staticmethod
    def stamp(value):
        return (value.st_dev,value.st_ino,value.st_uid,value.st_gid,value.st_mode,
                value.st_nlink,value.st_size,value.st_mtime_ns,value.st_ctime_ns)

    def __init__(self, staging, *, fixed_profile='d2', admitted_source69=None):
        need(fixed_profile in ('d2',PR831_PROFILE,PR841_PROFILE), 'explicit child-helper profile required')
        epoch = fixed_source69(fixed_profile, admitted_source69)
        self.root=staging.root; self.held=[]
        if fixed_profile=='d2':return
        self.pins = CURRENT_CHILD_HELPERS if epoch == CURRENT_SOURCE69 else PR831_CHILD_HELPERS
        need(type(self.pins) is dict and set(self.pins)=={
            'tools/compact-rust-backend/check_constant_vector_projection.py',
            'tools/compact-rust-backend/current_extended_sources.py'}, 'exact two current child imports required')
        need(all(type(pin) is dict and set(pin) == {'bytes', 'sha256', 'mode'}
                 and type(pin['bytes']) is int and pin['bytes'] > 0
                 and type(pin['sha256']) is str and re.fullmatch('[0-9a-f]{64}', pin['sha256'])
                 and pin['mode'] == 0o644 for pin in self.pins.values()),
             'current compiler child helpers UNBOUND')
        try:
            for name,pin in self.pins.items():
                parent,leaf,chain,opened=self.root.parent(name)
                fd=None
                try:
                    fd=os.open(leaf,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=parent)
                    observed=os.fstat(fd)
                    need(stat.S_ISREG(observed.st_mode) and observed.st_size==pin['bytes']
                         and stat.S_IMODE(observed.st_mode)==pin['mode'], 'reviewed current child helper differs: '+name)
                    body,state=self.root.read(name)
                    need(len(body)==pin['bytes'] and hashlib.sha256(body).hexdigest()==pin['sha256']
                         and stat.S_IMODE(state[4])==pin['mode']
                         and self.stamp(os.fstat(fd))==state, 'reviewed current child helper differs: '+name)
                    self.held.append((name,fd,parent,leaf,chain,opened,state))
                except BaseException:
                    if fd is not None:os.close(fd)
                    for value in reversed(opened):os.close(value)
                    raise
            self.check()
        except BaseException:
            self.close();raise

    def check(self):
        for name,fd,parent,leaf,chain,opened,state in self.held:
            self.root.check_parent(chain)
            need(self.stamp(os.fstat(fd))==self.stamp(os.stat(leaf,dir_fd=parent,follow_symlinks=False))==state,
                 'held current child helper rebound: '+name)
            self.root.read(name,state)
            self.root.check_parent(chain)

    def close(self):
        for name,fd,parent,leaf,chain,opened,state in reversed(self.held):
            os.close(fd)
            for value in reversed(opened):os.close(value)
        self.held=[]


def main(argv=None):
    need(__debug__, 'optimized Python refused')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source-root', required=True, type=Path)
    ap.add_argument('--fixed-profile',choices=(PR841_PROFILE,),required=True)
    ap.add_argument('--inputs', required=True, type=Path)
    ap.add_argument('--inputs-sha256', required=True)
    ap.add_argument('--output', required=True, type=Path)
    ap.add_argument('--deadline-unix',type=float,help='optional outer operational deadline; cannot extend1800s')
    args = ap.parse_args(argv)
    root = args.source_root.absolute(); out = args.output.absolute()
    need(root.resolve(strict=True) == root and out.parent.resolve(strict=True) == out.parent and not out.exists() and not out.is_symlink(), 'physical source and new external output required')
    inputs_path = physical(args.inputs)
    need(inputs_path.stat().st_size <= 4*1024**2 and sha(inputs_path) == args.inputs_sha256, 'bounded externally pinned inputs required')
    config = json.loads(inputs_path.read_bytes())
    current=True
    compiler_source69 = fixed_source69(args.fixed_profile)
    need(set(config) == ({'profile','cohortContext'}if current else set())|{'schema','head','tree','mode','scheme','publicRecipe','tsRuntime','software','cargoHome','actorPeer','admission','planSHA256','toolPath','rustupHome'}, 'exact driver inputs required')
    need(config['schema'] == 'pr841-private-scope76-driver-inputs/v1', 'explicit PR841 driver input schema')
    if current:
        need(config['profile']==PR841_PROFILE and config['mode']=='native-linux-x64','explicit PR841 native successor profile required')
        compiler_source69 = admitted_pr841_source69(root, config['cohortContext'], config['admission'])
    need(re.fullmatch('[0-9a-f]{40}',config['tree']) is not None and re.fullmatch('[0-9a-f]{64}',config['planSHA256']) is not None, 'exact tree/externally admitted plan required')
    event_pin=None;event=None
    if config['mode']=='native-linux-x64':
        event_path=physical(os.environ.get('GITHUB_EVENT_PATH',''))
        need(event_path.stat().st_size<=4*1024**2,'bounded genuine event payload required')
        event_pin=pin(event_path);event=json.loads(event_path.read_bytes())
    for key in ('scheme','publicRecipe','actorPeer','admission'):
        pinned(config[key])
    need(type(config['software']) is list and config['software'] and len({row['path'] for row in config['software']})==len(config['software']), 'complete unique externally pinned software roles required')
    for row in config['software']:
        pinned(row)
    runtime = Path(config['tsRuntime']).absolute(); home = Path(config['cargoHome']).absolute()
    rustup_home = Path(config['rustupHome']).absolute()
    need(rustup_home.resolve(strict=True) == rustup_home and rustup_home.is_dir(), 'physical Rust1.99 toolchain home required')
    need(runtime.resolve(strict=True) == runtime and home.resolve(strict=True) == home, 'actual runtime/CargoHome required')
    need(os.environ.get('PATH')==config['toolPath'],'parent and child use same explicit tool PATH')
    env = dict(PATH=config['toolPath'], HOME=str(out/'home'), TMPDIR=str(out/'tmp'), CARGO_HOME=str(home), CARGO_TARGET_DIR=str(out/'target'),
               RUSTUP_HOME=str(rustup_home), RUSTUP_TOOLCHAIN='1.99.0', CARGO_BUILD_JOBS='2', CARGO_INCREMENTAL='0', CARGO_NET_OFFLINE='true', CARGO_PROFILE_DEV_DEBUG='0',
               CARGO_PROFILE_TEST_DEBUG='0', CARGO_CACHE_AUTO_CLEAN_FREQUENCY='never', CARGO_TERM_COLOR='never', PYTHONDONTWRITEBYTECODE='1',
               GIT_OPTIONAL_LOCKS='0', GIT_CONFIG_COUNT='2', GIT_CONFIG_KEY_0='safe.directory', GIT_CONFIG_VALUE_0=str(root),
               GIT_CONFIG_KEY_1='core.preloadIndex', GIT_CONFIG_VALUE_1='false')
    def git(*values):
        return subprocess.check_output(['git', '--no-optional-locks', *values], cwd=root, env=env, timeout=20)
    parents=None
    if config['mode']=='native-linux-x64' and os.environ.get('GITHUB_EVENT_NAME')=='pull_request':
        need(git('rev-parse','HEAD').decode().strip()==config['head'],'actual checked-out merge commit required')
        parents=commit_parents(git('cat-file','-p','HEAD'))
    execution = execution_context(config['mode'],config['head'],os.environ,event=event,parents=parents)
    if out.is_relative_to(root):
        prefix=root/'target/current-vector-qualification'
        need(out.parent==prefix and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,127}',out.name) is not None, 'only exact ignored qualification invocation output allowed')
        need(subprocess.run(['git','check-ignore','-q','--',str(out.relative_to(root))],cwd=root,env=env,timeout=20).returncode==0,'qualification output must already be ignored')
    else:
        need(config['mode']=='local-linux-arm64','native evidence must be ROOT/target relative')
    def source():
        need(git('rev-parse','HEAD').decode().strip() == config['head'] and git('rev-parse','HEAD^{tree}').decode().strip() == config['tree'] and not git('status','--porcelain'), 'actual clean source head/tree required')
        rows = {}
        for name in git('ls-files','-z').split(b'\0'):
            if name:
                path = root/os.fsdecode(name); value = path.lstat()
                rows[os.fsdecode(name)] = dict(link=os.readlink(path)) if stat.S_ISLNK(value.st_mode) else dict(pin(path),mode=stat.S_IMODE(value.st_mode))
        return rows
    out.mkdir(mode=0o700)
    evidence = out/'evidence'; evidence.mkdir(); target = out/'target'; target.mkdir()
    for name in ('home','tmp','owners'):
        (out/name).mkdir()
    ledger = root/'.github/local-ci/original7/resource_ledger.py'
    def record(action):
        for path in (out,target):
            command=[sys.executable,'-B',str(ledger),'--owner','native-vector-legacy-'+config['head'][:12], '--ledger-dir',str(evidence/'iteration-resources'),action,'--kind','target','--path',str(path)] if action=='add' else [sys.executable,'-B',str(ledger),'--owner','native-vector-legacy-'+config['head'][:12],'--ledger-dir',str(evidence/'iteration-resources'),'defer','--path',str(path),'--reason','Whole fresh tools/source/target/owner outputs retained for independent Data and exact cleanup']
            subprocess.run(command,check=True,capture_output=True,timeout=10)
    record('add')
    staging_path=root/'.github/scripts/current_vector_owner_staging.py'
    spec=importlib.util.spec_from_file_location('current_vector_owner_staging',staging_path)
    staging_module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=staging_module;spec.loader.exec_module(staging_module)
    try:
        staging=staging_module.prepare(root,evidence,required=config['mode']=='native-linux-x64')
    except BaseException as ex:
        (evidence/'preparation-failure.json').write_text(json.dumps(dict(error=repr(ex),status='FAILED_RETAINED',qualified=False))+'\n')
        record('defer')
        return 1
    try:
        before_source = source(); before_runtime = tree(runtime); before_compiler_source = source69(root,fixed_profile=args.fixed_profile,admitted_source69=compiler_source69)
        need(len(before_runtime)==437,'complete authenticated437-file TypeScript runtime required')
    except BaseException as ex:
        (evidence/'preparation-failure.json').write_text(json.dumps(dict(error=repr(ex),status='FAILED_RETAINED',qualified=False))+'\n')
        try:staging.close()
        finally:record('defer')
        return 1
    child_helpers=None
    def guard():
        staging.check()
        if child_helpers is not None:child_helpers.check()
        need(source() == before_source and tree(runtime) == before_runtime and sha(inputs_path) == args.inputs_sha256, 'source/runtime/inputs changed')
        if event_pin is not None:
            pinned(event_pin)
        for key in ('scheme','publicRecipe','actorPeer','admission'):
            pinned(config[key])
        for row in config['software']:
            pinned(row)
    remaining=GLOBAL_SECONDS if args.deadline_unix is None else min(GLOBAL_SECONDS,args.deadline_unix-time.time())
    need(remaining>0,'outer deadline exhausted before build/owners')
    phases = Phases(root,evidence,target,home,env,guard,seconds=remaining)
    result = dict(status='FAILED_RETAINED', qualified=False, source69Issued=False, nativeQualification=False, execution=execution,
                  sourceHead=config['head'],sourceTree=config['tree'],eventPayload=event_pin,staging=staging.receipt,error=None, ownerResults=[])
    try:
        if current:
            child_helpers=CurrentChildHelpers(staging,fixed_profile=args.fixed_profile,admitted_source69=compiler_source69)
            phases.save('child-helper-bindings.json',child_helpers.pins)
        phases.save('source-before.json',before_source); phases.save('runtime-before.json',before_runtime)
        if current:result.update(profile=PR841_PROFILE,cohortContext=config['cohortContext'])
        phases.save('source69-before.json',before_compiler_source); phases.save('software-before.json',config['software'])
        rust_version=phases.run('rustc-version',['rustc','+1.99.0','-vV'],30).read_text()
        cargo_version=phases.run('cargo-version',['cargo','+1.99.0','--version'],30).read_text()
        expected_host='aarch64-unknown-linux-gnu' if execution['platform']=='LOCAL_LINUX_ARM64' else 'x86_64-unknown-linux-gnu'
        need(rust_version.startswith('rustc 1.99.0 ') and ('host: '+expected_host+'\n') in rust_version and cargo_version.startswith('cargo 1.99.0 '),'actual Rust1.99 host tools required')
        phases.run('node-version',['node','--version'],30)
        tmp_probe=out/'tmp/executable-probe';tmp_probe.write_text('#!/bin/sh\nexit 0\n');tmp_probe.chmod(0o700)
        phases.run('tmp-executable',[tmp_probe],10)
        harness = out/'harness'
        phases.run('materialize',[sys.executable,'-B',str(root/'.github/scripts/native_vector_legacy.py'),'--prepare-current-harness','--source-root',root,'--expected-head',config['head'],'--expected-tree',config['tree'],'--output',harness],120)
        # Private metadata may adapt the copied workspace lock; every external identity stays authoritative.
        shutil.copyfile(root/'Cargo.lock',harness/'build/Cargo.lock')
        manifest = harness/'build/Cargo.toml'
        bridge_metadata = phases.run('bridge-metadata',['cargo','+1.99.0','metadata','--offline','--manifest-path',manifest,'--format-version','1'],120)
        value = json.loads(bridge_metadata.read_bytes())
        need({p['manifest_path'] for p in value['packages'] if p.get('source') is None} == {str(manifest),str(root/'tools/compact-rust-backend/Cargo.toml')}, 'exact local bridge/backend metadata roots')
        validate_lock(root/'Cargo.lock',harness/'build/Cargo.lock')
        backend_metadata = phases.run('backend-metadata',['cargo','+1.99.0','metadata','--locked','--offline','--manifest-path',root/'tools/compact-rust-backend/Cargo.toml','--format-version','1'],120)
        paths = {}
        for label,arguments,name in [('bridge',['--manifest-path',manifest],'compact-vector-legacy-ast-sdk-qualifier'),('stdinEmitter',['--manifest-path',root/'tools/compact-rust-backend/Cargo.toml','-p','compact-rust-backend','--bin','compact-rust-backend'],'compact-rust-backend')]:
            stdout = phases.run('build-bridge' if label=='bridge' else 'build-stdin',['cargo','+1.99.0','build','--locked','--offline',*arguments,'--message-format=json'],600)
            paths[label] = select_artifact(stdout,name,target,183 if execution['platform']=='LOCAL_LINUX_ARM64' else 62)
        # The maintained context module owns the exact v3 current-source/receipt contracts.
        helper_path = root/'tools/compact-rust-backend/scope76_current_context.py'
        spec = importlib.util.spec_from_file_location('scope76_current_context',helper_path)
        helper = importlib.util.module_from_spec(spec); sys.modules[spec.name]=helper
        sys.path.insert(0,str(root/'tools/compact-rust-backend'));spec.loader.exec_module(helper)
        receipt_path = evidence/'fresh-build-receipt.json'
        commands = [dict(label=row['label'],command=row['argv'],cwd=str(root),exit=row['exit'],stdout=Path(row['stdout']['path']),stderr=Path(row['stderr']['path'])) for row in phases.steps]
        helper.build_receipt(root,harness,config['head'],config['tree'],pinned(config['publicRecipe']),pinned(config['scheme']),commands,
                dict(bridge=bridge_metadata,backend=backend_metadata),{key:Path(row['path']) for key,row in paths.items()},receipt_path)
        phases.limits()
        transport=evidence/'artifacts';transport.mkdir()
        for role,row in paths.items():
            destination=transport/role;shutil.copyfile(Path(row['path']),destination)
            need(sha(destination)==row['sha256'],'retained Cargo artifact copy differs')
        phases.save('retained-artifacts.json',{role:pin(transport/role) for role in paths});phases.limits()
        for family in ('product','literal'):
            owner_output = out/'owners'/family
            context = helper.fresh_context(root,harness,owner_output,config['head'],config['tree'],receipt_path,
                    pinned(config['publicRecipe']),pinned(config['scheme']),runtime,pinned(config['admission']),pinned(config['actorPeer']),config['planSHA256'],public_recipe=pinned(config['publicRecipe']))
            context_path = evidence/(family+'-context.json'); phases.save(context_path.name,context)
            phases.run(family+'-owner',[sys.executable,'-B',harness/'owners'/(family+'.py'),'--original-compiler-receipt',pinned(config['publicRecipe']),'--legacy-tools',context_path,'--ts-runtime',runtime,'--output',owner_output],900)
            receipt = json.loads((owner_output/'receipt.json').read_bytes())
            validate_owner(receipt,family,config['head'],config['tree'])
            result['ownerResults'].append(dict(family=family,receipt=pin(owner_output/'receipt.json')))
        guard(); phases.limits(); result['status']='BOTH_ORIGINAL_SCOPE76_OWNERS_PASSED_NOT_ADMITTED'
    except BaseException as ex:
        result['error']=repr(ex); (evidence/'traceback.txt').write_text(traceback.format_exc())
    finally:
        # Preserve every raw body before any interpretation; target remains whole for Data.
        index={}
        for path in sorted(target.rglob('*')):
            if path.is_file() and (path.suffix=='.d' or '.fingerprint' in path.parts):
                index[str(path.relative_to(target))]=dict(pin(path),mode=stat.S_IMODE(path.stat().st_mode))
        phases.save('raw-target-custody-index.json',index)
        result.update(wholeTargetRetained=True,wholeOwnerOutputsRetained=True,targetBytes=size(target),evidenceBytes=size(evidence),ownedOutputBytes=phases.output_size())
        phases.save('result.json',result)
        try:
            record('defer'); guard(); phases.limits()
        except BaseException as ex:
            result.update(status='FAILED_RETAINED',error=result['error'] or repr(ex)); phases.save('result.json',result)
        if result['status']=='BOTH_ORIGINAL_SCOPE76_OWNERS_PASSED_NOT_ADMITTED':
            phases.save('result.json',result)
            try:
                guard();phases.limits()
            except BaseException as ex:
                result.update(status='FAILED_RETAINED',error=repr(ex)); phases.save('result.json',result)
        try:
            try:
                if child_helpers is not None:child_helpers.check()
            finally:
                if child_helpers is not None:child_helpers.close()
                staging.close()
            phases.limits()
        except BaseException as ex:
            result.update(status='FAILED_RETAINED',error=result['error'] or repr(ex));phases.save('result.json',result)
    try:
        text=json.dumps(result,indent=2)
        phases.limits()
        print(text,flush=True)
        phases.limits()
    except BaseException as ex:
        result.update(status='FAILED_RETAINED',error=result['error'] or repr(ex))
        phases.save('result.json',result)
        return 1
    return 0 if result['status']=='BOTH_ORIGINAL_SCOPE76_OWNERS_PASSED_NOT_ADMITTED' else 1


def current_owner_before_raw(actual, source):
    """One reviewed two-owner transition, before the immutable routing inverse."""
    row = CURRENT_OWNER_PREINVERSE.get(source)
    need(row is not None, "Source outside exact two-owner current-v3 preinverse")
    need(type(actual) is bytes and len(actual) == row["currentBytes"]
            and hashlib.sha256(actual).hexdigest() == row["currentSHA256"],
            "whole current-v3 owner body differs from preinverse authority")
    need(actual.count(CURRENT_OWNER_OPTIN) == 1, "exact current-v3 owner opt-in block required")
    prior = actual.replace(CURRENT_OWNER_OPTIN, b"    args = parser.parse_args()\n", 1)
    need(len(prior) == row["priorBytes"]
            and hashlib.sha256(prior).hexdigest() == row["priorSHA256"],
            "whole prior-routing owner differs after exact opt-in preinverse")
    return prior


def _frozen_legacy_kernel(root, hold):
    """Load only the unchanged whole-byte pinned derivation kernel as a library."""
    generator = Path(root) / PREFIX / "prepare_legacy_harness.py"
    pin, body = hold.file(generator, dict(path=str(generator), bytes=10065,
        sha256="ff8d7cf27446740abefc2e52992668158c762e4671223f487505f6b467f5be7c", mode=0o644), body=True)
    data_path = generator.with_name("derivation.json")
    data_pin, data_body = hold.file(data_path, dict(path=str(data_path), bytes=207878,
        sha256="7cbd29f7fae2067d45665ca84b81071f76cceac43738c1b13e5d8e01b5254128", mode=0o644), body=True)
    namespace = {"__name__": "scope76_frozen_derivation_kernel", "__file__": str(generator)}
    exec(compile(body, str(generator), "exec", dont_inherit=True), namespace)
    need(namespace["DATA_SHA256"] == data_pin["sha256"], "frozen kernel/data authority differs")
    data = json.loads(data_body)
    need(data["schema"] == "finite-source-derived-legacy-vector-harness/v1"
            and len(data["specs"]) == 3 and len(data["scope"]["entries"]) == 76,
            "complete unchanged legacy derivation/scope required")
    return data, namespace["derive"], data_pin



def _frozen_current_context(root):
    """Read the one unchanged 4ccb helper with a bounded descriptor before execution."""
    path = physical(Path(root) / "tools/compact-rust-backend/scope76_current_context.py")
    before = path.lstat()
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                           value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    need(before.st_size == 18437 and stat.S_IMODE(before.st_mode) == 0o644,
         "unchanged whole 4ccb current-context helper required before loading")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        need(stamp(os.fstat(fd)) == stamp(before), "frozen context helper rebound")
        chunks, count = [], 0
        while chunk := os.read(fd, min(65536, 18438 - count)):
            count += len(chunk)
            need(count <= 18437, "frozen context helper grew during read")
            chunks.append(chunk)
        body = b"".join(chunks)
        need(count == 18437 and stamp(os.fstat(fd)) == stamp(path.lstat()) == stamp(before),
             "frozen context helper changed during read")
    finally:
        os.close(fd)
    need(hashlib.sha256(body).hexdigest() == "d4824da00e1a705d31f9cdec4025221ac436340164684dbb1559e2f16c46decc",
         "unchanged whole 4ccb current-context helper required before loading")
    spec = importlib.util.spec_from_file_location("scope76_frozen_current_context", path)
    context = importlib.util.module_from_spec(spec)
    exec(compile(body, str(path), "exec", dont_inherit=True), context.__dict__)
    return context


def _prepare_current_bodies(root, output, hold):
    """Finite read-only construction; no Git identity or native admission is issued."""
    data, derive, data_pin = _frozen_legacy_kernel(root, hold)
    prepared, receipts = {}, []
    def read(path):
        return hold.file(path, body=True)[1]
    for spec in data["specs"]:
        actual = read(root / spec["source"])
        original = actual
        inverse = data["currentRoutingInverse"].get(spec["source"])
        transition = None
        if inverse is not None:
            original = current_owner_before_raw(actual, spec["source"])
            transition = dict(schema="scope76-current-owner-preinverse/v1",
                              **CURRENT_OWNER_PREINVERSE[spec["source"]])
            need(hashlib.sha256(original).hexdigest() == inverse["currentSHA256"],
                    "prior owner routing differs from exact frozen inverse authority")
            text = original.decode()
            for edit in reversed(inverse["edits"]):
                need(text[edit["start"]:edit["end"]] == edit["old"], "current-routing inverse premise differs")
                text = text[:edit["start"]] + edit["new"] + text[edit["end"]:]
            original = text.encode()
            need(hashlib.sha256(original).hexdigest() == inverse["canonicalSHA256"],
                    "canonical whole original owner inverse differs")
        template = derive(original, spec)
        text = template.replace("@@BIN_SUPPORT@@", str(root / "tools/compact-rust-backend/src/bin_support").replace("\\", "\\\\").replace('"', '\\"'))
        text = text.replace("@@ROOT_PY@@", repr(str(root))).replace("@@PYROOT_PY@@", repr(str(root / "tools/compact-rust-backend")))
        need("@@" not in text, "unexpanded private harness path")
        if spec["kind"] == "owner":
            ast.parse(text)
        prepared[spec["output"]] = text.encode()
        receipts.append(dict(source=spec["source"], wholeSHA256=hashlib.sha256(original).hexdigest(),
            templateSHA256=hashlib.sha256(template.encode()).hexdigest(), output=spec["output"],
            materializedSHA256=hashlib.sha256(text.encode()).hexdigest(), wholeInverseExact=True,
            actualOwnerSHA256=hashlib.sha256(actual).hexdigest(), currentRoutingInverseExact=inverse is not None,
            currentOwnerPreinverse=transition))
    scope = data["materializedScopeBytes"].encode()
    need(hashlib.sha256(scope).hexdigest() == data["scopeSHA256"] and json.loads(scope) == data["scope"],
            "fixed76 scope changed")
    for row in data["scope"]["entries"]:
        if row["kind"] not in ("original", "frontend-refusal"):
            continue
        actual = read(root / row["path"])
        need(len(actual) == row["bytes"] and hashlib.sha256(actual).hexdigest() == row["sha256"],
                "original legacy source changed")
        if row["kind"] == "original":
            ir = root / "tools/compact-rust-backend/tests" / row["family"] / "goldens" / row["name"] / "source-ir.json"
            need(hashlib.sha256(read(ir)).hexdigest() == row["irSHA256"], "original whole legacy IR changed")
        elif "historicalLicense" in row:
            license = row["historicalLicense"]
            raw = read(root / license["rawPath"])
            need(hashlib.sha256(raw).hexdigest() == license["historicalSHA256"] and actual.startswith(raw)
                    and hashlib.sha256(actual[len(raw):]).hexdigest() == license["suffixSHA256"],
                    "exact original negative raw/license transport changed")
            need(hashlib.sha256(read(root / license["manifestPath"])).hexdigest() == license["manifestSHA256"]
                    and hashlib.sha256(read(root / license["helperPath"])).hexdigest() == license["helperSHA256"],
                    "original negative license law context changed")
    prepared["bridge/scope.json"] = scope
    cargo = data["bridgeCargoTemplate"].replace('ROOT/tools/compact-rust-backend/tests/vector-family-current/legacy-bridge/main.rs', str(output / "bridge/main.rs")).replace("ROOT/tools/compact-rust-backend", str(root / "tools/compact-rust-backend"))
    need("ROOT/" not in cargo, "unexpanded private Cargo path")
    prepared["build/Cargo.toml"] = cargo.encode()
    return prepared, receipts, data_pin


def prepare_current_harness(root, head, tree, output):
    """Explicit current-v3 materialization; defaults retain the frozen generator."""
    need(__debug__, "qualification preparation requires assertions enabled")
    root, output = Path(root).absolute(), Path(output).absolute()
    need(root.resolve(strict=True) == root and not output.exists() and not output.is_symlink()
            and output.parent.resolve(strict=True) == output.parent,
            "physical source and new exclusive private output required")
    if output.is_relative_to(root):
        prefix = root / "target/current-vector-qualification"
        relative = output.relative_to(prefix) if output.is_relative_to(prefix) else None
        need(relative is not None and len(relative.parts) == 2 and relative.parts[-1] == "harness"
                and subprocess.run(["git", "-C", str(root), "check-ignore", "-q", str(output)]).returncode == 0,
                "only explicit v3 ignored target invocation/harness may be inside source")
    context = _frozen_current_context(root)
    identity = context.identity
    hold = context.Snapshot()
    context_path = root / "tools/compact-rust-backend/scope76_current_context.py"
    hold.file(context_path, dict(path=str(context_path), bytes=18437,
              sha256="d4824da00e1a705d31f9cdec4025221ac436340164684dbb1559e2f16c46decc", mode=0o644))
    adapter = root / ".github/scripts/native_vector_legacy.py"
    need(Path(__file__).resolve(strict=True) == adapter, "actual current Root adapter required")
    adapter_pin = hold.file(adapter)
    need(identity(root) == (head, tree), "actual bound clean source HEAD/tree required")
    prepared, receipts, data_pin = _prepare_current_bodies(root, output, hold)
    hold.final()
    need(identity(root) == (head, tree), "actual clean source changed before materialization")
    output.mkdir()
    for relative, payload in prepared.items():
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(payload)
    receipt = dict(schema="private-source-derived-legacy-harness/v1", status="MATERIALIZED_ONLY_NOT_BUILT_OR_EXECUTED",
        sourceHead=head, sourceTree=tree, sourceRoot=str(root), harnessRoot=str(output), derivationSHA256=data_pin["sha256"],
        inverses=receipts, files={p: dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest()) for p,b in prepared.items()},
        currentMaterializer=dict(schema="scope76-current-owner-preinverse/v1", adapter=adapter_pin),
        scope="Genuine current production source-derived legacy originalAST tool; no public CLI/profile/Source/SDK/runtime/proof qualification.")
    with (output / "derivation-receipt.json").open("x") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
    hold.final()
    need(identity(root) == (head, tree), "product source changed during harness preparation; preserve evidence")
    return receipt


def _prepare_current_main(argv):
    parser = argparse.ArgumentParser(description="Explicit versioned current-v3 Scope76 materialization")
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--expected-tree", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    receipt = prepare_current_harness(args.source_root, args.expected_head, args.expected_tree, args.output)
    print(json.dumps(dict(status=receipt["status"], files=len(receipt["files"]))))
    return 0


if __name__ == '__main__':
    if sys.argv[1:2] == ['--prepare-current-harness']:
        raise SystemExit(_prepare_current_main(sys.argv[2:]))
    raise SystemExit(main())
