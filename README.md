# GOWA landing page

Static website for [GOWA](https://github.com/aldinokemal/go-whatsapp-web-multidevice) (Go WhatsApp), a self-hosted WhatsApp REST API written in Go and released under the MIT License. The page is plain HTML and CSS at the repository root. The production build uses Node.js with no package dependencies.

This site exists so the project can be hosted on [Netlify](https://www.netlify.com)'s Open Source plan. The homepage includes the text “This site is powered by Netlify” and links to the Netlify home page.

## What GOWA is

GOWA sends and receives WhatsApp messages over HTTP. One process can serve the REST API, webhooks, a Model Context Protocol (MCP) endpoint, and the web dashboard. It can connect more than one WhatsApp account at a time. The project is unofficial and is not affiliated with WhatsApp.

The page content is taken from the core repository's [`readme.md`](https://github.com/aldinokemal/go-whatsapp-web-multidevice/blob/main/readme.md). The logo at `gallery/gowa.svg` is copied from that repository's `gallery/gowa.svg`. Colors follow the light and dark palette in [gowa-ui](https://github.com/aldinokemal/gowa-ui).

## Netlify site settings

Use these values in the Netlify UI. They match [`netlify.toml`](netlify.toml).

| Setting | Value |
| --- | --- |
| Base directory | Leave blank. The site is the repository root. |
| Publish directory | `dist` |
| Build command | `node scripts/build.mjs` |

Only public site assets are copied to the publish directory. Netlify applies the CSP in `netlify.toml`, allowing search requests only to the GOWA OSS Algolia application.

## Public project search

The landing page searches English Mintlify guides by section, API and SDK guides by section, and endpoint-specific OpenAPI definitions (HTTP routes, operation IDs, parameters, request and response schemas, constraints, status codes, media types, and published examples), examples from the public n8n README, and stable GitHub releases for the core project. One submission requests the top four results for each source. Long sections are split into records and deduplicated by URL at query time. No GOWA server, crawler, WhatsApp credentials, or private user data are involved.

### First-time setup

Use Algolia application **GOWA OSS** (`UMHJRJ2P4T`). In **Settings → API Keys**, create two custom keys with these exact index restrictions. Reserve both index names for this workflow. A refresh replaces their records and settings.

| Key | ACLs | Allowed indices | Where to store it |
| --- | --- | --- | --- |
| `ALGOLIA_INDEXING_KEY` | `addObject`, `editSettings`, `deleteIndex` | `gowa_public_staging`, `gowa_public` | GitHub repository Settings → Secrets and variables → Actions → Repository secrets |
| `ALGOLIA_SEARCH_KEY` | `search` | `gowa_public` | Netlify project environment variables, available at build time |

The search key is intentionally included in public HTML. Never enter an Admin or indexing key in Netlify. The workflow uses GitHub's automatically supplied token for the public release feed.

1. After merging the workflow into the default branch, run **Actions → Refresh public search → Run workflow**. A daily run at 02:23 UTC also refreshes the index.
2. Wait for a successful run before enabling the Netlify search key. On a source or staging upload failure, the live index remains unchanged. The next run clears and rebuilds staging.
3. Deploy the landing page with the search key configured. Search for `schedule` and check that links open the original sources. Without a key, the static links still work. A new build is needed after changing the key.

The indexing workflow owns its settings. Manage searchable fields and source filters in the script. The attribution logo is from [Algolia InstantSearch](https://github.com/algolia/instantsearch), with its license in `gallery/algolia-LICENSE.txt`.

### Local checks

```sh
python3 -m unittest discover -s tests
python3 scripts/index_search.py   # fetch public sources without uploading
node scripts/build.mjs
python3 -m http.server 4173 --directory dist
```

Open `http://127.0.0.1:4173/#search`. To test real queries locally, provide the restricted search key in the build environment after the live index is populated.

## Links

- Source: https://github.com/aldinokemal/go-whatsapp-web-multidevice
- Documentation: https://gowaoss.mintlify.site/
- Docker Hub image: https://hub.docker.com/r/aldinokemal2104/go-whatsapp-web-multidevice
- License: https://github.com/aldinokemal/go-whatsapp-web-multidevice/blob/main/LICENCE.txt
- Code of Conduct: https://github.com/aldinokemal/go-whatsapp-web-multidevice/blob/main/CODE_OF_CONDUCT.md

This landing repository is also under the MIT License. See [`LICENSE`](LICENSE).
