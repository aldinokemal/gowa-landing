// Publish only the static site, including only the browser's public search key.
import { cpSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';

mkdirSync('dist', { recursive: true });
for (const asset of ['gallery', 'app.js', 'search.js', 'styles.css', 'LICENSE']) {
  cpSync(asset, 'dist/' + asset, { recursive: true });
}
const key = process.env.ALGOLIA_SEARCH_KEY || '';
if (key && !/^[a-f0-9]{32}$/i.test(key)) throw new Error('Expected a standard Algolia search key');
writeFileSync('dist/index.html', readFileSync('index.html', 'utf8')
  .replace('data-search-key=""', () => 'data-search-key="' + key + '"'));
