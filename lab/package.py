"""Stage the tested bundle and audit an allowlisted source archive."""
from pathlib import Path
import shutil,hashlib,sys
from zipfile import ZipFile,ZIP_DEFLATED
root=Path(__file__).resolve().parents[1]
dist=root/'dist'
dist.mkdir(exist_ok=True)
bundle=Path('nAmp.vst3')
src=root/'build/nAmp_artefacts/Release/VST3'/bundle
parts=[Path('Contents/x86_64-win/nAmp.vst3')]+[Path('Contents/Resources')/x for x in
       ['moduleinfo.json','COPYING.txt','LICENSE','THIRD_PARTY_NOTICES.md','VST3-SDK-LICENSE.txt','JUCE-LICENSE.txt','OFL.txt']]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for p in parts:
    dest=dist/bundle/p
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists() or sha(src/p)!=sha(dest):shutil.copyfile(src/p,dest)
    assert sha(dest)==sha(src/p)
if '--stage' in sys.argv:sys.exit(0)
code=['.gitignore','README.md','CMakeLists.txt','LICENSE','COPYING.txt','JUCE-LICENSE.txt',
      'VST3-SDK-LICENSE.txt','THIRD_PARTY_NOTICES.md','assets/Interface.ttf','assets/OFL.txt']
for pat in ['mac/*.sh','mac/*.py','mac/*.md','mac/installer/*.xml','mac/installer/*.swift','mac/installer/*.py',
            'win/*.md','docs/release/*.txt','.github/workflows/*.yml','src/*.h','src/*.cpp','tests/*.cpp','lab/*.py','lab/*.md',
            'docs/*.md','docs/editor.png','docs/*-final.csv','docs/*-v010.csv','docs/v010/*.md','docs/v010/*-final.csv','docs/v010/*.txt','docs/v020/*.md','docs/v020/*.txt','docs/v020/*-final.csv','docs/v030/*.md','docs/v030/*.txt','docs/v030/*-final.csv','docs/v040/*.md','docs/v040/*.txt','docs/v040/*-final.csv','docs/v040/editor.png','docs/pluginval.txt','docs/bench.txt','docs/soak.txt','win/*.iss','win/*.cs','win/*.ps1']:
    code+=sorted(p.relative_to(root).as_posix() for p in root.glob(pat))
windows=dist/'Windows-x64'
windows.mkdir(exist_ok=True)
setup='nAmp-Windows-x64-Setup.exe'
manual='nAmp-Windows-x64-Manual.zip'
source=dist/'nAmp-source.zip'
full=dist/'nAmp-Windows-x64.zip'
juce=dist/'JUCE-9.0.7-source.zip'
guides=['INSTALL.md','Установка.md']
preview=windows/'Preview'
preview.mkdir(exist_ok=True)
for path in guides:shutil.copyfile(root/'win'/path,windows/path)
shutil.copyfile(dist/setup,windows/setup)
shutil.copyfile(root/'docs/editor.png',preview/'nAmp.png')
shutil.copyfile(root/'build/windows-installer/panel.png',preview/'Setup.png')

def archive(dst, entries):
    with ZipFile(dst,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for path,name in entries:z.write(path,name)
    with ZipFile(dst) as z:assert z.testzip() is None

def checksums(directory,items,name):
    (directory/name).write_text(''.join(f'{sha(p)}  {p.relative_to(directory).as_posix()}\n' for p in items),encoding='utf-8')

archive(source,[(root/path,path) for path in code])
archive(windows/manual,[(dist/bundle/p,(bundle/p).as_posix()) for p in parts])
checksums(windows,[windows/manual,windows/setup],'SHA256SUMS')
wrapped=[windows/x for x in [setup,manual,*guides,'Preview/nAmp.png','Preview/Setup.png','SHA256SUMS']]
archive(full,[(p,p.relative_to(windows).as_posix()) for p in wrapped]+[(source,source.name)])
outputs=[source,full,dist/setup,dist/bundle/parts[0],windows/manual]
if juce.exists():outputs.append(juce)
checksums(dist,outputs,'SHA256SUMS.txt')
for p in outputs:print(p.name,p.stat().st_size)
