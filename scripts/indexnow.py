"""Notify IndexNow about canonical pages after GitHub Pages publishes them."""
import argparse
import hashlib
import json
import subprocess
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

HOST = 'airanking.github.io'
ORIGIN = f'https://{HOST}'
KEY_FILE = 'ab4fe23284f24651a3e692116b180b55.txt'
ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def sitemap(xml):
    urls = set()
    for loc in ET.fromstring(xml).findall('{*}url/{*}loc'):
        url = loc.text or ''
        if (urlsplit(url).scheme, urlsplit(url).netloc) != ('https', HOST):
            raise ValueError(f'Unexpected sitemap URL: {url}')
        urls.add(url)
    if not urls:
        raise ValueError('Empty sitemap')
    return urls


def changed_urls(before, after, paths):
    urls = before ^ after  # Includes pages removed from the sitemap.
    for path in paths:
        if path == 'index.html' or path.endswith('/index.html'):
            url = ORIGIN + '/' + path.removesuffix('index.html')
            if url in after:
                urls.add(url)
    return urls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='submit the entire sitemap')
    parser.add_argument('--base', default='HEAD^', help='last successfully notified revision')
    parser.add_argument('--dry-run', action='store_true', help='count URLs without networking')
    parser.add_argument('--manifest', action='store_true', help='emit hashes of freshly built pages')
    parser.add_argument('--compare', type=Path, help='compare downloaded and cached page hashes')
    args = parser.parse_args()
    if args.manifest:
        pages = sitemap((ROOT / 'dist/sitemap.xml').read_bytes())
        print(json.dumps({url: hashlib.sha256((ROOT / 'dist' / url[len(ORIGIN)+1:] / 'index.html').read_bytes()).hexdigest()
                          for url in sorted(pages)}))
        return
    after = sitemap((ROOT / 'sitemap.xml').read_bytes())
    urls = after
    if args.compare:
        current = json.loads(args.compare.read_text())
        previous_file = ROOT / '.indexnow-manifest'
        previous = json.loads(previous_file.read_text()) if previous_file.exists() else {}
        urls = {url for url in current.keys() | previous.keys() if current.get(url) != previous.get(url)}
        if not current or not all(url.startswith(ORIGIN + '/') for url in urls):
            raise ValueError('Invalid page manifest')
    elif not args.full:
        paths = git('diff', '--no-renames', '--name-only', '-z', args.base, 'HEAD').decode().split('\0')
        urls = changed_urls(sitemap(git('show', f'{args.base}:sitemap.xml')), after, paths)
    urls = sorted(urls)
    print(f'{len(urls)} canonical URLs selected', flush=True)
    if not urls or args.dry_run:
        return
    key = Path(KEY_FILE).stem
    location = f'{ORIGIN}/{KEY_FILE}'
    with urllib.request.urlopen(location, timeout=30) as response:
        if response.geturl() != location or response.read(256).decode('utf-8').strip() != key:
            raise ValueError('Published key does not match; no URLs submitted')
    for start in range(0, len(urls), 10000):
        batch = urls[start:start + 10000]
        body = dict(host=HOST, key=key, keyLocation=location, urlList=batch)
        request = urllib.request.Request('https://api.indexnow.org/indexnow',
                                         data=json.dumps(body).encode(),
                                         headers={'Content-Type': 'application/json; charset=utf-8'})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                if response.status not in (200, 202):
                    raise RuntimeError(f'Unexpected IndexNow response: HTTP {response.status}')
                print(f'IndexNow: HTTP {response.status} for {len(batch)} URLs', flush=True)
        except urllib.error.HTTPError as error:
            raise SystemExit(f'IndexNow HTTP {error.code}: {error.read(1024).decode(errors="replace")}') from error


if __name__ == '__main__':
    main()
