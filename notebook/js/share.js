// AddToAny fills in the share links; css/post.css draws its icons in the page's own ink.
const script = document.createElement('script');
script.src = 'https://static.addtoany.com/menu/page.js';
script.async = true;
addEventListener('load', () => document.body.append(script)); // Never hold up the page for it.
