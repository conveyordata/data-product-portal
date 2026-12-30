// The fixtures are trimmed from the HTML Docusaurus builds for our pages, the expectations are the Markdown that
// @signalwire/docusaurus-plugin-llms-txt writes for them with the same pipeline.
import assert from "node:assert/strict";
import { test } from "node:test";

import rehypeParse from "rehype-parse";
import rehypeRemark from "rehype-remark";
import remarkGfm from "remark-gfm";
import remarkStringify from "remark-stringify";
import { unified } from "unified";

import rehypeCleanDocusaurus from "./rehypeCleanDocusaurus.js";

function toMarkdown(html) {
  const file = unified()
    .use(rehypeParse, { fragment: true })
    .use(rehypeCleanDocusaurus)
    .use(rehypeRemark)
    .use(remarkGfm)
    .use(remarkStringify)
    .processSync(html);
  return String(file).trim();
}

const line = (text) =>
  `<div class="token-line" style="color:#393A34"><span class="token plain"${text ? "" : ' style="display:inline-block"'}>${text}</span><br></div>`;

const codeBlock = (language, lines) =>
  `<div class="language-${language} codeBlockContainer_Ckt0 theme-code-block" style="--prism-color:#393A34">` +
  '<div class="codeBlockContent_QJqH">' +
  `<pre tabindex="0" class="prism-code language-${language} codeBlock_bY9V thin-scrollbar">` +
  `<code class="codeBlockLines_e6Vv">${lines.map(line).join("")}</code></pre></div></div>`;

test("code block keeps its language and lines", () => {
  const html = codeBlock("bash", ["poetry new my-portal-plugins", "", "cd my-portal-plugins"]);

  assert.equal(toMarkdown(html), "```bash\npoetry new my-portal-plugins\n\ncd my-portal-plugins\n```");
});

test("code block keeps its title", () => {
  const html =
    '<div class="language-yaml codeBlockContainer_Ckt0 theme-code-block">' +
    '<div class="codeBlockTitle_OeMC">values.yaml</div>' +
    '<div class="codeBlockContent_QJqH"><pre tabindex="0" class="prism-code language-yaml codeBlock_bY9V thin-scrollbar">' +
    `<code class="codeBlockLines_e6Vv">${line("replicaCount: 1")}</code></pre></div></div>`;

  assert.equal(toMarkdown(html), "`values.yaml`\n\n```yaml\nreplicaCount: 1\n```");
});

test("tabs put each label above its content", () => {
  const html =
    '<div class="theme-tabs-container tabs-container tabList__CuJ">' +
    '<ul role="tablist" aria-orientation="horizontal" class="tabs">' +
    '<li role="tab" tabindex="0" aria-selected="true" class="tabs__item tabItem_LNqP tabs__item--active">Poetry</li>' +
    '<li role="tab" tabindex="-1" aria-selected="false" class="tabs__item tabItem_LNqP">uv</li></ul>' +
    `<div class="margin-top--md"><div role="tabpanel" class="tabItem_Ymn6">${codeBlock("bash", ["poetry add data-product-portal"])}</div>` +
    `<div role="tabpanel" class="tabItem_Ymn6" hidden="">${codeBlock("bash", ["uv add data-product-portal"])}</div></div></div>`;

  assert.equal(
    toMarkdown(html),
    "**Poetry**\n\n```bash\npoetry add data-product-portal\n```\n\n**uv**\n\n```bash\nuv add data-product-portal\n```",
  );
});

test("admonition becomes a blockquote with its title", () => {
  const html =
    '<div class="theme-admonition theme-admonition-note admonition_xJq3 alert alert--secondary">' +
    '<div class="admonitionHeading_Gvgb"><span class="admonitionIcon_Rf37"><svg viewBox="0 0 14 16"><path d="M6.3 5.69"></path></svg></span>note</div>' +
    '<div class="admonitionContent_BuS1"><p>Actions are defined in the backend codebase.</p></div></div>';

  assert.equal(toMarkdown(html), "> **Note**\n>\n> Actions are defined in the backend codebase.");
});

test("heading loses its direct link", () => {
  const html =
    '<h2 class="anchor anchorTargetStickyNavbar_Vzrq" id="key-characteristics">Key Characteristics' +
    '<a href="#key-characteristics" class="hash-link" aria-label="Direct link to Key Characteristics" title="Direct link to Key Characteristics" translate="no">​</a></h2>';

  assert.equal(toMarkdown(html), "## Key Characteristics");
});

test("React's comment markers between text nodes are dropped", () => {
  assert.equal(toMarkdown("<p>part of the <!-- -->Output Port<!-- --> configuration</p>"), "part of the Output Port configuration");
});

const card = (href, title, description) =>
  `<article class="docCardListItem_W1sv col col--6"><a class="card padding--lg theme-doc-card-container cardContainer_KhuF" href="${href}">` +
  `<h2 class="theme-doc-card-heading cardTitle_mcqP" title="${title}"><span class="theme-doc-card-icon cardTitleIcon_GcdP">📄️</span>` +
  `<span class="text--truncate theme-doc-card-title cardTitleText_nuEl">${title}</span></h2>` +
  (description ? `<p class="text--truncate theme-doc-card-description cardDescription_L2fP" title="${description}">${description}</p>` : "") +
  "</a></article>";

test("doc cards become a list of links with descriptions", () => {
  const html =
    '<section class="row">' +
    card("/docs/concepts/data-products", "Data Products", "Data Products are the fundamental building blocks.") +
    card("/docs/concepts/input-ports", "Input Ports") +
    "</section>";

  assert.equal(
    toMarkdown(html),
    "* [Data Products](/docs/concepts/data-products): Data Products are the fundamental building blocks.\n* [Input Ports](/docs/concepts/input-ports)",
  );
});

test("category page loses its breadcrumbs, version badge and previous/next links", () => {
  const html =
    '<div class="container padding-top--md padding-bottom--lg"><div class="generatedIndexPage_vN6x">' +
    '<nav class="theme-doc-breadcrumbs breadcrumbsContainer_Z_bl" aria-label="Breadcrumbs"><ul class="breadcrumbs">' +
    '<li class="breadcrumbs__item"><a aria-label="Home page" class="breadcrumbs__link" href="/"><svg viewBox="0 0 24 24"><path d="M10 19v-5h4v5"></path></svg></a></li>' +
    '<li class="breadcrumbs__item breadcrumbs__item--active"><span class="breadcrumbs__link">Concepts</span></li></ul></nav>' +
    '<span class="theme-doc-version-badge badge badge--secondary">Version: 0.9.x</span>' +
    "<header><h1 class=\"title_kItE\">Concepts</h1><p>In-depth explanation of the most important Data Product Portal concepts.</p></header>" +
    `<article class="margin-top--lg"><section class="row">${card("/docs/concepts/data-products", "Data Products")}</section></article>` +
    '<footer class="margin-top--md"><nav class="pagination-nav" aria-label="Docs pages">' +
    '<a class="pagination-nav__link pagination-nav__link--prev" href="/docs/getting-started/installation"><div class="pagination-nav__sublabel">Previous</div><div class="pagination-nav__label">Installation Guide</div></a>' +
    '<a class="pagination-nav__link pagination-nav__link--next" href="/docs/concepts/data-products"><div class="pagination-nav__sublabel">Next</div><div class="pagination-nav__label">Data Products</div></a>' +
    "</nav></footer></div></div>";

  assert.equal(
    toMarkdown(html),
    "# Concepts\n\nIn-depth explanation of the most important Data Product Portal concepts.\n\n* [Data Products](/docs/concepts/data-products)",
  );
});

test("diagram source that src/theme/Mermaid hides becomes a mermaid code block", () => {
  const html =
    '<h2 class="anchor" id="-flow-overview">🧭 Flow Overview</h2><!-- -->' +
    '<pre hidden=""><code class="language-mermaid">flowchart LR\n    op1 -- Input port --&gt; dp2</code></pre>';

  assert.equal(toMarkdown(html), "## 🧭 Flow Overview\n\n```mermaid\nflowchart LR\n    op1 -- Input port --> dp2\n```");
});
