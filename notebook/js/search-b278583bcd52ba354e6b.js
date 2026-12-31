// Search only on demand. Older deployments may have only the XML index.
const dialog = document.querySelector('#search');
const input = dialog.querySelector('input');
const statusLine = dialog.querySelector('[role="status"]');
const results = dialog.querySelector('ul');
let posts;
let pending;

async function loadPosts() {
  let rows;
  try {
    const response = await fetch('/search.json');
    if (!response.ok) throw new Error(`Search index: ${response.status}`);
    rows = await response.json();
    if (!Array.isArray(rows) || !rows.length || !rows.every(row =>
      Array.isArray(row) && row.length === 3 && row.every(value => typeof value === 'string'))) {
      throw new Error('Invalid compact search index');
    }
  } catch (error) {
    console.warn('Using XML search index.', error);
    rows = await loadXML();
  }
  return rows.map(([title, url, body]) => ({ title, url, body, text: `${title} ${body}`.toLowerCase() }))
    .sort((a, b) => b.url.slice(1, 11).localeCompare(a.url.slice(1, 11)));
}

async function loadXML() {
  const response = await fetch('/search.xml');
  if (!response.ok) throw new Error(`Search index: ${response.status}`);
  const xml = new DOMParser().parseFromString(await response.text(), 'application/xml');
  const entries = xml.querySelectorAll('entry');
  if (!entries.length) throw new Error('Invalid search index');
  // Parse Hexo's HTML fragments without loading images or running scripts.
  const template = document.createElement('template');
  return Array.from(entries, entry => {
    const title = entry.querySelector('title').textContent;
    const url = entry.querySelector('url').textContent;
    template.innerHTML = entry.querySelector('content').textContent;
    template.content.querySelectorAll('script, style').forEach(node => node.remove());
    const body = template.content.textContent.replace(/\s+/g, ' ').trim();
    return [title, url, body];
  });
}

// Append text with the searched words marked.
function append(parent, text, words) {
  const pattern = words.map(word => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
  for (const part of text.split(new RegExp(`(${pattern})`, 'i'))) {
    if (!part) continue;
    const marked = words.includes(part.toLowerCase());
    const node = marked ? document.createElement('mark') : document.createTextNode(part);
    if (marked) node.textContent = part;
    parent.append(node);
  }
}

function result(post, words) {
  const item = document.createElement('li');
  const link = document.createElement('a');
  const date = document.createElement('time');
  const title = document.createElement('span');
  link.href = post.url;
  date.textContent = post.url.slice(1, 11).replaceAll('/', '.');
  append(title, post.title, words);
  link.append(date, title);
  const at = Math.min(...words.map(word => post.body.toLowerCase().indexOf(word)).filter(index => index >= 0));
  if (Number.isFinite(at)) {
    const quote = document.createElement('p');
    const from = Math.max(0, at - 24);
    append(quote, `${from ? '…' : ''}${post.body.slice(from, at + 60)}…`, words);
    link.append(quote);
  }
  item.append(link);
  return item;
}

function search() {
  if (!posts) return;
  results.replaceChildren();
  const query = input.value.trim().toLowerCase();
  if (!query) {
    statusLine.textContent = `输入关键词，搜索全部 ${posts.length} 篇文章`;
    return;
  }
  const words = query.split(/\s+/);
  const matches = posts.filter(post => words.every(word => post.text.includes(word)));
  statusLine.textContent = matches.length ? `找到 ${matches.length} 篇文章` : '没有找到相关文章，请换个关键词';
  results.append(...matches.map(post => result(post, words)));
}

document.querySelector('#open-search').addEventListener('click', async () => {
  dialog.showModal();
  if (!posts) {
    statusLine.textContent = '正在加载文章…';
    try {
      pending ??= loadPosts();
      posts = await pending;
    } catch (error) {
      console.error(error);
      statusLine.textContent = '文章索引加载失败，请关闭后重新打开搜索';
      return;
    } finally {
      pending = null;
    }
  }
  search();
});
input.addEventListener('input', search);
input.addEventListener('keydown', event => {
  if (event.isComposing) return;
  if (event.key === 'Enter') results.querySelector('a')?.click();
  if (event.key === 'Escape') {
    event.preventDefault();
    dialog.close();
  }
});
document.querySelector('#clear-search').addEventListener('click', () => {
  input.value = '';
  search();
  input.focus();
});
document.querySelector('#close-search').addEventListener('click', () => dialog.close());
