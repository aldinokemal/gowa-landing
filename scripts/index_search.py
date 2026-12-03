"""Collect public GOWA resources. Run without --publish for a read-only check."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from html.parser import HTMLParser
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DOCS = "https://gowaoss.mintlify.site"
CORE = "aldinokemal/go-whatsapp-web-multidevice"
N8N = "aldinokemal/n8n-node-gowa"
INDEX = "gowa_public"
STAGE = INDEX + "_staging"


def request(url, method="GET", data=None, headers=None):
    req = Request(url, None if data is None else json.dumps(data).encode(), method=method,
                  headers={"User-Agent": "gowa-landing-search", **(headers or {})})
    with urlopen(req, timeout=30) as response:
        return response.read().decode()


def records(source, title, url, body, date=""):
    # Split long sections on words to stay below Algolia's record-size limit.
    words = body.split()
    chunks, chunk, size = [], [], 0
    for word in (part for w in words for part in (w[i:i+1200] for i in range(0, len(w), 1200))):
        size += len(word.encode()) + 1
        if size > 5600 and chunk:
            chunks.append(" ".join(chunk))
            chunk, size = [], len(word.encode()) + 1
        chunk.append(word)
    chunks.append(" ".join(chunk))
    for i, content in enumerate(chunks):
        yield dict(objectID=hashlib.sha256(f"{url}#{i}".encode()).hexdigest(),
                   source=source, title=title, url=url, content=content, date=date, language="en")


class Guide(HTMLParser):
    """Use published heading IDs, including Mintlify's disambiguation of duplicates."""
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.heading = False
        self.sections = []
        self.skip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if not self.depth:
            if tag == "div" and attrs.get("id") == "content":
                self.depth = 1
                self.sections.append(("", [], []))
            return
        if tag == "div":
            self.depth += 1
        if tag in ("style", "script", "svg", "button") and not self.skip:
            self.skip = tag
        if tag == "h2" and attrs.get("id"):
            self.sections.append((attrs["id"], [], []))
            self.heading = True

    def handle_endtag(self, tag):
        if self.depth:
            if tag == "div":
                self.depth -= 1
            if tag == self.skip:
                self.skip = None
            if tag == "h2":
                self.heading = False

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.sections[-1][1 if self.heading else 2].append(data)


def catalog(text):
    for line in text.splitlines():
        if not line.startswith("- ["):
            continue
        title, delimiter, target = line[3:].partition("](")
        url, closing, suffix = target.partition(")")
        if not (title and delimiter and closing and url.startswith("https://") and url.endswith(".md")):
            continue
        if suffix and not suffix.startswith(": "):
            continue
        description = suffix.removeprefix(": ")
        parsed = urlsplit(url)
        if parsed.hostname in ("gowaoss.mintlify.app", "gowaoss.mintlify.site"):
            yield title, DOCS + parsed.path[:-3], description


def guide(page):
    title, url, desc = page
    doc = Guide()
    doc.feed(request(url))
    if not doc.sections:
        raise ValueError(f"Missing documentation content at {url}")
    result = []
    for anchor, heading, content in doc.sections:
        label = title + (" · " + " ".join(" ".join(heading).split()) if anchor else "")
        result.extend(records("Docs", label, url + ("#" + anchor if anchor else ""),
                              ("" if anchor else desc + " ") + " ".join(content)))
    return result


# Mintlify publishes the operation and its referenced components together on
# each endpoint's Markdown page. Its fence also identifies the canonical route.
def endpoint(page):
    title, url, description = page
    markdown = request(url + ".md")
    block = re.search(
        r"^(?P<fence>`{3,})ya?ml [^\n]+? (?P<method>get|post|put|patch|delete|head|options|trace) "
        r"(?P<path>/\S*)[ \t]*\n(?P<spec>.*?)^(?P=fence)[ \t]*$",
        markdown, re.M | re.S | re.I)
    if not block:
        raise ValueError(f"Missing OpenAPI operation at {url}")
    spec = block["spec"]
    start = re.search(r"^paths:\s*$", spec, re.M)
    if not start or not re.search(r"^  " + re.escape(block["path"]) + r":\s*$", spec[start.end():], re.M):
        raise ValueError(f"Missing published route at {url}")
    route = f"{block['method'].upper()} {block['path']}"
    # Keep request and response definitions, examples, operation IDs, parameter
    # constraints and referenced schemas. Omit repeated project-wide metadata.
    return list(records("Docs", f"{title} · {route}", url, description + " " + spec[start.start():]))


def docs():
    root = request(DOCS + "/llms.txt")
    pages = list(catalog(root.split("## Guide\n", 1)[1].split("\n## ", 1)[0]))
    api_index = request(DOCS + "/_llms/en/api-reference.txt")
    operations = list(catalog(api_index.split("### WhatsApp API\n", 1)[1].split("\n### ", 1)[0]))
    operation_urls = {url for _, url, _ in operations}
    guides = [page for page in catalog(api_index) if page[1] not in operation_urls]
    if not pages or not operations or not guides:
        raise ValueError("Empty English guide or API catalog")
    with ThreadPoolExecutor(max_workers=4) as pool:
        for sections in pool.map(guide, pages + guides):
            yield from sections
        for chunks in pool.map(endpoint, operations):
            yield from chunks


def examples(readme):
    for match in re.finditer(r"^### Example: ([^\n]+)\n(.*?)(?=(?:^#{1,3} )|(?:\Z))", readme, re.M | re.S):
        title, body = match.groups()
        anchor = re.sub(r"[^\w -]", "", "example: " + title.lower()).replace(" ", "-")
        yield from records("n8n", title, f"https://github.com/{N8N}#"+anchor, body)


def releases():
    headers = {}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    page = 1
    while True:
        url = f"https://api.github.com/repos/{CORE}/releases?per_page=100&page={page}"
        try:
            items = json.loads(request(url, headers=headers))
        except HTTPError as error:
            if error.code in (403, 429) and error.headers.get("X-RateLimit-Remaining") == "0":
                raise RuntimeError("GitHub release API rate limit reached. Retry after the reset "
                                   "or provide a read-only GITHUB_TOKEN for the dry run.") from error
            raise
        for item in items:
            if not item["draft"] and not item["prerelease"]:
                tag = item["tag_name"]
                title = item["name"] or tag
                yield from records("Release", title if tag in title else f"{tag} · {title}",
                                   item["html_url"], item["body"] or "", item["published_at"][:10])
        if len(items) < 100:
            break
        page += 1


def collect():
    rows = [*docs(), *examples(request(f"https://raw.githubusercontent.com/{N8N}/main/README.md")), *releases()]
    if {r["source"] for r in rows} != {"Docs", "n8n", "Release"}:
        raise ValueError("A required source returned no records")
    if len({r["objectID"] for r in rows}) != len(rows):
        raise ValueError("Duplicate search records")
    return rows


def publish(rows):
    app = os.environ["ALGOLIA_APP_ID"]
    if not re.fullmatch(r"[A-Z0-9]+", app):
        raise ValueError("Invalid Algolia application ID")
    headers = {"X-Algolia-Application-Id": app, "X-Algolia-API-Key": os.environ["ALGOLIA_INDEXING_KEY"],
               "Content-Type": "application/json"}
    base = f"https://{app}.algolia.net/1/indexes/{STAGE}"

    def task(method, path, data):
        task_id = json.loads(request(base + path, method, data, headers))["taskID"]
        for _ in range(180):
            if json.loads(request(f"{base}/task/{task_id}", headers=headers))["status"] == "published":
                return
            time.sleep(1)
        raise TimeoutError(f"Algolia task {task_id} is still pending")

    task("PUT", "/settings", {"searchableAttributes": ["title", "content", "source"],
                              "attributesForFaceting": ["filterOnly(source)"],
                              "attributeForDistinct": "url", "distinct": True})
    task("POST", "/clear", {})
    for start in range(0, len(rows), 200):
        task("POST", "/batch", {"requests": [{"action": "addObject", "body": row} for row in rows[start:start+200]]})
    task("POST", "/operation", {"operation": "move", "destination": INDEX})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    rows = collect()
    print("Public records:", dict(Counter(row["source"] for row in rows)), flush=True)
    if args.publish:
        publish(rows)
