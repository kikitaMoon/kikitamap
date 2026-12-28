NexT.utils.registerExtURL();

// Keep full-size images accessible even when the gallery CDN is unavailable.
document.querySelectorAll('.post-body img').forEach(image => {
  if (image.closest('a')) return;
  const link = document.createElement('a');
  link.href = image.src;
  link.dataset.fancybox = 'default';
  link.dataset.caption = image.title || image.alt;
  link.setAttribute('aria-label', link.dataset.caption || image.src.split('/').pop());
  image.wrap(link);
});

document.addEventListener('DOMContentLoaded', () => {
  if (window.Fancybox) Fancybox.bind('[data-fancybox]');
});

// Preserve NexT's automatic reading position without loading its sidebar and motion code.
if (CONFIG.bookmark.save === 'auto') {
  const key = 'bookmark' + location.pathname;
  if (!location.hash && localStorage.getItem(key)) {
    window.addEventListener('load', () => window.scrollTo(0, Number(localStorage.getItem(key))));
  }
  window.addEventListener('pagehide', () => localStorage.setItem(key, window.scrollY));
}
