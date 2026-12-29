// @ts-check

/**
 * Rehype plugin for @signalwire/docusaurus-plugin-llms-txt, which converts the built HTML pages to Markdown.
 *
 * The theme's markup only makes sense with its CSS and JavaScript. Converted as is, code blocks lose their language
 * and get a blank line after every line, tab labels end up apart from their panels (so the Poetry and uv variants of
 * a step can't be told apart), admonition titles become a stray word, every heading gets a "Direct link to" link and
 * category pages keep their breadcrumbs, version badge and previous/next links.
 * This rewrites those elements into plain HTML that converts to the Markdown an author would have written.
 *
 * It relies on the theme's stable `theme-*` class names and ARIA roles, not on the hashed CSS module class names.
 */

/** @typedef {{type: string, tagName?: string, properties?: Record<string, any>, children?: HastNode[], value?: string}} HastNode */

/** @returns {(tree: HastNode) => void} */
module.exports = function rehypeCleanDocusaurus() {
  return (tree) => walk(tree);
};

/** Rewrites the children of node bottom-up, so nested tabs and admonitions are already clean when their parent is. */
function walk(/** @type {HastNode} */ node) {
  if (!node.children) {
    return;
  }
  node.children = node.children.flatMap((child) => {
    walk(child);
    return rewrite(child) ?? [child];
  });
}

/** @returns {HastNode[] | undefined} the nodes that replace node, or undefined to keep it. */
function rewrite(/** @type {HastNode} */ node) {
  if (node.type === "comment") {
    // React's <!-- --> markers between adjacent text nodes.
    return [];
  }
  if (["hash-link", "theme-doc-breadcrumbs", "theme-doc-version-badge", "pagination-nav"].some((c) => hasClass(node, c))) {
    return [];
  }
  if (hasClass(node, "theme-code-block")) {
    return codeBlock(node);
  }
  if (hasClass(node, "theme-tabs-container")) {
    return tabs(node);
  }
  if (hasClass(node, "theme-admonition")) {
    return admonition(node);
  }
  if (node.tagName === "section" && find(node, (n) => hasClass(n, "theme-doc-card-container"))) {
    return docCardList(node);
  }
  return undefined;
}

/** Prism renders a div per line: turn it back into a single pre > code with the language the converter looks for. */
function codeBlock(/** @type {HastNode} */ node) {
  const pre = find(node, (n) => n.tagName === "pre");
  const language = classes(pre ?? node)
    .find((c) => c.startsWith("language-"))
    ?.slice("language-".length);
  const lines = findAll(node, (n) => hasClass(n, "token-line"));
  const text = lines.length > 0 ? lines.map(textContent).join("\n") : textContent(pre ?? node);
  const code = el("pre", [el("code", [txt(text)], language ? { className: [`language-${language}`] } : {})]);

  // A titled block has the title next to the content, which holds the code and its copy and word-wrap buttons.
  const title = node.children?.find((n) => n.type === "element" && !find(n, (d) => d.tagName === "pre"));
  return title ? [el("p", [el("code", [txt(textContent(title))])]), code] : [code];
}

/** Puts every tab's label right above its content, in tab order. */
function tabs(/** @type {HastNode} */ node) {
  const labels = findAll(node, (n) => n.properties?.role === "tab").map(textContent);
  const panels = findAll(node, (n) => n.properties?.role === "tabpanel");
  return panels.flatMap((panel, i) => [el("p", [el("strong", [txt(labels[i] ?? "")])]), ...(panel.children ?? [])]);
}

/** A blockquote that starts with the admonition's title, f.e. "> **Info**". */
function admonition(/** @type {HastNode} */ node) {
  const [heading, content] = (node.children ?? []).filter((n) => n.type === "element");
  const title = heading ? textContent(heading).trim() : "";
  const body = content?.children ?? [];
  if (!title) {
    return [el("blockquote", body)];
  }
  const label = title.charAt(0).toUpperCase() + title.slice(1);
  return [el("blockquote", [el("p", [el("strong", [txt(label)])]), ...body])];
}

/** The cards of a category page as a list of links with their descriptions, without the card icons. */
function docCardList(/** @type {HastNode} */ node) {
  const items = findAll(node, (n) => hasClass(n, "theme-doc-card-container")).map((card) => {
    const title = textContent(find(card, (n) => hasClass(n, "theme-doc-card-title")) ?? card).trim();
    const description = find(card, (n) => hasClass(n, "theme-doc-card-description"));
    const link = el("a", [txt(title)], { href: card.properties?.href });
    return el("li", description ? [link, txt(`: ${textContent(description).trim()}`)] : [link]);
  });
  return [el("ul", items)];
}

/** @returns {HastNode} */
function el(/** @type {string} */ tagName, /** @type {HastNode[]} */ children, properties = {}) {
  return { type: "element", tagName, properties, children };
}

/** @returns {HastNode} */
function txt(/** @type {string} */ value) {
  return { type: "text", value };
}

/** @returns {string[]} */
function classes(/** @type {HastNode} */ node) {
  return (node.properties?.className ?? []).map(String);
}

function hasClass(/** @type {HastNode} */ node, /** @type {string} */ name) {
  return node.type === "element" && classes(node).includes(name);
}

/** @returns {string} */
function textContent(/** @type {HastNode} */ node) {
  if (node.type === "text") {
    return node.value ?? "";
  }
  return (node.children ?? []).map(textContent).join("");
}

/** The outermost descendants that match: it doesn't look inside a match. */
function findAll(/** @type {HastNode} */ node, /** @type {(n: HastNode) => boolean} */ test, /** @type {HastNode[]} */ found = []) {
  for (const child of node.children ?? []) {
    if (test(child)) {
      found.push(child);
    } else {
      findAll(child, test, found);
    }
  }
  return found;
}

/** @returns {HastNode | undefined} */
function find(/** @type {HastNode} */ node, /** @type {(n: HastNode) => boolean} */ test) {
  return findAll(node, test)[0];
}
