# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Synthetic transport controls only; no runtime, policy or native qualification."""
import copy
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace
import time
import unittest
from unittest import mock
import source430_static_transport as transport


class StaticTransportControls(unittest.TestCase):
    def fixture(self,root):
        bodies={};pins=[]
        for key in ('captureIndex','captureAudit','comparisonAudit','source69','formatterAudit','formatterRows'):
            bodies[transport.PREFIX+'observations/'+key+'.json']=b'x'
        for path in transport.gate.OVERRIDES:bodies[transport.PREFIX+'raw/'+path]=b'x'
        for i in range(108-len(bodies)):bodies[transport.PREFIX+'data/%03d'%i]=b'x'
        bodies[transport.gate.SIDECAR]=b'synthetic tracked sidecar\n'
        pins=sorted([transport.assembly.pin(n,b)for n,b in bodies.items()],key=lambda p:p['path'])
        by={p['path']:p for p in pins}
        control=dict(staticFiles=pins,perInvocationFiles=transport.assembly.PER_INVOCATION,currentConsumerSourcesAndRoles=None,
            qualificationPins=None,historicalAdmissionAndNativeSourceV2=None,rootIdentity=None,qualified=False,issued=False)
        template=dict(schema=transport.gate.SCHEMA,rootIdentity=None,historyAdmission=None,qualification=dict.fromkeys(transport.gate.ACTIVATION),
            **{key:by[transport.PREFIX+'observations/'+key+'.json']for key in ('captureIndex','captureAudit','comparisonAudit','source69','formatterAudit','formatterRows')},
            sidecar=by[transport.gate.SIDECAR],overrides={p:by[transport.PREFIX+'raw/'+p]for p in transport.gate.OVERRIDES})
        controls={'controls/assembly-index.json':control,'controls/source430-admission-template.UNARMED.json':template,
                  'controls/reproduction-template.UNARMED.json':transport.assembly.reproduction_template()}
        bodies.update({n:transport.assembly.data(v)for n,v in controls.items()})
        value=dict(staticFiles=pins,controlFiles=sorted([transport.assembly.pin(n,bodies[n])for n in transport.CONTROLS],key=lambda p:p['path']))
        for n,b in bodies.items():
            p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        return value,transport.assembly.data(value),bodies

    def native(self,root,sidecar):
        path=root/transport.gate.SIDECAR;path.parent.mkdir(parents=True);path.write_bytes(sidecar);path.chmod(0o644)
        def git(*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL)
        git('init','-q');git('add','.')
        git('-c','user.name=Control','-c','user.email=control@example.invalid','-c','commit.gpgsign=false','commit','-qm','synthetic tracked sidecar')
        return path

    def packed(self,source,value,index):
        target=io.BytesIO();transport.archive_stream(source,value,index,target,time.monotonic());return target.getvalue()

    def test_deterministic_stream_roundtrip_installs_only108_and_preserves_every_sidecar_state_field(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();source=base/'source';source.mkdir();value,index,bodies=self.fixture(source)
            first=self.packed(source,value,index);self.assertEqual(first,self.packed(source,value,index))
            native=base/'native';native.mkdir();side=self.native(native,bodies[transport.gate.SIDECAR]);state=transport.payload.stamp(side.lstat())
            root=transport.payload.Root(native);controls={}
            try:result=transport.install_stream(root,io.BytesIO(first),index,time.monotonic(),controls_output=controls)
            finally:root.close()
            self.assertEqual(controls,{name:bodies[name]for name in transport.CONTROLS})
            self.assertEqual(result['installed'],108);self.assertFalse(result['sidecarWritten']);self.assertFalse(result['controlsInstalled'])
            self.assertEqual(transport.payload.stamp(side.lstat()),state);self.assertEqual(side.read_bytes(),bodies[transport.gate.SIDECAR])
            self.assertEqual(len([p for p in (native/transport.PREFIX).rglob('*')if p.is_file()]),108)
            self.assertFalse((native/'controls').exists())
            self.assertTrue(all(not(native/p).exists()for p in transport.assembly.PER_INVOCATION))

    def test_index_refuses_extra_missing_duplicate_traversal_alias_and_per_invocation_paths(self):
        with tempfile.TemporaryDirectory()as d:
            value,index,_=self.fixture(Path(d).resolve());transport.index_rows(index)
            for mode in ('extra','missing','duplicate','traversal','per-run','control','boolean'):
                v=copy.deepcopy(value)
                if mode=='extra':v['staticFiles'].append(v['staticFiles'][0])
                elif mode=='missing':v['staticFiles'].pop()
                elif mode=='duplicate':v['staticFiles'][1]=v['staticFiles'][0]
                elif mode=='traversal':v['staticFiles'][0]['path']='../escape'
                elif mode=='per-run':v['staticFiles'][0]['path']=transport.assembly.PER_INVOCATION[0]
                elif mode=='control':v['controlFiles'][0]['path']='controls/extra.json'
                else:v['staticFiles'][0]['bytes']=True
                with self.subTest(mode=mode),self.assertRaises(ValueError):transport.index_rows(transport.assembly.data(v))

    def test_member_body_header_mode_alias_and_trailing_extra_refuse_without_sidecar_writes(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();source=base/'source';source.mkdir();value,index,bodies=self.fixture(source)
            original=gzip.decompress(self.packed(source,value,index))
            with tarfile.open(fileobj=io.BytesIO(original))as t:chosen=t.getmember(sorted(p['path']for p in value['staticFiles']if p['path'].startswith(transport.PREFIX))[0])
            for mode in ('body','mode','symlink','extra','gzip'):
                raw=bytearray(original)
                if mode=='body':raw[chosen.offset_data]^=1
                elif mode in ('mode','symlink'):
                    m=copy.copy(chosen)
                    if mode=='mode':m.mode=0o644
                    else:m.type=tarfile.SYMTYPE;m.linkname='outside'
                    raw[chosen.offset:chosen.offset+512]=m.tobuf(format=tarfile.USTAR_FORMAT)
                elif mode=='extra':raw.extend(b'\0'*512)
                target=io.BytesIO()
                with gzip.GzipFile(filename='',mode='wb',fileobj=target,mtime=0,compresslevel=9)as gz:gz.write(raw)
                archive=bytearray(target.getvalue())
                if mode=='gzip':archive[4]=1
                native=base/mode;native.mkdir();side=self.native(native,bodies[transport.gate.SIDECAR]);state=transport.payload.stamp(side.lstat())
                root=transport.payload.Root(native);controls={}
                try:
                    with self.subTest(mode=mode),self.assertRaises((ValueError,tarfile.TarError)):transport.install_stream(root,io.BytesIO(archive),index,time.monotonic(),controls_output=controls)
                finally:root.close()
                self.assertEqual(controls,{})
                self.assertEqual(transport.payload.stamp(side.lstat()),state)

    def test_existing_untracked_changed_mode_and_alias_sidecar_refuse_before_prefix_creation(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();source=base/'source';source.mkdir();value,index,bodies=self.fixture(source);archive=self.packed(source,value,index)
            for mode in ('mode','body','alias','existing','untracked'):
                native=base/mode;native.mkdir();side=self.native(native,bodies[transport.gate.SIDECAR])
                if mode=='mode':side.chmod(0o444)
                elif mode=='body':side.write_bytes(b'changed')
                elif mode=='alias':side.unlink();side.symlink_to(source/transport.gate.SIDECAR)
                elif mode=='existing':(native/transport.PREFIX).mkdir(parents=True)
                else:
                    subprocess.check_call(['git','-C',str(native),'rm','--cached','--',transport.gate.SIDECAR],stdout=subprocess.DEVNULL)
                    subprocess.check_call(['git','-C',str(native),'-c','user.name=Control','-c','user.email=control@example.invalid','-c','commit.gpgsign=false','commit','-qm','untracked sidecar control'],stdout=subprocess.DEVNULL)
                root=transport.payload.Root(native)
                try:
                    with self.subTest(mode=mode),self.assertRaises((ValueError,OSError)):transport.install_stream(root,io.BytesIO(archive),index,time.monotonic())
                finally:root.close()
                if mode!='existing':self.assertFalse((native/transport.PREFIX).exists())

    def test_missing_or_changed_external_archive_and_index_digests_refuse_before_native_root(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();source=base/'source';source.mkdir();value,index,_=self.fixture(source)
            archive=base/'static.gz';archive.write_bytes(self.packed(source,value,index));index_path=base/'index.json';index_path.write_bytes(index)
            good=dict(root=base/'must-remain-absent',archive=archive,index=index_path,archive_sha256=transport.evidence.digest(archive.read_bytes()),index_sha256=transport.evidence.digest(index))
            for change in (dict(archive_sha256=None),dict(index_sha256=None),dict(archive_sha256='f'*64),dict(index_sha256='f'*64)):
                with self.subTest(change=change),self.assertRaises(ValueError):transport.install(SimpleNamespace(**dict(good,**change)))
                self.assertFalse(good['root'].exists())

    def test_source_body_and_alias_drift_and_late_clock_refuse(self):
        with tempfile.TemporaryDirectory()as d:
            source=Path(d).resolve();value,index,_=self.fixture(source);p=source/value['staticFiles'][0]['path'];p.write_bytes(b'drift')
            with self.assertRaises(ValueError):self.packed(source,value,index)
            p.unlink();p.symlink_to(source/transport.gate.SIDECAR)
            with self.assertRaises((ValueError,OSError)):self.packed(source,value,index)
            with mock.patch.object(transport.time,'monotonic',return_value=181):
                with self.assertRaisesRegex(ValueError,'180s'):transport.tick(0,source)
            self.assertEqual(transport.assembly.FREE_FLOOR,30*1024**3)


if __name__=='__main__':unittest.main()
