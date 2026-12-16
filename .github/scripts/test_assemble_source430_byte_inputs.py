# This file is part of Compact.
# Copyright (C) 2026 Midnight Foundation
# SPDX-License-Identifier: Apache-2.0
"""Finite stream/selector refusals; genuine assembly is qualified separately."""
import copy
import io
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import assemble_source430_byte_inputs as assembly


class AssemblyControls(unittest.TestCase):
    def selectors(self):
        rows=[];formats=[];raw={}
        for i in range(75):
            rust=dict(path='historical/%02d.rs'%i,bytes=1,sha256='a'*64)
            rows.append(dict(ordinal=i,original='original/%02d.compact'%i,currentSHA256='b'*64,rust=rust,
                programs=[dict(path='historical/%02d.json'%i,bytes=1,sha256='c'*64)]if i<67 else []))
            formats.append(dict(ordinal=i,bytes=1,sha256='a'*64,rawRust=dict(bytes=2,sha256='d'*64)))
            raw['outputs/fixture-%02d/contract/lib.rs'%i]=dict(path='raw/%02d'%i,bytes=2,sha256='d'*64)
        return dict(entries=rows),formats,raw,dict(rows[42]['rust'],path=assembly.PREFIX+'golden/fixture-42/lib.rs')

    def test_reproduction_and_per_invocation_authority_remain_unset(self):
        value=assembly.reproduction_template()
        self.assertEqual(value,dict(schema=assembly.gate.REPRO_SCHEMA,admissionSHA256=None,historyReproduction=None,context=None))
        self.assertEqual(len(assembly.PER_INVOCATION),7)
        self.assertIn(assembly.PREFIX+'authority/qualification-map.json',assembly.PER_INVOCATION)
        self.assertTrue(all(v is None for v in assembly.gate.ACTIVATION.values()))

    def test_authorized30GiB_reserve_exact_live_and_startup_boundaries(self):
        self.assertEqual(assembly.FREE_FLOOR,30*1024**3)
        for startup,bound in ((False,assembly.FREE_FLOOR),(True,assembly.FREE_FLOOR+assembly.MAX_OUTPUT)):
            with self.subTest(startup=startup):
                with self.assertRaises(ValueError):assembly.require_reserve(bound-1,startup=startup)
                assembly.require_reserve(bound,startup=startup)
                assembly.require_reserve(50*1024**3-1,startup=startup)
        for bad in (True,30.0,'30'):
            with self.assertRaises(ValueError):assembly.require_reserve(bad)

    def test_final_deadline_is_after_serialization_actual_held_close_and_output_flush(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();root=assembly.payload.Root(base);now=[0.0];events=[]
            original_close=root.close
            def close():events.append('close');original_close();now[0]=179.0
            class LateOutput(io.StringIO):
                def write(self,raw):events.append('write');return super().write(raw)
                def flush(self):events.append('flush');now[0]=181.0
            output=LateOutput();result=dict(qualified=False,status='UNARMED')
            with mock.patch.object(root,'close',side_effect=close),mock.patch.object(assembly.time,'monotonic',side_effect=lambda:now[0]):
                with self.assertRaisesRegex(ValueError,'strict final'):assembly.finish_assembly(root,result,0,0,output)
            self.assertEqual(root.held,[]);self.assertEqual(events,['close','write','flush'])
            self.assertIn('UNARMED',output.getvalue())
            # Successful return must likewise leave no later root close or serialization.
            root=assembly.payload.Root(base);output=io.StringIO()
            with mock.patch.object(assembly.time,'monotonic',return_value=179.0):
                self.assertIs(assembly.finish_assembly(root,result,0,0,output),result)
            self.assertEqual(root.held,[])
            root=assembly.payload.Root(base)
            with self.assertRaisesRegex(ValueError,'final assembly byte'):
                assembly.finish_assembly(root,result,0,assembly.MAX_OUTPUT+1,output)
            self.assertEqual(root.held,[])

    def test_late_stdout_is_provisional_until_real_zero_exit(self):
        code="""import io,tempfile
from pathlib import Path
import assemble_source430_byte_inputs as a
with tempfile.TemporaryDirectory()as d:
 root=a.payload.Root(Path(d).resolve())
 class Late(io.TextIOBase):
  def write(self,raw):print(raw,end='');return len(raw)
  def flush(self):a.time.monotonic=lambda:181.0
 a.time.monotonic=lambda:0.0
 a.finish_assembly(root,dict(status='UNARMED',qualified=False),0,0,Late())
"""
        env=dict(os.environ)
        for key in ('PYTHONPATH','PYTHONHOME','PYTHONSTARTUP'):env.pop(key,None)
        result=subprocess.run([sys.executable,'-B','-c',code],cwd=Path(assembly.__file__).parent,env=env,capture_output=True,timeout=30)
        self.assertNotEqual(result.returncode,0)
        self.assertIn(b'UNARMED',result.stdout)
        self.assertIn(b'strict final assembly180s deadline',result.stderr)

    def test_exact75_and67_inherit_every_selector_except_declared42_path(self):
        values=self.selectors();before=copy.deepcopy(values)
        result=assembly.selectors(*values)
        self.assertEqual(len(result['entries']),75);self.assertEqual(sum(len(x['programs'])for x in result['entries']),67)
        self.assertEqual(result['schema'],assembly.gate.SIDECAR_SCHEMA)
        self.assertEqual(values,before)
        for i,row in enumerate(result['entries']):
            self.assertEqual(row['programs'],values[0]['entries'][i]['programs'])
            self.assertEqual(row['rust'],values[3]if i==42 else values[0]['entries'][i]['rust'])

    def test_missing_extra_program_and_raw_or_formatted_drift_refuse(self):
        for mode in ('missing','extra','program','raw','formatted'):
            old,formats,raw,rust=self.selectors()
            if mode=='missing':formats.pop()
            elif mode=='extra':formats.append(dict(formats[0],ordinal=75))
            elif mode=='program':old['entries'][0]['programs']=[]
            elif mode=='raw':raw['outputs/fixture-00/contract/lib.rs']['sha256']='e'*64
            else:formats[0]['sha256']='e'*64
            with self.subTest(mode=mode),self.assertRaises(ValueError):assembly.selectors(old,formats,raw,rust)

    def test_stream_copy_uses_held_parent_and_refuses_body_path_alias_or_existing_output(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();root=assembly.payload.Root(base)
            try:
                body=b'x'*(1024**2+3);target=assembly.pin(assembly.PREFIX+'control.bin',body)
                with mock.patch.object(root,'read',side_effect=AssertionError('uncached stream must not read metadata')):
                    assembly.emit(root,target,io.BytesIO(body))
                self.assertEqual((base/target['path']).read_bytes(),body)
                with self.assertRaises(FileExistsError):assembly.emit(root,target,io.BytesIO(body))
                with self.assertRaises(ValueError):assembly.emit(root,assembly.pin('outside',body),io.BytesIO(body))
                bad=dict(target,path=assembly.PREFIX+'changed.bin')
                with self.assertRaises(ValueError):assembly.emit(root,bad,io.BytesIO(b'y'+body[1:]))
                (base/assembly.PREFIX/'alias').symlink_to(base/assembly.PREFIX,target_is_directory=True)
                with self.assertRaises(OSError):assembly.emit(root,dict(target,path=assembly.PREFIX+'alias/escape'),io.BytesIO(body))
            finally:root.close()

    def test_stream_overrun_and_exact_namespace_barrier_refuse_unowned_extras(self):
        with tempfile.TemporaryDirectory()as d:
            base=Path(d).resolve();root=assembly.payload.Root(base)
            try:
                target=assembly.pin(assembly.PREFIX+'one',b'x')
                with self.assertRaises(ValueError):assembly.emit(root,target,io.BytesIO(b'xy'))
                (base/target['path']).unlink()
                assembly.emit(root,target,io.BytesIO(b'x'))
                self.assertEqual(root.namespace(assembly.PREFIX)[0],{target['path']})
                (base/assembly.PREFIX/'extra').write_bytes(b'extra')
                self.assertNotEqual(root.namespace(assembly.PREFIX)[0],{target['path']})
                self.assertEqual(len(assembly.PER_INVOCATION),len(set(assembly.PER_INVOCATION)))
                self.assertTrue(all(p.startswith(assembly.PREFIX)for p in assembly.PER_INVOCATION))
                self.assertTrue(all(v is None for v in assembly.gate.ACTIVATION.values()))
            finally:root.close()


if __name__=='__main__':unittest.main()
