"""Check the generated bilingual pages and local links before deployment."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parent / 'dist'
ORIGIN = 'https://1sa014kawa.github.io/'
PAGES = ('index', 'news', 'about', 'research', 'publications', 'talks', 'service', 'resources')


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.news_ids = []
        self.has_news_link = False
        self.lang = None
        self.feed(path.read_text(encoding='utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'html':
            self.lang = attrs.get('lang')
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        if tag == 'li' and 'data-news' in attrs:
            self.news_ids.append(attrs.get('id'))
        if tag == 'a' and attrs.get('href') == 'news.html':
            self.has_news_link = True
        for key in ('href', 'src', 'data-base-href'):
            if attrs.get(key):
                self.links.append(attrs[key])


def main():
    errors = []
    news = json.loads((ROOT.parent / 'content/news.json').read_text(encoding='utf-8'))
    news.sort(key=lambda item: item['date'], reverse=True)
    pages = {p.relative_to(ROOT).as_posix(): Page(p) for p in ROOT.rglob('*.html')}
    for lang, prefix in [('en', ''), ('ja', 'ja/')]:
        for name in PAGES:
            path = f'{prefix}{name}.html'
            if path not in pages or pages[path].lang != lang:
                errors.append(f'{path}: missing page or incorrect language')
        expected = [f'news-{item["id"]}' for item in news
                    if lang in item and lang in item.get('site_languages', ('en', 'ja'))]
        archive, home = f'{prefix}news.html', f'{prefix}index.html'
        if len(expected) != len(set(expected)):
            errors.append(f'{archive}: duplicate IDs in content/news.json')
        if archive in pages and pages[archive].news_ids != expected:
            errors.append(f'{archive}: news entries or order differ from content/news.json')
        if home in pages:
            if pages[home].news_ids != expected[:3]:
                errors.append(f'{home}: expected the latest news entries {expected[:3]}')
            if expected and not pages[home].has_news_link:
                errors.append(f'{home}: missing link to news.html')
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
