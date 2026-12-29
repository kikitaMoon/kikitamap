// Disqus comments and counts, with the same addresses and identifiers as the current site.
const settings = JSON.parse(document.querySelector('#disqus-config').textContent);
const thread = document.querySelector('#disqus_thread');

function service(file, attributes = {}, failed) {
  const script = Object.assign(document.createElement('script'), { src: `https://${settings.shortname}.disqus.com/${file}`, async: true, onerror: failed });
  for (const [name, value] of Object.entries(attributes)) script.setAttribute(name, value);
  document.body.append(script);
}

// Disqus is slow or blocked for some readers, so it always waits until the page itself is ready.
if (document.querySelector('.disqus-comment-count')) addEventListener('load', () => service('count.js', { id: 'dsq-count-scr' }));

if (settings.thread && thread) {
  const section = document.querySelector('#comments');
  const button = section.querySelector('button');
  const status = section.querySelector('.comments-status');
  let state = ''; // '', 'loading', 'ready', 'failed', or 'stale' when the page changed while the comments were closed
  let timer;
  let leave = () => {}; // Stops holding the page at the comments; see go().

  function wait() {
    state = 'loading';
    status.textContent = '';
    clearTimeout(timer);
    timer = setTimeout(fail, 15000);
  }
  function fail() {
    clearTimeout(timer);
    state = 'failed';
    status.textContent = 'The comments are not available.';
  }
  window.disqus_config = function() {
    this.page.url = settings.url;
    this.page.identifier = settings.identifier;
    this.page.title = settings.title;
    this.callbacks.onReady = [() => {
      clearTimeout(timer);
      state = 'ready';
      status.textContent = '';
      setTimeout(leave, 3000); // Disqus still grows a little.
    }];
  };
  function load() {
    if (state === 'loading' || state === 'ready') return;
    wait();
    if (window.DISQUS) window.DISQUS.reset({ reload: true, config: window.disqus_config });
    else service('embed.js', { 'data-timestamp': Date.now() }, fail);
  }
  // Disqus reads the colours and the address only when it loads, so it has to load again after a change.
  function reload() {
    if (!state || !window.DISQUS) return;
    state = 'stale';
    if (!thread.hidden) load();
  }
  function show(open) {
    thread.hidden = !open;
    status.hidden = !open;
    button?.setAttribute('aria-expanded', open);
    if (open) load();
  }

  if (button) {
    button.hidden = false;
    button.addEventListener('click', () => show(thread.hidden));
  } else {
    const watch = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      watch.disconnect();
      load();
    }, { rootMargin: '800px' });
    addEventListener('load', () => watch.observe(section));
  }
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', reload);

  // Links to the comments, or to one comment, open them and go there.
  const leadsHere = hash => /^#(disqus_thread|comments|comment-\d+)$/.test(hash);
  function go() {
    leave();
    if (location.hash.startsWith('#comment-')) reload();
    show(true);
    const jump = () => section.scrollIntoView({ behavior: 'instant' });
    // Pictures above and Disqus below may still be loading, so hold the comments in view until they are ready or the reader
    // moves. If the page is already further down, Disqus has gone to a single comment.
    const resized = new ResizeObserver(() => { if (section.getBoundingClientRect().top > 0) jump(); });
    const moves = ['wheel', 'touchmove', 'keydown', 'pointerdown'];
    leave = () => { resized.disconnect(); moves.forEach(type => removeEventListener(type, leave)); };
    moves.forEach(type => addEventListener(type, leave, { passive: true }));
    jump();
    if (state === 'ready') leave();
    else resized.observe(document.body);
  }
  if (leadsHere(location.hash)) go();
  addEventListener('hashchange', () => { if (leadsHere(location.hash)) go(); });
  // Following the same link twice does not change the address.
  document.addEventListener('click', event => {
    const link = event.target.closest?.('a[href*="#"]');
    if (link && link.href === location.href && leadsHere(link.hash) && !event.metaKey && !event.ctrlKey && !event.shiftKey) go();
  });
}
