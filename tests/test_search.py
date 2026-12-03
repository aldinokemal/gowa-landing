import json
import unittest
from unittest.mock import patch

from scripts import index_search as search


class SearchTests(unittest.TestCase):
    def test_published_anchor_and_content_boundary(self):
        with patch.object(search, "request", return_value='<nav>menu</nav><div id="content">intro'
                          '<h2 id="mcp-2"><span>MCP</span></h2><div>oauth</div></div>footer'):
            page, section = search.guide(("Setup", search.DOCS + "/setup", "Guide"))
        self.assertEqual(section["title"], "Setup · MCP")
        self.assertTrue(section["url"].endswith("#mcp-2"))
        self.assertEqual(section["content"], "oauth")
        self.assertEqual(page["content"], "Guide intro")

    def test_endpoint_keeps_route_and_referenced_schema_details(self):
        export = """## OpenAPI
````yaml /openapi.yml post /send/example
openapi: 3.0.0
info:
  description: repeated boilerplate
paths:
  /send/example:
    post:
      operationId: sendExample
      responses:
        '200':
          $ref: '#/components/responses/ExampleResponse'
components:
  responses:
    ExampleResponse:
      description: example response_field
````
footer
"""
        page = ("Send example", search.DOCS + "/api-reference/send/example", "Guide")
        with patch.object(search, "request", return_value=export):
            row, = search.endpoint(page)
        self.assertEqual(row["title"], "Send example · POST /send/example")
        self.assertIn("response_field", row["content"])
        self.assertIn("sendExample", row["content"])
        self.assertNotIn("boilerplate", row["content"])
        self.assertNotIn("footer", row["content"])
        for broken in (export.replace("  /send/example:", "  /other:"), export.replace("````yaml", "````text")):
            with patch.object(search, "request", return_value=broken), self.assertRaises(ValueError):
                search.endpoint(page)

    def test_long_unbroken_example_is_not_truncated(self):
        token = "a" * 6000 + "exampleTail"
        rows = list(search.records("Docs", "Example", search.DOCS, token))
        self.assertEqual("".join(r["content"].replace(" ", "") for r in rows), token)

    def test_examples_are_limited_to_example_sections(self):
        rows = list(search.examples("## Setup\nignore\n### Example: Send Media\nUpload a file\n## Other\nstop"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["content"], "Upload a file")
        self.assertTrue(rows[0]["url"].endswith("#example-send-media"))

    def test_long_record_has_distinct_ids_and_same_link(self):
        rows = list(search.records("Docs", "Setup", search.DOCS, "média " * 4000))
        self.assertGreater(len(rows), 1)
        self.assertEqual(len({r["objectID"] for r in rows}), len(rows))
        self.assertEqual({r["url"] for r in rows}, {search.DOCS})
        self.assertTrue(all(len(json.dumps(r, ensure_ascii=False).encode()) < 10000 for r in rows))

    def test_only_stable_public_releases(self):
        item = dict(draft=False, prerelease=False, tag_name="v1", name="Stable", body="notes",
                    published_at="2026-01-01T00:00:00Z", html_url="https://github.com/example")
        payload = [item, dict(item, draft=True), dict(item, prerelease=True)]
        with patch.object(search, "request", return_value=json.dumps(payload)):
            rows = list(search.releases())
        self.assertEqual([r["title"] for r in rows], ["v1 · Stable"])

    def test_missing_source_stops_collection(self):
        with patch.object(search, "docs", return_value=[]), patch.object(search, "request", return_value=""), \
                patch.object(search, "releases", return_value=[]), self.assertRaises(ValueError):
            search.collect()

    def test_live_index_only_replaced_after_upload(self):
        for fail_batch in (True, False):
            changes = []

            def algolia(url, method="GET", data=None, headers=None):
                if method == "GET":
                    return '{"status":"published"}'
                changes.append(url.rsplit("/", 1)[-1])
                self.assertIn("/" + search.STAGE + "/", url)
                if fail_batch and changes[-1] == "batch":
                    raise OSError("test failure")
                if changes[-1] == "operation":
                    self.assertEqual(data, {"operation": "move", "destination": search.INDEX})
                return '{"taskID":123}'

            with patch.object(search, "request", side_effect=algolia), \
                    patch.dict("os.environ", ALGOLIA_APP_ID="APP", ALGOLIA_INDEXING_KEY="fixture"):
                if fail_batch:
                    with self.assertRaises(OSError):
                        search.publish([{}])
                else:
                    search.publish([{}])
            self.assertEqual(changes, ["settings", "clear", "batch"] + ([] if fail_batch else ["operation"]))
