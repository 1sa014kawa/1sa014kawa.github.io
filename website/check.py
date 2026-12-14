"""Check the generated bilingual pages and local links before deployment."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parent / 'dist'
ORIGIN = 'https://1sa014kawa.github.io/'
PAGES = ('index', 'about', 'research', 'publications', 'talks', 'service', 'resources')


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.lang = None
        self.feed(path.read_text(encoding='utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'html':
            self.lang = attrs.get('lang')
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        for key in ('href', 'src', 'data-base-href'):
            if attrs.get(key):
                self.links.append(attrs[key])


def main():
    errors = []
    pages = {p.relative_to(ROOT).as_posix(): Page(p) for p in ROOT.rglob('*.html')}
    for lang, prefix in [('en', ''), ('ja', 'ja/')]:
        for name in PAGES:
            path = f'{prefix}{name}.html'
            if path not in pages or pages[path].lang != lang:
                errors.append(f'{path}: missing page or incorrect language')
    for path, page in pages.items():
        for link in page.links:
            url = urlsplit(urljoin(ORIGIN + path, link))
            if url.netloc != urlsplit(ORIGIN).netloc:
                continue
            target = unquote(url.path).lstrip('/')
            if not target or target.endswith('/'):
                target += 'index.html'
            if not (ROOT / target).is_file():
                errors.append(f'{path}: missing file for {link}')
            elif target in pages and url.fragment and unquote(url.fragment) not in pages[target].ids:
                errors.append(f'{path}: missing anchor for {link}')
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'Checked {len(pages)} pages and their local links.')


if __name__ == '__main__':
    main()
