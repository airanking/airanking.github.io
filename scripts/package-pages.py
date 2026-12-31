"""Package only static routes and the public assets listed below, never the checkout."""
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'dist'
ORIGIN = 'https://airanking.github.io/'
PUBLIC = {
    '.nojekyll',
    '404.html',
    'BingSiteAuth.xml',
    'ByteDanceVerify.html',
    'ab4fe23284f24651a3e692116b180b55.txt',
    'assets/favicon.svg',
    'assets/og-image.svg',
    'assets/styles.css',
    'assets/styles.min.css',
    'llms.txt',
    'robots.txt',
    'sitemap.xml',
}

tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
for name in tracked:
    if name != 'package.json' and re.search(r'\.(json|jsonl|bundle)(\.|$)', name, re.I):
        raise SystemExit(f'Unexpected snapshot in Git: {name}')

def public_file(name):
    source = ROOT / name
    if source.resolve() != source or not source.is_file():
        raise SystemExit(f'Invalid public file: {name}')
    return source


# Follow only the current next-page chain, not obsolete checked-in previews.
routes = set()
for loc in ET.parse(ROOT / 'sitemap.xml').findall('{*}url/{*}loc'):
    url = loc.text or ''
    path = url.removeprefix(ORIGIN)
    if not url.startswith(ORIGIN) or not re.fullmatch(r'(?:[a-zA-Z0-9_-]+/)*', path):
        raise SystemExit('Unexpected sitemap URL')
    if re.search(r'(?:^|/)page/\d+/$', path):
        raise SystemExit(f'Unexpected pagination in sitemap: {url}')
    name = path + 'index.html'
    routes.add(name)
    page = 2
    while f'<link rel="next" href="{url}page/{page}/">' in public_file(name).read_text(encoding='utf-8'):
        name = f'{path}page/{page}/index.html'
        routes.add(name)
        page += 1
if 'index.html' not in routes:
    raise SystemExit('Missing homepage')

OUTPUT.mkdir()  # Never mix artifacts from different builds.
for name in sorted(PUBLIC | routes):
    source = public_file(name)
    if re.search(rb'EXPORT_DATA_API_KEY|/api/exports/|"(?:requestedModelId|latencyHistory|lastTestResult|measurementWindow|establishedDate|paymentMethods)"\s*:', source.read_bytes()):
        raise SystemExit(f'Private export markers found: {name}')
    target = OUTPUT / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
print(f'Packaged {len(routes)} routes and {len(PUBLIC)} public assets')
