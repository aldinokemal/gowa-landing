(() => {
  const key = document.getElementById('search').dataset.searchKey;
  if (!key) return;
  const form = document.getElementById('resource-form');
  const input = document.getElementById('resource-query');
  const status = document.getElementById('search-status');
  const list = document.getElementById('search-results');
  const app = 'UMHJRJ2P4T';
  const resources = {
    Docs: 'https://gowaoss.mintlify.site/',
    n8n: 'https://github.com/aldinokemal/n8n-node-gowa#',
    Release: 'https://github.com/aldinokemal/go-whatsapp-web-multidevice/releases/',
  };
  let active;
  function reset() {
    active?.abort();
    active = undefined;
    list.replaceChildren();
    status.textContent = '';
  }
  form.hidden = false;
  form.querySelectorAll('[data-query]').forEach(button => {
    button.addEventListener('click', () => {
      input.value = button.dataset.query;
      form.requestSubmit();
    });
  });
  input.addEventListener('input', reset);
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    reset();
    const query = input.value.trim();
    if (!query) return;
    const controller = new AbortController();
    active = controller;
    const timeout = setTimeout(() => controller.abort(), 12000);
    status.textContent = 'Searching…';
    try {
      const response = await fetch('https://' + app + '-dsn.algolia.net/1/indexes/*/queries', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Algolia-Application-Id': app, 'X-Algolia-API-Key': key },
        body: JSON.stringify({ requests: Object.keys(resources).map(source => ({
          indexName: 'gowa_public', params: new URLSearchParams({ query, hitsPerPage: '4',
            filters: 'source:' + source, attributesToSnippet: 'content:30',
            highlightPreTag: '\uE000', highlightPostTag: '\uE001', attributesToRetrieve: 'source,title,url,content,date' }).toString(),
        })) }),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error('Search unavailable');
      const { results } = await response.json();
      if (active !== controller) return;
      for (const hit of results.flatMap(result => result.hits)) {
        if (!Object.hasOwn(resources, hit.source) || !hit.url.startsWith(resources[hit.source])) continue;
        const item = document.createElement('li');
        const label = document.createElement('small');
        label.textContent = [hit.source, hit.date].filter(Boolean).join(' · ');
        const link = document.createElement('a');
        link.href = hit.url;
        link.textContent = hit.title;
        const snippet = document.createElement('span');
        snippet.textContent = hit._snippetResult?.content?.value?.replace(/[\uE000\uE001]/g, '') || (hit.content.length > 180 ? hit.content.slice(0, 180) + '…' : hit.content);
        item.append(label, link, snippet);
        list.append(item);
      }
      status.textContent = list.children.length ? 'Showing ' + list.children.length + ' results.' : 'No results. Try another term or browse below.';
    } catch {
      if (active === controller) status.textContent = 'Search is unavailable. Try again or browse the sources below.';
    } finally {
      clearTimeout(timeout);
    }
  });
})();
