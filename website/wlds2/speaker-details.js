// Keep speaker headers in their grid cells; only the reading area spans the row.
const speakerGrids = [...document.querySelectorAll('.speaker-grid')];

function arrangeSpeakerDetails(grid) {
  const cards = [...grid.children];
  const columns = getComputedStyle(grid).gridTemplateColumns.trim().split(/\s+/).length;
  const gridBounds = grid.getBoundingClientRect();
  const panelWidth = Math.min(gridBounds.width, 790);

  for (let start = 0; start < cards.length; start += columns) {
    const row = cards.slice(start, start + columns);
    // Clear the tallest header, including wrapped affiliations and Online labels.
    let panelTop = Math.max(...row.map(card =>
      card.querySelector('summary').getBoundingClientRect().bottom
    )) + 16;

    for (const card of row) {
      const details = card.querySelector('.speaker-talk');
      if (!details.open) continue;
      const summaryBounds = details.querySelector('summary').getBoundingClientRect();
      const panel = details.querySelector('.speaker-talk-content');
      panel.style.width = `${panelWidth}px`;
      panel.style.marginLeft = `${gridBounds.left - summaryBounds.left}px`;
      panel.style.marginTop = `${panelTop - summaryBounds.bottom}px`;
      // Several talks can stay open without their reading areas overlapping.
      panelTop += panel.getBoundingClientRect().height + 24;
    }
  }
}

for (const grid of speakerGrids) {
  for (const details of grid.querySelectorAll('.speaker-talk')) {
    const summary = details.querySelector('summary');
    summary.addEventListener('click', event => {
      event.preventDefault();
      const previousTop = summary.getBoundingClientRect().top;
      summary.focus({ preventScroll: true });
      details.open = !details.open;
      arrangeSpeakerDetails(grid);
      // Preserve the clicked position even when the browser adjusts its scroll.
      const displacement = summary.getBoundingClientRect().top - previousTop;
      if (Math.abs(displacement) > 0.5) {
        window.scrollBy({ top: displacement, behavior: 'instant' });
      }
    });
    details.addEventListener('toggle', () => arrangeSpeakerDetails(grid));
  }
}

const arrangeAllSpeakerDetails = () => speakerGrids.forEach(arrangeSpeakerDetails);
window.addEventListener('resize', arrangeAllSpeakerDetails);
document.fonts.ready.then(arrangeAllSpeakerDetails);
arrangeAllSpeakerDetails();
