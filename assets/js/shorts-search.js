// Shorts page: the search box beside the section buttons.
//
// As you type, only the shorts that match stay on the page, still grouped
// under One-offs and each series; sections with no matches are hidden, and the
// counts on the buttons and headings change to match.
//
// It matches the titles straight away. The captions, notes and transcripts are
// in data/shorts-text.json (the same file the pop-up uses), which is fetched
// the first time someone clicks or types in the box, and then searched too.
//
// Every word typed has to appear somewhere, in any order, as the start of a
// word: "ice" finds "ice" and "icefield" but not "notice", and half-typed
// words already match. Capitals and accents don't matter. The search is kept in the address (?q=...) so it can be shared.
(() => {
  const input = document.getElementById('shorts-search');
  if (!input) return;
  const status = document.querySelector('.shorts-search__status');
  const sections = [...document.querySelectorAll('.shorts-section')];
  const cards = [...document.querySelectorAll('.shorts-section .short-card')];

  // lower case, accents off, punctuation as spaces
  const plain = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
    .replace(/[’']/g, '').replace(/[^a-z0-9]+/g, ' ');
  const untag = s => (s || '').replace(/<[^>]*>/g, ' ').replace(/&[a-z#0-9]+;/gi, ' ');

  // what each card can be found by: its title and section for now, more once the text loads
  const found = new Map(cards.map(li => {
    const sec = li.closest('.shorts-section').querySelector('h2').textContent;
    return [li, ' ' + plain(li.textContent + ' ' + sec) + ' '];
  }));

  let loading = null;
  function loadText() {
    loading = loading || fetch('/data/shorts-text.json', {cache: 'no-cache'})
      .then(r => r.json())
      .then(text => {
        for (const li of cards) {
          const s = text[li.querySelector('[data-short]').dataset.short];
          if (s) found.set(li, found.get(li) + plain([s.group, s.caption, s.notes, s.transcript].map(untag).join(' ')) + ' ');
        }
        filter();
      })
      .catch(() => {});   // titles still work
    return loading;
  }

  // the counts as built, to put back when the box is cleared
  for (const sec of sections) {
    const meta = sec.querySelector('.shorts-section__meta');
    if (meta) meta.dataset.all = meta.textContent;
  }
  const chips = [...document.querySelectorAll('.shorts-nav a[href^="#"]')];

  function filter() {
    const words = plain(input.value).split(' ').filter(Boolean);
    let total = 0;
    for (const sec of sections) {
      let shown = 0;
      for (const li of sec.querySelectorAll('.short-card')) {
        const hit = words.every(w => found.get(li).includes(' ' + w));   // at the start of a word
        li.hidden = !hit;
        if (hit) shown++;
      }
      total += shown;
      sec.hidden = shown === 0;
      const meta = sec.querySelector('.shorts-section__meta');
      if (meta) meta.textContent = words.length ? `${shown} of ${meta.dataset.all}` : meta.dataset.all;
      const chip = chips.find(a => a.getAttribute('href') === '#' + sec.id);
      if (chip) {
        chip.parentElement.hidden = shown === 0;
        const n = chip.querySelector('span');
        if (n) n.textContent = shown;
      }
    }
    // hide the "| SERIES" divider and label if no series has a match
    const anySeries = sections.some(s => s.id !== 'one-offs' && !s.hidden);
    document.querySelectorAll('.shorts-nav__divider, .shorts-nav__label')
      .forEach(el => { el.hidden = !anySeries; });

    status.textContent = !words.length ? ''
      : total ? `${total} ${total === 1 ? 'short matches' : 'shorts match'} “${input.value.trim()}”`
      : `No shorts match “${input.value.trim()}”`;
    status.classList.toggle('is-empty', words.length > 0 && total === 0);
  }

  let timer;
  input.addEventListener('input', () => {
    loadText();   // usually already started when the box was clicked
    clearTimeout(timer);
    timer = setTimeout(() => {
      filter();
      const url = new URL(location.href);
      if (input.value.trim()) url.searchParams.set('q', input.value.trim());
      else url.searchParams.delete('q');
      history.replaceState(null, '', url);
    }, 120);
  });
  input.addEventListener('focus', loadText, {once: true});
  input.addEventListener('keydown', e => {
    if (e.key === 'Escape' && input.value) { input.value = ''; input.dispatchEvent(new Event('input')); }
    if (e.key === 'Enter') input.blur();   // closes the keyboard on phones
  });

  // The search sits on the same line as the section buttons. If they don't
  // both fit, move the search to its own line rather than hide buttons.
  const page = document.querySelector('.shorts-page');
  const row = document.querySelector('.shorts-bar ul');
  function fit() {
    page.classList.remove('is-stacked-search');
    page.classList.toggle('is-stacked-search', row.scrollWidth > row.clientWidth + 1);
  }
  fit();
  addEventListener('resize', fit);
  document.fonts && document.fonts.ready.then(fit);   // widths change once the fonts load

  // arriving with ?q=... (a shared search)
  const q = new URLSearchParams(location.search).get('q');
  if (q) { input.value = q; filter(); loadText(); }
})();
