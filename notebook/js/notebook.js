// The ink line, table of contents, bookmark, back to top and home filters.
const lines = [...document.querySelectorAll('.ink-line i')];
const tools = document.querySelector('.reading-tools');
const key = 'bookmark' + location.pathname; // Same key as the current site, so saved places carry over.
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const wide = matchMedia('(min-width: 721px)');

const toggle = document.querySelector('#theme-toggle');
const deviceTheme = matchMedia('(prefers-color-scheme: dark)');
function updateTheme() {
  const mode = document.documentElement.style.colorScheme || (deviceTheme.matches ? 'dark' : 'light');
  const next = mode === 'dark' ? 'light' : 'dark';
  if (toggle.dataset.next === next) return;
  toggle.dataset.next = next;
  toggle.title = toggle.dataset[next];
  toggle.setAttribute('aria-label', toggle.title);
  dispatchEvent(new Event('themechange'));
}
updateTheme();
deviceTheme.addEventListener('change', updateTheme);
if (notebookStorage) {
  toggle.hidden = false;
  toggle.addEventListener('click', () => {
    try {
      notebookStorage.setItem(themeKey, toggle.dataset.next);
      applyTheme(toggle.dataset.next);
    } catch (error) {
      if (!(error instanceof DOMException)) throw error;
      console.warn('Cannot save theme; following the device.', error);
      applyTheme(null);
      toggle.hidden = true;
    }
    updateTheme();
  });
  addEventListener('storage', event => {
    if (event.key === themeKey || event.key === null) {
      applyTheme(event.newValue);
      updateTheme();
    }
  });
  addEventListener('pageshow', event => {
    if (event.persisted) {
      applyTheme(notebookStorage.getItem(themeKey));
      updateTheme();
    }
  });
}

// Break long Chinese titles between words, never inside one.
if (window.Intl?.Segmenter) {
  const segmenter = new Intl.Segmenter('zh', { granularity: 'word' });
  document.querySelectorAll('main h1, main h2.post-title, .about h2').forEach(title => {
    const texts = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (texts.nextNode()) if (/[\u4e00-\u9fff]/.test(texts.currentNode.data)) nodes.push(texts.currentNode);
    nodes.forEach(node => node.replaceWith(...[...segmenter.segment(node.data)].flatMap(({ segment, isWordLike }, index) =>
      index && isWordLike ? [document.createElement('wbr'), segment] : [segment])));
  });
}

const links = [...document.querySelectorAll('.toc a')];
const headings = links.map(link => document.getElementById(decodeURIComponent(link.hash.slice(1))));

// How much of the page has been read at a scroll position, and how far down a list the ink then reaches.
const readAt = top => Math.min(1, (top + innerHeight) / document.documentElement.scrollHeight);
// Along a list it starts halfway down the window and reaches the bottom at the end of the page.
function inkAt(top) {
  const rest = document.documentElement.scrollHeight - innerHeight;
  return top + (rest > 0 ? .5 + Math.min(1, top / rest) / 2 : 1) * innerHeight;
}
// The same place as a share of one line. In a post the line follows the window; in a list it is as long as the list.
function share(line, top) {
  if (!line.parentElement.classList.contains('axis')) return readAt(top);
  const box = line.getBoundingClientRect();
  return box.height ? Math.max(0, Math.min(1, (inkAt(top) - box.top - scrollY) / box.height)) : 0;
}

function update() {
  lines.forEach(line => line.style.setProperty('--read', share(line, scrollY).toFixed(4)));
  tools.classList.toggle('on', scrollY > innerHeight * .4);
  if (!links.length) return;
  let current = headings.findLastIndex(heading => heading && heading.getBoundingClientRect().top < innerHeight * .3);
  links.forEach((link, index) => index === current ? link.setAttribute('aria-current', 'location') : link.removeAttribute('aria-current'));
}

let waiting = false;
function schedule() {
  if (waiting) return;
  waiting = true;
  requestAnimationFrame(() => { waiting = false; update(); });
}
addEventListener('scroll', schedule, { passive: true });
addEventListener('resize', schedule);
new ResizeObserver(schedule).observe(document.body);
update();

// The contents sit open in the margin, and folded above the text on a phone.
const toc = document.querySelector('.toc');
if (toc) {
  const fold = () => { toc.open = wide.matches; };
  wide.addEventListener('change', fold);
  fold();
}

document.querySelector('#back-to-top').addEventListener('click', () => {
  scrollTo({ top: 0, behavior: calm.matches ? 'instant' : 'smooth' });
});

// Leave a small mark on the line where the reader stopped.
function mark() {
  const saved = Number(notebookStorage?.getItem(key));
  if (!saved) return;
  const line = lines.findLast(each => share(each, saved) > 0) || lines[0];
  const tick = document.querySelector('.ink-line b') || document.createElement('b');
  line.append(tick);
  tick.style.top = `${share(line, saved) * 100}%`;
}
const save = () => notebookStorage?.setItem(key, scrollY);
document.querySelector('#bookmark').hidden = !notebookStorage;
document.querySelector('#bookmark').addEventListener('click', () => { save(); mark(); });
addEventListener('pagehide', save);
if (!location.hash && Number(notebookStorage?.getItem(key))) {
  history.scrollRestoration = 'manual';
  const place = Number(notebookStorage.getItem(key));
  const restore = () => scrollTo({ top: place, behavior: 'instant' });
  let moved = false;
  for (const type of ['wheel', 'touchmove', 'keydown', 'pointerdown']) addEventListener(type, () => { moved = true; }, { once: true, passive: true });
  restore();
  addEventListener('load', () => { if (!moved) restore(); }); // Again once pictures have their height.
}

// Home: filter the recent list in place. Without this script the links open the category pages.
const recent = document.querySelector('.recent');
if (recent) {
  const filters = [...recent.querySelectorAll('.filters a')];
  const more = recent.querySelector('.more');
  const show = chosen => {
    const { practice } = chosen.dataset;
    filters.forEach(link => link === chosen ? link.setAttribute('aria-current', 'true') : link.removeAttribute('aria-current'));
    recent.querySelectorAll('.entry').forEach(entry => {
      entry.hidden = practice ? entry.dataset.practice !== practice : !('recent' in entry.dataset);
    });
    more.href = practice ? chosen.href : '/archives/';
    more.querySelector('span').textContent = practice ? `${chosen.textContent} ` : '';
  };
  const fromAddress = () => {
    const name = new URLSearchParams(location.search).get('category');
    return filters.find(link => link.textContent === name) || filters[0];
  };
  filters.forEach(link => link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    show(link);
    history.replaceState(null, '', link.dataset.practice ? `?category=${encodeURIComponent(link.textContent)}` : '/');
  }));
  show(fromAddress());
}
