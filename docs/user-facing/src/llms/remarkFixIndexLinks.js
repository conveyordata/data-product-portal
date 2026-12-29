// @ts-check

/**
 * Remark plugin for @signalwire/docusaurus-plugin-llms-txt that repairs its links to category pages.
 *
 * A category index page (f.e. concepts/output-ports/output-ports.md) has a route with a trailing slash,
 * /docs/concepts/output-ports/, and the plugin appends .md to links to it as is: /docs/concepts/output-ports/.md.
 * The page itself is written to /docs/concepts/output-ports.md.
 *
 * TODO: remove once a stable release of the plugin has the fix for
 * https://github.com/signalwire/docusaurus-plugins/issues/32 (1.2.2 doesn't).
 */

/** @typedef {{type: string, url?: string, children?: MdastNode[]}} MdastNode */

/** @returns {(tree: MdastNode) => void} */
module.exports = function remarkFixIndexLinks() {
  return (tree) => walk(tree);
};

function walk(/** @type {MdastNode} */ node) {
  if (node.type === "link" && node.url) {
    node.url = node.url.replace(/([^/])\/\.md(?=$|[?#])/, "$1.md");
  }
  for (const child of node.children ?? []) {
    walk(child);
  }
}
