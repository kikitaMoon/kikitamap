const dialog = document.querySelector('#search');
const input = dialog.querySelector('input');
const statusLine = dialog.querySelector('[role="status"]');
const results = dialog.querySelector('ul');
let posts;

async function loadPosts() {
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
    const body = template.content.textContent.replace(/\s+/g, ' ');
    return { title, url, text: `${title} ${body}`.toLowerCase() };
  }).sort((a, b) => b.url.slice(1, 11).localeCompare(a.url.slice(1, 11)));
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
  for (const post of matches) {
    const item = document.createElement('li');
    const link = document.createElement('a');
    link.href = post.url;
    const title = document.createElement('span');
    title.textContent = post.title;
    const date = document.createElement('time');
    date.textContent = post.url.slice(1, 11).replaceAll('/', '.');
    link.append(title, date);
    item.append(link);
    results.append(item);
  }
}

document.querySelector('#open-search').addEventListener('click', async () => {
  dialog.showModal();
  if (!posts) {
    statusLine.textContent = '正在加载文章…';
    try {
      posts = await loadPosts();
    } catch (error) {
      console.error(error);
      statusLine.textContent = '文章索引加载失败，请关闭后重新打开搜索';
      return;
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
