// Build the compact overview from the detailed program so both stay in sync.
const programOverview = document.querySelector('#program-at-a-glance');

if (programOverview) {
  const days = document.createDocumentFragment();
  const programLink = (entry, label) => {
    const link = document.createElement('a');
    link.className = 'glance-link';
    link.href = `#${entry.id}`;
    link.textContent = label;
    return link;
  };
  // WLDS1 has titles only. Link to the full schedule when there is no abstract.
  const talkControl = entry => {
    if (!entry.querySelector('details')) return programLink(entry, '');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'glance-link glance-abstract-open';
    button.dataset.talk = entry.id;
    button.setAttribute('aria-haspopup', 'dialog');
    button.setAttribute('aria-controls', 'program-abstract-dialog');
    return button;
  };

  for (const day of document.querySelectorAll('#schedule > .day')) {
    const table = document.createElement('table');
    table.className = 'glance-table';

    const [date, weekday] = day.querySelector('.day-heading h3').textContent.split(' · ');
    const caption = table.createCaption();
    const dateLink = document.createElement('a');
    dateLink.className = 'glance-date';
    dateLink.href = `#${day.id}`;
    dateLink.textContent = date;
    dateLink.setAttribute('aria-label', `${date}: view detailed program`);
    caption.append(dateLink);
    const weekdayLabel = document.createElement('span');
    weekdayLabel.textContent = weekday;
    caption.append(weekdayLabel);

    const headings = table.createTHead().insertRow();
    for (const label of ['Time (JST)', 'Speaker / Talk']) {
      const heading = document.createElement('th');
      heading.scope = 'col';
      heading.textContent = label;
      headings.append(heading);
    }

    let body;
    for (const entry of day.querySelectorAll('.schedule-list > li')) {
      if (entry.classList.contains('session-heading')) {
        body = table.createTBody();
        const row = body.insertRow();
        row.className = 'glance-session';
        const heading = document.createElement('th');
        heading.colSpan = 2;
        heading.scope = 'rowgroup';
        heading.append(programLink(entry, entry.querySelector('h4').textContent));
        row.append(heading);
        continue;
      }
      if (!body) body = table.createTBody();
      const row = body.insertRow();
      if (entry.classList.contains('break')) row.className = 'glance-break';
      if (entry.classList.contains('lunch')) row.className = 'glance-lunch';

      const timing = row.insertCell();
      timing.className = 'glance-time';
      timing.append(entry.querySelector('.time').cloneNode(true));

      const name = row.insertCell();
      const speaker = entry.querySelector('.talk-name');
      if (speaker) {
        const speakerControl = talkControl(entry);
        speakerControl.classList.add('glance-speaker');
        speakerControl.textContent = speaker.textContent;
        const speakerLine = document.createElement('div');
        speakerLine.className = 'glance-speaker-line';
        speakerLine.append(speakerControl);
        for (const badge of entry.querySelectorAll('.speaker-mode, .speaker-status')) {
          speakerLine.append(badge.cloneNode(true));
        }
        const title = talkControl(entry);
        title.classList.add('glance-talk-title');
        title.append(...entry.querySelector('.talk-title').cloneNode(true).childNodes);
        name.append(speakerLine, title);
      } else {
        name.textContent = entry.querySelector(':scope > p').textContent;
      }
    }

    days.append(table);
  }

  programOverview.querySelector('.glance-days').replaceChildren(days);

  const dialog = programOverview.querySelector('.glance-dialog');
  const opener = programOverview.querySelector('.glance-open');
  const overviewScroll = dialog.querySelector('.glance-scroll');
  const abstractDialog = programOverview.querySelector('.glance-abstract-dialog');
  const abstractScroll = abstractDialog?.querySelector('.glance-abstract-scroll');
  let abstractTrigger;
  let overviewPosition;

  const openAbstract = button => {
    const entry = document.getElementById(button.dataset.talk);
    const source = entry?.querySelector('details');
    if (!source) return;
    const name = abstractDialog.querySelector('.name-line');
    name.replaceChildren(entry.querySelector('.talk-name').cloneNode(true));
    const mode = entry.querySelector('.speaker-mode');
    if (mode) name.append(mode.cloneNode(true));
    abstractDialog.querySelector('.talk-affiliation').textContent = entry.querySelector('.talk-affiliation').textContent;
    abstractDialog.querySelector('.glance-abstract-datetime').textContent =
      `${entry.closest('.day').querySelector('.day-heading h3').textContent} · ${entry.querySelector('.time').textContent} (JST)`;
    abstractDialog.querySelector('#glance-abstract-title').replaceChildren(...entry.querySelector('.talk-title').cloneNode(true).childNodes);
    abstractDialog.querySelector('.glance-abstract-text').replaceChildren(
      ...Array.from(source.children).filter(node => node.tagName !== 'SUMMARY').map(node => node.cloneNode(true))
    );
    abstractTrigger = button;
    overviewPosition = { top: overviewScroll.scrollTop, left: overviewScroll.scrollLeft };
    abstractDialog.showModal();
    abstractScroll.scrollTo({ top: 0, left: 0, behavior: 'instant' });
  };
  abstractDialog?.querySelector('.glance-close').addEventListener('click', () => abstractDialog.close());
  abstractDialog?.addEventListener('close', () => {
    if (!dialog.open) return;
    // Keep both axes of the three-column overview in place when returning to it.
    abstractTrigger?.focus({ preventScroll: true });
    overviewScroll.scrollTo({ ...overviewPosition, behavior: 'instant' });
  });

  const unlockPage = () => document.documentElement.classList.remove('program-overview-open');
  const closeOverview = () => {
    if (abstractDialog?.open) abstractDialog.close();
    dialog.close();
    unlockPage();
  };

  opener.addEventListener('click', () => {
    dialog.showModal();
    document.documentElement.classList.add('program-overview-open');
  });
  dialog.querySelector('.glance-close').addEventListener('click', closeOverview);
  dialog.addEventListener('close', unlockPage);

  // A click on the shaded backdrop closes the overview; scrolling inside does not.
  const closeOnBackdrop = (panel, close) => {
    const isOutside = event => {
      const bounds = panel.getBoundingClientRect();
      return event.clientX < bounds.left || event.clientX > bounds.right ||
        event.clientY < bounds.top || event.clientY > bounds.bottom;
    };
    let startedOutside = false;
    panel.addEventListener('pointerdown', event => {
      startedOutside = event.target === panel && isOutside(event);
    });
    panel.addEventListener('click', event => {
      if (startedOutside && event.target === panel && isOutside(event)) close();
      startedOutside = false;
    });
  };
  closeOnBackdrop(dialog, closeOverview);
  if (abstractDialog) closeOnBackdrop(abstractDialog, () => abstractDialog.close());
  dialog.addEventListener('click', event => {
    const button = event.target.closest('.glance-abstract-open');
    if (button) {
      openAbstract(button);
      return;
    }

    const link = event.target.closest('a[href^="#"]');
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const target = document.getElementById(link.hash.slice(1));
    if (!target) return;
    closeOverview();
    // Let the anchor perform its normal navigation, with keyboard focus following it.
    target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  });

  programOverview.hidden = false;
}
