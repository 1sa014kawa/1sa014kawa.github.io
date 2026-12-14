(() => {
  const mainNav = document.querySelector('.main-nav');
  const pageIndex = document.querySelector('.page-index');
  const narrowScreen = window.matchMedia('(max-width: 620px)');
  function updateMenuHeight() {
    if (mainNav) {
      document.documentElement.style.setProperty('--main-nav-height', `${Math.ceil(mainNav.getBoundingClientRect().height)}px`);
    }
    const height = pageIndex && narrowScreen.matches ? Math.ceil(pageIndex.getBoundingClientRect().height) : 0;
    document.documentElement.style.setProperty('--page-index-height', `${height}px`);
  }
  updateMenuHeight();
  const menuObserver = new ResizeObserver(updateMenuHeight);
  if (mainNav) menuObserver.observe(mainNav);
  if (pageIndex) menuObserver.observe(pageIndex);
  narrowScreen.addEventListener('change', updateMenuHeight);
})();

(() => {
  const home = document.getElementById('news');
  const archive = document.querySelector('.news-archive');
  if (!home && !archive) return;

  function followNewsLink() {
    const hash = location.hash;
    // Links shared before the archive existed pointed to the home page.
    if (home && hash.startsWith('#news-') && hash !== '#news-heading') {
      location.replace('news.html' + location.search + hash);
      return;
    }
    if (archive) {
      const fragment = archive.contains(document.getElementById(hash.slice(1))) ? hash : '';
      for (const link of document.querySelectorAll('[data-language-link]')) {
        link.href = link.dataset.baseHref + fragment;
      }
    }
  }
  followNewsLink();
  window.addEventListener('hashchange', followNewsLink);
})();

(() => {
  const input = document.querySelector('#publication-search');
  const year = document.querySelector('#publication-year');
  if (!input || !year) return;
  const papers = [...document.querySelectorAll('[data-publication]')];
  const groups = [...document.querySelectorAll('[data-publication-group]')];
  const status = document.querySelector('#search-status');
  const empty = document.querySelector('#no-results');
  const ja = document.documentElement.lang === 'ja';
  const params = new URLSearchParams(location.search);
  input.value = params.get('q') || '';
  const requestedYear = params.get('year');
  if ([...year.options].some(option => option.value === requestedYear)) year.value = requestedYear;
  function filter() {
    const terms = input.value.normalize('NFKC').toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
    let count = 0;
    for (const paper of papers) {
      const text = paper.dataset.search.normalize('NFKC').toLocaleLowerCase();
      paper.hidden = !terms.every(term => text.includes(term)) || (year.value !== 'all' && paper.dataset.year !== year.value);
      if (!paper.hidden) count++;
    }
    for (const group of groups) {
      const visible = [...group.querySelectorAll('[data-publication]')].filter(paper => !paper.hidden).length;
      group.hidden = visible === 0;
      group.querySelector('.count').textContent = String(visible).padStart(2, '0');
    }
    empty.hidden = count !== 0;
    status.textContent = ja ? `${papers.length}件中 ${count}件を表示` : `${count} of ${papers.length} publications`;
    const query = new URLSearchParams();
    if (input.value.trim()) query.set('q', input.value.trim());
    if (year.value !== 'all') query.set('year', year.value);
    const suffix = query.size ? `?${query}` : '';
    try { history.replaceState(null, '', location.pathname + suffix + location.hash); } catch { /* file:// previews still filter normally. */ }
    for (const link of document.querySelectorAll('[data-language-link]')) {
      link.href = link.dataset.baseHref + suffix;
    }
  }
  input.addEventListener('input', filter);
  year.addEventListener('change', filter);
  document.querySelector('#reset-search').addEventListener('click', () => {
    input.value = ''; year.value = 'all'; filter(); input.focus();
  });
  document.querySelector('.toolbar').hidden = false;
  filter();
})();
