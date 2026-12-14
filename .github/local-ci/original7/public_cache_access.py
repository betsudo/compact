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

"""Make only fresh private Cargo public-source trees readable by worker 501."""
if not __debug__:raise RuntimeError("Assertions required")
import hashlib,json,os,stat,subprocess,sys
from pathlib import Path


def public_sources(cache,normalize=False):
    cache=Path(cache)
    assert cache.is_absolute() and cache.resolve(strict=True)==cache and not cache.is_symlink()
    digest=hashlib.sha256();files=links=changed=total=0
    for relative in ('registry/src','git/checkouts'):
        tree=cache
        for name in Path(relative).parts:
            tree=tree/name
            assert stat.S_ISDIR(tree.lstat().st_mode) and not tree.is_symlink()
        for folder,dirs,names in os.walk(tree,followlinks=False):
            dirs.sort()
            for path in [Path(folder),*(Path(folder)/n for n in sorted(names+dirs))]:
                before=path.lstat();mode=stat.S_IMODE(before.st_mode)
                if stat.S_ISLNK(before.st_mode):
                    lexical=Path(os.path.abspath(path.parent/os.readlink(path)))
                    assert lexical.is_relative_to(cache) and path.resolve(strict=False).is_relative_to(cache),'cache source alias escapes'
                    if path.name in dirs:dirs.remove(path.name)
                    links+=1;continue
                assert stat.S_ISDIR(before.st_mode) or stat.S_ISREG(before.st_mode),'special public cache source'
                directory=stat.S_ISDIR(before.st_mode)
                wanted=mode|0o444|(0o111 if directory or mode&0o111 else 0)
                assert directory or before.st_nlink==1 or wanted==mode,'hard-linked public cache source needs mode change'
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|(os.O_DIRECTORY if directory else 0))
                try:
                    opened=os.fstat(fd)
                    assert (opened.st_dev,opened.st_ino,opened.st_nlink,opened.st_mode)==(before.st_dev,before.st_ino,before.st_nlink,before.st_mode)
                    if not directory:
                        with os.fdopen(fd,'rb',closefd=False)as file:body=hashlib.file_digest(file,'sha256').hexdigest()
                    if normalize and wanted!=mode:os.fchmod(fd,wanted)
                    after=os.fstat(fd)
                    assert (after.st_dev,after.st_ino,after.st_size,after.st_uid,after.st_gid)==(before.st_dev,before.st_ino,before.st_size,before.st_uid,before.st_gid)
                    assert stat.S_IMODE(after.st_mode)==(wanted if normalize else mode)
                    assert after.st_mode&(0o555 if directory else 0o444)==(0o555 if directory else 0o444),'public cache source not readable'
                    assert (path.lstat().st_dev,path.lstat().st_ino)==(before.st_dev,before.st_ino)
                    if not directory:
                        os.lseek(fd,0,os.SEEK_SET)
                        with os.fdopen(fd,'rb',closefd=False)as file:assert hashlib.file_digest(file,'sha256').hexdigest()==body
                        digest.update(json.dumps([str(path.relative_to(cache)),before.st_size,body,bool(mode&0o111)],separators=(',',':')).encode()+b'\n')
                        files+=1;total+=before.st_size
                    changed+=normalize and stat.S_IMODE(after.st_mode)!=mode
                finally:os.close(fd)
    return dict(files=files,bytes=total,symlinksSkipped=links,bodyAndExecutableSHA256=digest.hexdigest()),changed


def main():
    assert sys.platform=='linux'
    if len(sys.argv)==3 and sys.argv[1]=='--verify':
        assert os.geteuid()==501 and os.getegid()==20
        print(json.dumps(public_sources(Path(sys.argv[2]))[0],sort_keys=True));return
    assert len(sys.argv)==2 and os.geteuid()==0
    before,changed=public_sources(Path(sys.argv[1]),normalize=True)
    result=subprocess.run([sys.executable,'-B',__file__,'--verify',sys.argv[1]],user=501,group=20,extra_groups=[],capture_output=True,timeout=240)
    assert result.returncode==0,result.stderr.decode(errors='replace')[-2048:]
    assert json.loads(result.stdout)==before,'worker public source census differs'
    print(json.dumps(dict(status='PRIVATE_PUBLIC_CACHE_SOURCES_READABLE',workerUID=501,workerGID=20,changedModes=changed,**before),sort_keys=True))


if __name__=='__main__':main()
