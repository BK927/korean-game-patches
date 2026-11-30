"""Assemble the release package and repository files.

usage: package.py <game root> <work dir> <repo game dir> <version>
"""
import hashlib, json, os, shutil, subprocess, sys, zipfile, glob

GAME, WORK, REPO_GAME, VERSION = sys.argv[1:5]
STRINGS = os.path.join(GAME, 'Shadows of Doubt_Data', 'StreamingAssets', 'Strings')
DATA = os.path.join(WORK, 'data')
BUILD = os.path.join(WORK, 'build')
PKG_NAME = f'shadows-of-doubt_KoreanPatch_v{VERSION}'
STAGE = os.path.join(BUILD, PKG_NAME)
GAME_BUILD = '26483926'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest().upper()


def write_bom(src, dst):
    text = open(src, encoding='utf-8').read().replace('\r\n', '\n').replace('\n', '\r\n')
    with open(dst, 'w', encoding='utf-8-sig', newline='') as f:
        f.write(text)


shutil.rmtree(BUILD, ignore_errors=True)
os.makedirs(STAGE)
korean = os.path.join(STAGE, 'Korean')
subprocess.run([sys.executable, '-I', os.path.join(WORK, 'tools', 'build.py'), STRINGS, DATA, korean], check=True)

files = [{'name': n, 'sha256': sha(os.path.join(korean, n)), 'bytes': os.path.getsize(os.path.join(korean, n))}
         for n in sorted(os.listdir(korean))]
supported = [{'path': p, 'sha256': sha(os.path.join(STRINGS, p))} for p in (
    'English\\DDS\\dds.blocks.csv', 'English\\Interface\\ui.interface.csv')]
manifest = {
    'schemaVersion': 1,
    'patchVersion': VERSION,
    'supportedGameBuild': GAME_BUILD,
    'supportedSource': supported,
    'files': files,
}
json.dump(manifest, open(os.path.join(STAGE, 'patch-manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

PKG_SRC = os.path.join(WORK, 'pkg')
for n in ('install.ps1', 'restore.ps1'):
    write_bom(os.path.join(PKG_SRC, n), os.path.join(STAGE, n))
for n in ('INSTALL_KOREAN_PATCH.bat', 'RESTORE_ORIGINAL.bat', 'README.txt', 'LEGAL-NOTICE.txt'):
    if os.path.exists(os.path.join(PKG_SRC, n)):
        shutil.copy2(os.path.join(PKG_SRC, n), os.path.join(STAGE, n))

zpath = os.path.join(BUILD, PKG_NAME + '.zip')
with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for root, _, fs in os.walk(STAGE):
        for f in sorted(fs):
            full = os.path.join(root, f)
            z.write(full, os.path.relpath(full, BUILD))
print('zip', zpath, os.path.getsize(zpath), sha(zpath))

# repository copy
inst = os.path.join(REPO_GAME, 'installer')
patch_dir = os.path.join(REPO_GAME, 'patch', 'Korean')
shutil.rmtree(patch_dir, ignore_errors=True)
os.makedirs(inst, exist_ok=True)
shutil.copytree(korean, patch_dir)
for n in ('install.ps1', 'restore.ps1', 'INSTALL_KOREAN_PATCH.bat', 'RESTORE_ORIGINAL.bat', 'patch-manifest.json', 'README.txt', 'LEGAL-NOTICE.txt'):
    if os.path.exists(os.path.join(STAGE, n)):
        shutil.copy2(os.path.join(STAGE, n), os.path.join(inst, n))
tdir = os.path.join(REPO_GAME, 'translation')
os.makedirs(tdir, exist_ok=True)
for n in ('glossary.md', 'style.md', 'pinned.json'):
    shutil.copy2(os.path.join(DATA, n), os.path.join(tdir, n))
# translation memory: English source -> Korean (after supervisor fixes)
units = json.load(open(os.path.join(DATA, 'units.json'), encoding='utf-8'))
by_id = {u['id']: u for u in units}
mem = {}
for p in sorted(glob.glob(os.path.join(DATA, 'out', 'c*.json'))):
    for k, v in json.load(open(p, encoding='utf-8'))['translations'].items():
        mem[by_id[k]['en']] = v
for k, v in json.load(open(os.path.join(DATA, 'fixes.json'), encoding='utf-8')).items():
    mem[by_id[k]['en']] = v
json.dump(mem, open(os.path.join(tdir, 'memory.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
tools = os.path.join(REPO_GAME, 'tools')
os.makedirs(tools, exist_ok=True)
for n in ('extract.py', 'build.py', 'qa.py', 'consistency.py', 'package.py'):
    shutil.copy2(os.path.join(WORK, 'tools', n), os.path.join(tools, n))
print('repo files updated; memory entries', len(mem))
