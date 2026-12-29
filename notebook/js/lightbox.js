// Open photographs full size. Fancybox loads on the first click; if it cannot, the image file opens.
const CDN = 'https://cdnjs.cloudflare.com/ajax/libs/fancyapps-ui/5.0.31/fancybox/fancybox';
let ready;

function add(tag, attributes) {
  return new Promise((resolve, reject) => {
    const node = Object.assign(document.createElement(tag), attributes, { crossOrigin: 'anonymous', onload: resolve, onerror: reject });
    document.head.append(node);
  });
}
function load() {
  ready ??= Promise.all([
    add('link', { rel: 'stylesheet', href: `${CDN}.css`, integrity: 'sha256-gkQVf8UKZgQ0HyuxL/VnacadJ+D2Kox2TCEBuNQg5+w=' }),
    add('script', { src: `${CDN}.umd.js`, integrity: 'sha256-a+H7FYzJv6oU2hfsfDGM2Ohw/cR9v+hPfxHCLdmCrE8=' }),
  ]);
  return ready;
}

const pictures = [...document.querySelectorAll('.post .post-body img')].filter(image => !image.closest('a')).map(image => {
  const link = document.createElement('a');
  link.href = image.src;
  link.className = 'picture';
  const caption = image.title || image.alt;
  link.setAttribute('aria-label', caption || image.src.split('/').pop());
  image.before(link);
  link.append(image);
  return { link, src: image.src, caption };
});
pictures.forEach(({ link }, startIndex) => link.addEventListener('click', async event => {
  if (event.metaKey || event.ctrlKey || event.shiftKey) return;
  event.preventDefault();
  try {
    await load();
    Fancybox.show(pictures.map(({ src, caption }) => ({ src, caption, type: 'image' })), { startIndex });
  } catch {
    location.href = link.href;
  }
}));
