import assert from "node:assert/strict";
import { test } from "node:test";

import rehypeParse from "rehype-parse";
import rehypeRemark from "rehype-remark";
import remarkStringify from "remark-stringify";
import { unified } from "unified";

import remarkFixIndexLinks from "./remarkFixIndexLinks.js";

function toMarkdown(html) {
  const file = unified()
    .use(rehypeParse, { fragment: true })
    .use(rehypeRemark)
    .use(remarkFixIndexLinks)
    .use(remarkStringify)
    .processSync(html);
  return String(file).trim();
}

test("link to a category page points at its Markdown file", () => {
  assert.equal(
    toMarkdown('<a href="https://docs.dataproductportal.com/docs/user-guide/.md">user guide</a>'),
    "[user guide](https://docs.dataproductportal.com/docs/user-guide.md)",
  );
});

test("link to a heading on a category page keeps the anchor", () => {
  assert.equal(
    toMarkdown('<a href="https://docs.dataproductportal.com/docs/concepts/output-ports/.md#announcements">announcements</a>'),
    "[announcements](https://docs.dataproductportal.com/docs/concepts/output-ports.md#announcements)",
  );
});

test("other links are left alone", () => {
  assert.equal(
    toMarkdown('<a href="https://docs.dataproductportal.com/docs/concepts/data-products.md">data products</a>'),
    "[data products](https://docs.dataproductportal.com/docs/concepts/data-products.md)",
  );
});
