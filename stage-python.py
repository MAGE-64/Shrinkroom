#!/usr/bin/env python3
"""Stage the official PSF signed package as a private, ARM64 application runtime.
Only the system-linked stdlib extension set is shipped. Optional GUI/network/curses/zstd modules are excluded; no third-party binary dependency."""
from pathlib import Path
import shutil,subprocess as sp,os
here=Path(__file__).resolve().parent
p=here/'work/python-pkg/Python_Framework.pkg/Payload/Versions/3.14'
d=here/'runtime/Python'
assert not d.exists()
(d/'bin').mkdir(parents=True);(d/'lib').mkdir()
def call(*a):sp.run(a,check=True)
def thin(src,dst):
 call('/usr/bin/lipo',str(src),'-thin','arm64','-output',str(dst));dst.chmod(0o755)
def sign(f):call('/usr/bin/codesign','--force','--sign','-',str(f))
thin(p/'Python',d/'Python');thin(p/'Resources/Python.app/Contents/MacOS/Python',d/'bin/python3.14')
call('/usr/bin/install_name_tool','-id','@loader_path/Python',str(d/'Python'))
call('/usr/bin/install_name_tool','-change','/Library/Frameworks/Python.framework/Versions/3.14/Python','@loader_path/../Python',str(d/'bin/python3.14'))
sign(d/'Python');sign(d/'bin/python3.14')
stdlib=d/'lib/python3.14'; shutil.copytree(p/'lib/python3.14',stdlib,ignore=shutil.ignore_patterns('__pycache__','test','tests','config-3.14*','ensurepip','idlelib','tkinter','turtledemo','site-packages','lib-dynload'))
(stdlib/'lib-dynload').mkdir()
excluded=('_curses.','_curses_panel.','_hashlib.','_ssl.','_tkinter.','_zstd.')
for x in sorted((p/'lib/python3.14/lib-dynload').glob('*.so')):
 if x.name.startswith(excluded):continue
 out=stdlib/'lib-dynload'/x.name;thin(x,out);sign(out)
spack=stdlib/'site-packages';spack.mkdir()
shutil.copytree(here/'work/pyyaml-6.0.3/lib/yaml',spack/'yaml',ignore=shutil.ignore_patterns('__pycache__'))
shutil.copy2(here/'source-archives/PyYAML-LICENSE',spack/'PyYAML-LICENSE.txt')
shutil.copy2(here/'work/python-pkg/Resources/License.rtf',d/'PSF-installer-License.rtf')
shutil.copy2(here/'work/python-pkg/Resources/ReadMe.rtf',d/'PSF-installer-ReadMe.rtf')
print('Staged official PSF Python and pure Python PyYAML; excludes optional components with external libraries.')
