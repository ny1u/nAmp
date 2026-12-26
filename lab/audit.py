"""Cross-check both archives against the workspace, resources and release hashes."""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import re,subprocess
root=Path(__file__).resolve().parents[1]
dist=root/'dist'
files=set(subprocess.check_output(['git','-c','safe.directory='+root.as_posix(),'ls-files','-co','--exclude-standard','-z'],cwd=root).decode().split('\0'))-{''}
windows=dist/'Windows-x64'
manual='nAmp-Windows-x64-Manual.zip'
setup='nAmp-Windows-x64-Setup.exe'
with ZipFile(windows/manual) as payload, ZipFile(dist/'nAmp-source.zip') as src, ZipFile(dist/'nAmp-Windows-x64.zip') as win:
    assert not src.testzip() and not win.testzip()
    assert set(src.namelist())==files and len(src.namelist())==len(files),files^set(src.namelist())
    parts={p.relative_to(dist).as_posix() for p in (dist/'nAmp.vst3').rglob('*') if p.is_file()}
    assert len(parts)==8 and set(payload.namelist())==parts and not payload.testzip()
    for path in parts:assert payload.read(path)==(dist/path).read_bytes()
    expected={manual,setup,'INSTALL.md','Установка.md','SHA256SUMS','Preview/nAmp.png','Preview/Setup.png'}
    assert set(win.namelist())==expected|{'nAmp-source.zip'}
    assert win.read('nAmp-source.zip')==(dist/'nAmp-source.zip').read_bytes()
    for path in expected:assert win.read(path)==(windows/path).read_bytes()
    assert win.read(setup)==(dist/setup).read_bytes()
    assert win.read('Preview/nAmp.png')==(root/'docs/editor.png').read_bytes()
    manifest=(dist/'nAmp.vst3/Contents/Resources/moduleinfo.json').read_text()
    assert re.findall(r'"Version"\s*:\s*"([^"]+)"',manifest)==['1.0.0']*3
    assert re.findall(r'"CID"\s*:\s*"([^"]+)"',manifest)==['ABCDEF019182FAEB4E7931754E614D31','ABCDEF011234ABCD4E7931754E614D31']
    for path in files:
        p=root/path
        assert p.read_bytes()==src.read(path)
        if p.suffix=='.md':
            doc=p.read_text(encoding='utf-8-sig')
            for link in re.findall(r'\]\(([^)]+)\)',doc):
                if '://' not in link and not link.startswith('#'):
                    target=(p.parent/link.split('#')[0]).resolve().relative_to(root).as_posix()
                    assert target in files,(p,target)
    print(len(files),'source files,',len(parts),'bundle entries and relative links verified')
juce=dist/'JUCE-9.0.7-source.zip'
if juce.exists():
    with ZipFile(juce) as z:
        assert z.comment==b'ae9ad0d7bc5f7a96d11c69b23c1560132aadb99a'
        assert z.testzip() is None and 'JUCE-9.0.7/CMakeLists.txt' in z.namelist()
for directory,filename,count in [(dist,'SHA256SUMS.txt',5+int(juce.exists())),(windows,'SHA256SUMS',2)]:
    lines=(directory/filename).read_text(encoding='utf-8').splitlines()
    assert len(lines)==count
    for line in lines:
        digest,name=line.split('  ')
        assert sha256((directory/name).read_bytes()).hexdigest()==digest
print('SHA256 OK')
