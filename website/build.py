#!/usr/bin/env python3
"""Build the bilingual website using the Python standard library only."""
from itertools import groupby
from pathlib import Path
import hashlib
import html
import json
import re
import shutil
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent
DIST = ROOT / 'dist'
CSS_VERSION = hashlib.sha256((ROOT / 'assets/style.css').read_bytes()).hexdigest()[:12]
PROFILE = json.loads((ROOT / 'content/profile.json').read_text())
TALKS = json.loads((ROOT / 'content/talks.json').read_text())
SERVICE = json.loads((ROOT / 'content/service.json').read_text())
NEWS = json.loads((ROOT / 'content/news.json').read_text())
PDF_MIRRORS = json.loads((ROOT / 'content/pdf-mirrors.json').read_text())
ESC = html.escape
PAGES = ['index', 'research', 'publications', 'about', 'talks', 'resources', 'service', 'news']
NAV_PAGES = ['index', 'about', 'research', 'publications', 'talks', 'service', 'resources']
LABELS = {
    'en': ['Home', 'Research', 'Articles', 'About', 'Talks', 'Resources', 'Service', 'All news'],
    'ja': ['ホーム', '研究紹介', '論文', '経歴', '講演', 'その他資料', '学術活動', 'お知らせ一覧'],
}
CATEGORIES = [('article', 'journal', 'Journal articles', '学術誌論文'),
              ('inproceedings', 'conference', 'Conference papers', '国際会議論文'),
              ('misc', 'preprints', 'Preprints', 'プレプリント')]
RESOURCE_CATEGORIES = [('techreport', 'reports', 'Technical reports', '技術報告'),
                       ('lecture-notes', 'lecture-notes', 'Lecture notes', '講義ノート'),
                       ('notes', 'expository', 'Notes and expository articles', '講究録・解説')]


def latex_text(value):
    value = value.replace(r'\mathrm{GL}_2', 'GL₂').replace('C^*', 'C*')
    value = re.sub(r'\\(?:mathrm|textit|textbf)\{([^{}]*)\}', r'\1', value)
    value = value.translate(str.maketrans({'{': '', '}': '', '$': ''}))
    return value.replace('---', '—').replace('--', '–').replace(r'\&', '&').strip()


def read_bib(path):
    text = re.sub(r'^\s*%.*$', '', path.read_text(), flags=re.M)
    papers = []
    for match in re.finditer(r'@(article|inproceedings|misc|techreport)\s*\{\s*([^,]+),', text):
        fields = {'type': match[1], 'id': match[2].strip()}
        pos = match.end()
        while pos < len(text):
            field = re.match(r'\s*,?\s*(\w+)\s*=\s*', text[pos:])
            if not field:
                break
            pos += field.end()
            key = field[1].lower()
            if text[pos] == '{':
                start = pos + 1
                depth = 1
                pos += 1
                while depth and pos < len(text):
                    if text[pos] == '{': depth += 1
                    elif text[pos] == '}': depth -= 1
                    pos += 1
                if depth: raise ValueError(f'Unclosed BibTeX value: {fields["id"]}')
                fields[key] = latex_text(text[start:pos-1])
            else:
                raise ValueError(f'Unsupported BibTeX syntax: {fields["id"]}/{key}')
        for key in ('title', 'author', 'year'):
            if key not in fields: raise ValueError(f'Missing {key}: {fields["id"]}')
        ending = re.match(r'\s*,?\s*\}', text[pos:])
        if not ending: raise ValueError(f'Unclosed BibTeX entry: {fields["id"]}')
        fields['_bibtex'] = text[match.start():pos + ending.end()]
        papers.append(fields)
    if len({p['id'] for p in papers}) != len(papers): raise ValueError('Duplicate bibliography IDs')
    return sorted(papers, key=lambda p: int(p['year']), reverse=True)


PAPERS = read_bib(ROOT / 'content/publications.bib')
BY_ID = {p['id']: p for p in PAPERS}


def tr(lang, en, ja):
    return ja if lang == 'ja' else en


def visible(item, lang):
    languages = item.get('site_languages', ['en', 'ja'])
    if isinstance(languages, str):
        languages = [code.strip() for code in languages.split(',')]
    return lang in languages


def is_publication(paper):
    return paper.get('category', paper['type']) in {'article', 'inproceedings', 'misc'}


def arrow_link(url, label):
    return f'<a class="text-link" href="{ESC(url)}">{ESC(label)} <span class="arrow" aria-hidden="true">↗</span></a>'


def document_link(url, label, lang, title='', class_name=''):
    if url in PDF_MIRRORS:
        prefix = '../' if lang == 'ja' else ''
        url = f'{prefix}files/materials/{quote(PDF_MIRRORS[url])}'
    attributes = f' class="{ESC(class_name)}"' if class_name else ''
    if urlsplit(url).path.lower().endswith('.pdf'):
        description = f'{label}: {title}' if title else label
        description += tr(lang, ' (opens in a new tab)', '（新しいタブで開きます）')
        attributes += f' target="_blank" rel="noopener noreferrer" aria-label="{ESC(description)}"'
    return f'<a href="{ESC(url)}"{attributes}>{ESC(label)} <span aria-hidden="true">↗</span></a>'


def paper_links(p, lang):
    links = []
    doi = p.get('doi', '')
    if doi and not doi.startswith('10.48550/arXiv.'):
        links.append((f'https://doi.org/{doi}', 'DOI'))
    elif p.get('url') and 'arxiv.org' not in p['url']:
        label = p.get('url_label', tr(lang, 'Publisher', '掲載先'))
        if label == 'Repository': label = tr(lang, 'Repository', 'リポジトリ')
        links.append((p['url'], label))
    if p.get('eprint'):
        links.append((f'https://arxiv.org/abs/{p["eprint"]}', 'arXiv'))
    if p.get('source_url'):
        links.append((p['source_url'], tr(lang, 'Paper', '論文')))
    if p.get('pdf_url'):
        links.append((p['pdf_url'], 'PDF'))
    result = ''.join(document_link(url, label, lang, p['title']) for url, label in links)
    if p.get('pdf'):
        prefix = '../' if lang == 'ja' else ''
        label = tr(lang, 'View PDF', 'PDFを見る')
        url = f'{prefix}files/papers/{quote(p["pdf"])}'
        result += document_link(url, label, lang, p['title'])
    return result


def author_link(author):
    return f'<a href="{ESC(author["url"])}">{ESC(author["name"])}</a>'


def publication(p, lang, note=False, resource=False, resource_info=None):
    names = p['author'].split(' and ')
    authors = ', '.join(names)
    notes = PROFILE['paper_notes'].get(p['id'], {})
    byline = ['<strong>Isao Ishikawa</strong>' if name == 'Isao Ishikawa' else ESC(name) for name in names]
    if first := notes.get('first_author'):
        if first['name'] != names[0]:
            raise ValueError(f'First author does not match the bibliography: {p["id"]}')
        role = tr(lang, ' (first author)', '<span lang="ja">（筆頭著者）</span>')
        byline[0] = author_link(first) + role
    authors_html = ', '.join(byline)
    fallback = tr(lang, 'Technical report', '技術報告') if p['type'] == 'techreport' else tr(lang, 'Preprint', 'プレプリント')
    venue = p.get('journal') or p.get('booktitle') or fallback
    details = p.get('volume', '')
    if p.get('number'): details += f'({p["number"]})'
    if p.get('pages'): details += (': ' if details else '') + p['pages']
    if p.get('series'): venue += f' · {p["series"]}'
    citation = f'{venue}{", " + details if details else ""} ({p["year"]}).'
    title = ESC(p['title'])
    explanation = f'<p class="paper-note">{ESC(notes[lang])}</p>' if note and lang in notes else ''
    content_lang = p.get('language', 'en')
    body = f'<h3 lang="{ESC(content_lang)}">{title}</h3><p class="authors" lang="{ESC(content_lang)}">{authors_html}</p><p class="venue">{ESC(citation)}</p><div class="paper-links">{paper_links(p, lang)}</div>{explanation}'
    if resource:
        info = resource_info or {}
        date = info.get('date', p['year'])
        shown = date if lang == 'en' else date.replace('-', '.', 2)
        alias = f'<span id="{ESC(info["id"])}"></span>' if info.get('id') else ''
        return f'<li class="talk" id="{p["id"]}" data-resource>{alias}<time datetime="{ESC(date)}">{ESC(shown)}</time>{body}</li>'
    search = ESC(' '.join([p['title'], authors, venue, p['year']]), quote=True)
    return f'<li class="publication" id="{p["id"]}" data-publication data-year="{p["year"]}" data-search="{search}">{body}</li>'


def header(lang, page):
    prefix = '../' if lang == 'ja' else ''
    nav = ''.join(f'<a href="{key}.html"{chr(32) + "aria-current=\"page\"" if key == page else ""}>{LABELS[lang][PAGES.index(key)]}</a>' for key in NAV_PAGES)
    en = f'{prefix}{page}.html'
    ja = f'{"" if lang == "ja" else "ja/"}{page}.html'
    languages = ''.join(f'<a href="{url}" data-base-href="{url}" data-language-link lang="{code}" hreflang="{code}"{chr(32) + "aria-current=\"true\"" if code == lang else ""}>{label}</a>' + ('<span class="divider" aria-hidden="true">/</span>' if code == 'en' else '') for code, label, url in [('en', 'EN', en), ('ja', '日本語', ja)])
    return f'<header class="site-header wrap"><div class="header-top"><a href="index.html" class="brand">Isao Ishikawa</a><nav class="languages" aria-label="{tr(lang, "Language", "言語")}">{languages}</nav></div></header><nav class="main-nav wrap" aria-label="{tr(lang, "Main navigation", "メインナビゲーション")}">{nav}</nav>'


def heading(lang, title, description='', eyebrow=''):
    description_html = f'<p>{ESC(description)}</p>' if description else ''
    return f'<div class="page-heading">{f"<p class=\"eyebrow\">{ESC(eyebrow)}</p>" if eyebrow else ""}<h1>{ESC(title)}</h1>{description_html}</div>'


def index_nav(lang, items):
    links = ''.join(f'<a href="#{key}">{ESC(label)}</a>' for key, label in items)
    return f'<aside class="page-index"><nav aria-label="{tr(lang, "On this page", "このページの内容")}">{links}</nav></aside>'


def news_items(lang):
    return sorted((item for item in NEWS if visible(item, lang) and lang in item),
                  key=lambda item: item['date'], reverse=True)


def news_row(item, lang):
    content = item[lang]
    anchor = 'news-' + ESC(item['id'])
    date = item['date']
    shown = date.replace('-', '.') if lang == 'ja' else date
    label = f'<span class="news-label">{ESC(content["label"])}</span>' if content.get('label') else ''
    meta = f'<div class="news-meta"><time datetime="{ESC(date)}">{ESC(shown)}</time>{label}</div>'
    title_lang = content.get('title_lang', item.get('title_lang', lang))
    title = f'<h3 lang="{ESC(title_lang)}">{ESC(content["title"])}</h3>'
    photo = ''
    if image := item.get('photo'):
        filename = image['file']
        if not (ROOT / 'assets' / filename).is_file():
            raise FileNotFoundError(f'Missing news photo: {filename}')
        src = tr(lang, 'assets/', '../assets/') + quote(filename)
        photo = (f'<a class="news-photo" href="{ESC(src)}"><img src="{ESC(src)}" '
                 f'width="160" height="{round(160 * int(image["height"]) / int(image["width"]))}" '
                 f'alt="{ESC(content["photo_alt"])}" loading="lazy"></a>')

    description = ESC(content.get('description', ''))
    notes = PROFILE['paper_notes'].get(item.get('paper_id'), {})
    if first := notes.get('first_author'):
        description = description.replace(ESC(first['name']), author_link(first), 1)
    if description:
        description = f'<p>{description}</p>'
    url = content.get('url', item.get('url'))
    links = ''
    if url:
        link = document_link(url, content.get('link_label', url), lang, content['title'])
        links = f'<p class="news-links">{ESC(content.get("link_intro", ""))}{link}</p>'
    return (f'<li class="news-item" id="{anchor}" data-news tabindex="-1">{meta}'
            f'<div class="news-content">{title}{description}{photo}{links}</div></li>')


def news(lang):
    items = news_items(lang)[:3]
    if not items:
        return ''
    rows = ''.join(news_row(item, lang) for item in items)
    return (f'<section class="section news-section" id="news" aria-labelledby="news-heading">'
            f'<div class="section-heading"><h2 id="news-heading">{tr(lang, "News", "お知らせ")}</h2>'
            f'<a class="text-link" href="news.html">{tr(lang, "All news", "お知らせ一覧")} '
            f'<span aria-hidden="true">→</span></a></div><ol class="news-list">{rows}</ol></section>')


def news_archive(lang):
    years = []
    sections = []
    for year, entries in groupby(news_items(lang), key=lambda item: item['date'][:4]):
        label = tr(lang, year, year + '年')
        key = f'year-{year}'
        years.append((key, label))
        rows = [news_row(item, lang) for item in entries]
        sections.append(f'<section class="content-section" id="{key}">'
                        f'<h2>{ESC(label)} <span class="count">{len(rows):02}</span></h2>'
                        f'<ol class="news-list">{"".join(rows)}</ol></section>')
    body = ''.join(sections)
    if len(years) > 1:
        body = f'<div class="page-grid">{index_nav(lang, years)}<div>{body}</div></div>'
    elif not years:
        body = f'<p>{tr(lang, "There is no news yet.", "現在、お知らせはありません。")}</p>'
    title = LABELS[lang][PAGES.index('news')]
    return f'<div class="news-archive">{heading(lang, title)}{body}</div>'


def home(lang):
    d = PROFILE[lang]
    prefix = '../' if lang == 'ja' else ''
    name = ESC(d['name'])
    if d.get('name_reading'):
        name = ' '.join(
            '<ruby>' + ''.join(
                f'{ESC(char)}<rp>（</rp><rt>{ESC(reading)}</rt><rp>）</rp>'
                for char, reading in zip(part, readings, strict=True)
            ) + '</ruby>'
            for part, readings in zip(d['name'].split(), d['name_reading'], strict=True)
        )
    themes = ''
    for i, theme in enumerate(d['themes'], 1):
        themes += f'<a class="theme-link" href="research.html#{theme["id"]}"><span class="theme-number">0{i}</span><div><h3>{ESC(theme["title"])}</h3><p>{ESC(theme["short"])}</p></div><span class="arrow" aria-hidden="true">↗</span></a>'
    return f'''<section class="hero"><div class="hero-profile"><div><h1>{name}</h1><p class="name-translation" lang="{'en' if lang == 'ja' else 'ja'}">{ESC(d['alternate_name'])}</p><p class="role">{ESC(d['role'])}</p></div>
<div class="hero-details"><p class="institution">{ESC(d['university'])}<br>{ESC(d['school'])}<br>{ESC(d['department'])}</p><a class="hero-email" href="mailto:{ESC(PROFILE['email'])}">{ESC(PROFILE['email'])}</a></div></div><div class="profile-photo-frame"><img class="profile-photo" src="{prefix}assets/isao-ishikawa.jpg" alt="{ESC(d['name'])}" width="1080" height="1920" decoding="async"></div></section>
{news(lang)}
<section class="section"><div class="section-heading"><h2>{tr(lang, 'Research interests', '研究テーマ')}</h2></div><div class="theme-list">{themes}</div></section>'''


def research(lang):
    d = PROFILE[lang]
    body = ''
    for theme in d['themes']:
        papers = ''.join(publication(BY_ID[key], lang, note=True) for key in theme['papers'] if visible(BY_ID[key], lang))
        body += f'<section class="content-section research-section" id="{theme["id"]}"><h2>{ESC(theme["title"])}</h2><p>{ESC(theme["text"])}</p><p class="label">{tr(lang, "Related papers", "関連論文")}</p><ol class="paper-list">{papers}</ol></section>'
    nav = index_nav(lang, [(t['id'], t['title']) for t in d['themes']])
    return heading(lang, LABELS[lang][1], d['research_intro']) + f'<div class="page-grid">{nav}<div>{body}</div></div>'


def publications(lang):
    groups = ''
    displayed = [p for p in PAPERS if visible(p, lang) and is_publication(p)]
    sections = []
    for kind, key, en, ja in CATEGORIES:
        papers = [p for p in displayed if p.get('category', p['type']) == kind]
        if not papers:
            continue
        sections.append((key, tr(lang, en, ja)))
        groups += f'<section class="content-section" id="{key}" data-publication-group><h2>{tr(lang, en, ja)} <span class="count">{len(papers):02}</span></h2><ol class="paper-list">{"".join(publication(p, lang) for p in papers)}</ol></section>'
    prefix = '../' if lang == 'ja' else ''
    nav = index_nav(lang, sections)
    bibliography = 'publications-en.bib' if lang == 'en' else 'publications.bib'
    return heading(lang, LABELS[lang][2]) + f'<div class="page-grid">{nav}<div><div id="publication-results">{groups}</div><a class="download-link" href="{prefix}files/{bibliography}" download>{tr(lang, "Download bibliography", "書誌情報をダウンロード")} · BibTeX ↓</a></div></div>'


def timeline(rows):
    return '<dl class="timeline">' + ''.join(f'<div class="timeline-row"><dt>{ESC(date)}</dt><dd><strong>{ESC(title)}</strong><span>{ESC(place)}</span></dd></div>' for date, title, place in rows) + '</dl>'


def about(lang):
    d = PROFILE[lang]
    sections = [('appointments', tr(lang, 'Employment history', '職歴')), ('visiting', tr(lang, 'Visiting appointments', '兼務')), ('education', tr(lang, 'Education', '学歴'))]
    if d.get('awards'):
        sections.append(('awards', tr(lang, 'Awards', '受賞歴')))
    body = ''.join(f'<section class="content-section" id="{key}"><h2>{label}</h2>{timeline(d[key])}</section>' for key, label in sections)
    links = ''.join(f'<li>{arrow_link(p.get("url_ja", p["url"]) if lang == "ja" else p["url"], p.get("label_ja", p["label"]) if lang == "ja" else p["label"])}</li>' for p in PROFILE['profiles'])
    contact = tr(lang, 'Contact', '連絡先')
    external = tr(lang, 'External links', '外部リンク')
    body += f'<section class="content-section" id="contact"><h2>{contact}</h2><div class="contact-block"><a class="contact-email" href="mailto:{PROFILE["email"]}">{PROFILE["email"]}</a><p>{ESC(d["university"])}<br>{ESC(d["school"])}<br>{ESC(d["department"])}</p><p>{tr(lang, "Kitashirakawa Oiwake-cho, Sakyo-ku, Kyoto 606-8502, Japan", "〒606-8502 京都市左京区北白川追分町")}</p></div></section>'
    body += f'<section class="content-section" id="external-links"><h2>{external}</h2><ul class="external-links">{links}</ul></section>'
    prefix = '../' if lang == 'ja' else ''
    cv_link = document_link(f'{prefix}files/isao-ishikawa-cv.pdf', tr(lang, 'View short CV · PDF', '略歴を見る · PDF'), lang, class_name='download-link')
    nav = index_nav(lang, sections + [('contact', contact), ('external-links', external)])
    return heading(lang, tr(lang, 'About', '経歴')) + f'<div class="page-grid">{nav}<div>{body}{cv_link}</div></div>'


def talks(lang):
    sections = [('invited', 'Invited talks', '招待講演'), ('other', 'Other talks', 'その他の講演'), ('poster', 'Poster presentations', 'ポスター発表')]
    body = ''
    nav_items = []
    for key, en, ja in sections:
        items = sorted((t for t in TALKS if t['category'] == key and visible(t, lang)), key=lambda t: t['date'], reverse=True)
        if not items:
            continue
        nav_items.append((key, tr(lang, en, ja)))
        rows = ''
        for talk in items:
            date = talk['date']
            shown = date if lang == 'en' else date.replace('-', '.', 2)
            title = talk.get('title_ja', talk['title']) if lang == 'ja' else talk['title']
            venue = talk.get('venue_ja', talk['venue']) if lang == 'ja' else talk['venue']
            title_lang = 'ja' if lang == 'ja' and talk.get('title_ja') else talk.get('title_lang', 'en')
            venue_lang = 'ja' if lang == 'ja' and talk.get('venue_ja') else talk.get('venue_lang', 'en')
            slides_label = tr(lang, 'Poster PDF', 'ポスターPDF') if talk.get('slides_kind') == 'poster' else tr(lang, 'Slides', 'スライド')
            links = []
            if talk.get('url'):
                links.append(document_link(talk['url'], tr(lang, 'Program', 'プログラム'), lang, title))
            if talk.get('slides'):
                links.append(document_link(talk['slides'], slides_label, lang, title))
            link_row = f'<div class="paper-links">{" ".join(links)}</div>' if links else ''
            authors = ''
            if talk.get('authors'):
                names = ESC(', '.join(talk['authors']))
                names = names.replace('Isao Ishikawa', '<strong>Isao Ishikawa</strong>').replace('石川 勲', '<strong>石川 勲</strong>').replace('石川勲', '<strong>石川勲</strong>')
                kind = tr(lang, 'Poster presentation', 'ポスター発表') if talk.get('presentation_kind') == 'poster' else tr(lang, 'Oral presentation', '口頭発表')
                authors = f'<p class="authors">{names}</p><p>{kind}</p>'
            anchor = f' id="presentation-{ESC(talk["researchmap_id"])}"' if talk.get('researchmap_id') else ''
            rows += f'<li class="talk"{anchor}><time datetime="{date}">{shown}</time><h3 lang="{title_lang}">{ESC(title)}</h3><p lang="{venue_lang}">{ESC(venue)}</p>{authors}{link_row}</li>'
        body += f'<section class="content-section" id="{key}"><h2>{tr(lang, en, ja)} <span class="count">{len(items):02}</span></h2><ol class="paper-list">{rows}</ol></section>'
    nav = index_nav(lang, nav_items)
    return heading(lang, LABELS[lang][4], tr(lang, 'Lectures, seminars, and conference presentations.', '講演・セミナー・学会発表の記録。')) + f'<div class="page-grid">{nav}<div>{body}</div></div>'


def service(lang):
    sections = [('editorial', 'Editorial work', '編集活動'),
                ('organization', 'Conference organization', '学会・研究集会の運営')]
    nav_items = []
    body = ''
    for key, en, ja in sections:
        items = sorted((s for s in SERVICE[key] if visible(s, lang)),
                       key=lambda s: s.get('start_date', ''), reverse=True)
        if not items:
            continue
        label = tr(lang, en, ja)
        nav_items.append((key, label))
        rows = ''
        for item in items:
            period = ''
            start = item.get('start_date')
            end = item.get('end_date')
            if start:
                shown = start if lang == 'en' else start.replace('-', '.')
                period = f'<time datetime="{ESC(start)}">{ESC(shown)}</time>'
                if end and end != start:
                    shown_end = end if lang == 'en' else end.replace('-', '.')
                    period += f' — <time datetime="{ESC(end)}">{ESC(shown_end)}</time>'
                elif item.get('ongoing'):
                    period += f' — {tr(lang, "present", "現在")}'
                period = f'<div class="service-period">{period}</div>'
            title = item.get(f'title_{lang}', item['title'])
            title_lang = lang if f'title_{lang}' in item else item.get('title_lang', 'en')
            link_label = item.get('url_label', tr(lang, 'Website', 'ウェブサイト'))
            if isinstance(link_label, dict):
                link_label = link_label[lang]
            url = item.get(f'url_{lang}', item.get('url'))
            link = document_link(url, link_label, lang, title) if url else ''
            links = f'<div class="paper-links">{link}</div>' if link else ''
            rows += f'<li class="talk" id="{ESC(item["id"])}" data-service>{period}<h3 lang="{title_lang}">{ESC(title)}</h3>{links}</li>'
        body += f'<section class="content-section" id="{key}"><h2>{label} <span class="count">{len(items):02}</span></h2><ol class="paper-list">{rows}</ol></section>'
    nav = index_nav(lang, nav_items)
    return heading(lang, LABELS[lang][6]) + f'<div class="page-grid">{nav}<div>{body}</div></div>'


def resources(lang):
    materials = [r for r in PROFILE['resources'] if visible(r, lang) and (r.get('paper_id') or lang in r)]
    linked_materials = {r['paper_id']: r for r in materials if r.get('paper_id')}
    sections = ''
    nav_items = []
    for kind, key, en, ja in RESOURCE_CATEGORIES:
        entries = []
        for p in PAPERS:
            if p.get('category', p['type']) != kind or not visible(p, lang):
                continue
            info = linked_materials.get(p['id'], {})
            entries.append((info.get('date', p['year']), publication(p, lang, resource=True, resource_info=info)))
        for r in materials:
            if r['category'] != key or r.get('paper_id'):
                continue
            title_lang = r[lang].get('title_lang', lang)
            date = r['date']
            shown = date if lang == 'en' else date.replace('-', '.', 2)
            language_label = r[lang].get('language_label', r['language'])
            language = f'<p>{ESC(language_label)}</p>' if language_label != 'PDF' else ''
            link_label = 'PDF' if r['url'].lower().endswith('.pdf') else tr(lang, 'View material', '資料を見る')
            row = f'<li class="talk" id="{ESC(r["id"])}" data-resource><time datetime="{ESC(date)}">{ESC(shown)}</time><h3 lang="{title_lang}">{ESC(r[lang]["title"])}</h3><p>{ESC(r[lang]["description"])}</p>{language}<div class="paper-links">{document_link(r["url"], link_label, lang, r[lang]["title"])}</div></li>'
            entries.append((date, row))
        if not entries:
            continue
        label = tr(lang, en, ja)
        nav_items.append((key, label))
        rows = ''.join(row for _, row in sorted(entries, key=lambda item: item[0], reverse=True))
        sections += f'<section id="{key}" class="content-section"><h2>{label} <span class="count">{len(entries):02}</span></h2><ol class="paper-list">{rows}</ol></section>'
    links = f'<div class="profile-links">{arrow_link("publications.html", LABELS[lang][2])}{arrow_link("talks.html", LABELS[lang][4])}</div>'
    if not sections:
        empty = f'<div class="empty-state"><p>{tr(lang, "No materials are currently listed in English.", "現在掲載している資料はありません。")}</p></div>'
        return heading(lang, LABELS[lang][5]) + empty + links
    nav = index_nav(lang, nav_items)
    return heading(lang, LABELS[lang][5]) + f'<div class="page-grid">{nav}<div>{sections}{links}</div></div>'


def render(lang, page):
    prefix = '../' if lang == 'ja' else ''
    title = f'{LABELS[lang][PAGES.index(page)]} — {PROFILE[lang]["name"]}' if page != 'index' else f'{PROFILE[lang]["name"]} | {PROFILE[lang]["university"]}'
    content = {'index': home, 'news': news_archive, 'research': research, 'publications': publications, 'about': about, 'talks': talks, 'resources': resources, 'service': service}[page](lang)
    en = f'{prefix}{page}.html'
    ja = f'{"" if lang == "ja" else "ja/"}{page}.html'
    return f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark"><title>{ESC(title)}</title><meta name="description" content="{ESC(PROFILE[lang]['research_intro'])}"><meta property="og:title" content="{ESC(title)}"><meta property="og:description" content="{ESC(PROFILE[lang]['research_intro'])}"><meta property="og:type" content="website"><link rel="alternate" hreflang="en" href="{en}"><link rel="alternate" hreflang="ja" href="{ja}"><link rel="alternate" hreflang="x-default" href="{en}"><link rel="icon" href="{prefix}assets/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="{prefix}assets/style.css?v={CSS_VERSION}"><script src="{prefix}assets/site.js" defer></script></head>
<body><a class="skip-link" href="#main">{tr(lang, 'Skip to content', '本文へ移動')}</a>{header(lang, page)}<main id="main" class="wrap" tabindex="-1">{content}</main>
<footer class="site-footer wrap"><p>© 2026 Isao Ishikawa</p><div class="footer-links"><a href="about.html#contact">{tr(lang, 'Contact', '連絡先')}</a><p>{tr(lang, 'Updated', '更新')} {PROFILE['updated']}</p></div></footer></body></html>'''


def main():
    paper_files = []
    for paper in PAPERS:
        filename = paper.get('pdf')
        if not filename:
            continue
        if Path(filename).name != filename or Path(filename).suffix.lower() != '.pdf':
            raise ValueError(f'Invalid PDF filename: {paper["id"]}/{filename}')
        source = ROOT / 'content/papers' / filename
        if not source.is_file():
            raise FileNotFoundError(f'Missing publication PDF: {source}')
        with source.open('rb') as pdf:
            if pdf.read(5) != b'%PDF-':
                raise ValueError(f'Invalid publication PDF: {source}')
        paper_files.append(source)
    material_files = []
    for filename in PDF_MIRRORS.values():
        if Path(filename).name != filename or Path(filename).suffix.lower() != '.pdf':
            raise ValueError(f'Invalid material PDF filename: {filename}')
        source = ROOT / 'content/materials' / filename
        with source.open('rb') as pdf:
            if pdf.read(5) != b'%PDF-':
                raise ValueError(f'Invalid material PDF: {source}')
        material_files.append(source)
    (DIST / 'ja').mkdir(parents=True, exist_ok=True)
    (DIST / 'files').mkdir(exist_ok=True)
    (DIST / 'files/papers').mkdir(exist_ok=True)
    for source in paper_files:
        shutil.copy(source, DIST / 'files/papers' / source.name)
    (DIST / 'files/materials').mkdir(exist_ok=True)
    for source in material_files:
        shutil.copy(source, DIST / 'files/materials' / source.name)
    shutil.copytree(ROOT / 'assets', DIST / 'assets', dirs_exist_ok=True)
    for event in ('wlds1', 'wlds2', 'p-adic-data-analysis'):
        shutil.copytree(ROOT / event, DIST / event, dirs_exist_ok=True)
    for lang, filename in [('en', 'publications-en.bib'), ('ja', 'publications.bib')]:
        bibliography = '\n\n'.join(p['_bibtex'] for p in PAPERS if visible(p, lang) and is_publication(p))
        (DIST / 'files' / filename).write_text(bibliography + '\n', encoding='utf-8')
    cv = ROOT / 'content/isao-ishikawa-cv.pdf'
    if not cv.exists(): raise FileNotFoundError('Create content/isao-ishikawa-cv.pdf before building.')
    shutil.copy(cv, DIST / 'files' / cv.name)
    for lang in ('en', 'ja'):
        for page in PAGES:
            dest = DIST / ('ja' if lang == 'ja' else '') / f'{page}.html'
            dest.write_text(render(lang, page), encoding='utf-8')
    publication_count = sum(is_publication(p) for p in PAPERS)
    print(f'Built {len(PAGES) * len(LABELS)} pages, {publication_count} publications, {len(PAPERS) - publication_count} other bibliographic entries ({len(paper_files)} PDFs), {len(TALKS)} talks, and {sum(len(items) for items in SERVICE.values())} service activities in {DIST}')


if __name__ == '__main__':
    main()
