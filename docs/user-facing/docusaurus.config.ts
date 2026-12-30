import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';
import rehypeCleanDocusaurus from './src/llms/rehypeCleanDocusaurus.js';
import remarkFixIndexLinks from './src/llms/remarkFixIndexLinks.js';
// This runs in Node.js - Don't use client-side code here (browser APIs, JSX...)

const siteUrl = 'https://docs.dataproductportal.com';

// What /llms.txt lists, in order: the pages directly under /docs, then the sections in sidebar order with their names.
// Without a name a section is called after its URL segment.
const llmsPages = ['/docs/intro', '/docs/release-notes'];
const llmsSections: [string, string][] = [
  ['/docs/getting-started', 'Getting started'],
  ['/docs/concepts', 'Concepts'],
  ['/docs/user-guide', 'User guide'],
  ['/docs/developer-guide', 'Developer guide'],
  ['/docs/technical-reference', 'Technical reference'],
  ['/docs/faq', 'FAQ'],
  ['/docs/category', 'Section overviews'],
];

const config: Config = {
  title: 'Data Product Portal',
  tagline: 'Open-source data product marketplace and process tool',
  favicon: 'img/favicon.svg',
  future: {
    faster: true,
    v4: true,
  },

  // Set the production url of your site here
  url: siteUrl,
  // Set the /<baseUrl>/ pathname under which your site is served
  // For GitHub pages deployment, it is often '/<projectName>/'
  // baseUrl: '/documentation',
  baseUrl: '/',

  // GitHub pages deployment config.
  // If you aren't using GitHub pages, you don't need these.
  organizationName: 'conveyordata', // Usually your GitHub org/user name.
  projectName: 'data-product-portal', // Usually your repo name.

  onBrokenLinks: 'throw',

  // Even if you don't use internationalization, you can use this field to set
  // useful metadata like html lang. For example, if your site is Chinese, you
  // may want to replace "en" with "zh-Hans".
  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },
  plugins: [
    [
      "posthog-docusaurus",
      {
        apiKey: "phc_NDxOG0gXQtkPItPFJXLOAQhLmbZw7v0SbIQesSWO4gc", // gitleaks:allow
        appUrl: "https://eu.i.posthog.com", // optional, defaults to "https://us.i.posthog.com"
        enableInDevelopment: false, // optional
      },
    ],
    [
      // Writes a Markdown copy of every page of the latest release next to its HTML (/foo -> /foo.md), plus /llms.txt
      // (an index of those copies, see https://llmstxt.org) and /llms-full.txt (all of them in one file), so LLMs and
      // coding agents can read the docs without parsing HTML. It converts the built HTML instead of the MDX sources,
      // so components and partials appear as readers see them.
      '@signalwire/docusaurus-plugin-llms-txt',
      {
        siteDescription: 'Data Product Portal is an open-source process tool to build data products in a self-service way across an organisation, with governance by design. Data product teams request access to output ports through approval processes, and the portal integrates with data platforms such as AWS, Azure, Databricks and Snowflake to set up that access and the tooling.',
        depth: 2,
        includeOrder: [...llmsPages, ...llmsSections.map(([route]) => `${route}/**`)],
        optionalLinks: [
          {
            title: 'OpenAPI specification',
            url: `${siteUrl}/openapi.json`,
            description: 'The REST API of the portal, which the API spec page renders',
          },
        ],
        onRouteError: 'throw',
        content: {
          enableLlmsFullTxt: true,
          relativePaths: false,
          // Only the latest release, which is served under /docs: not the older versions nor the unreleased one.
          includeVersionedDocs: false,
          // The API spec page is a Redoc app, the OpenAPI specification is linked instead.
          excludeRoutes: ['/docs/api/**'],
          // The defaults pick the first card of a category page instead of the whole page.
          contentSelectors: ['.theme-doc-markdown', 'main .container'],
          beforeDefaultRehypePlugins: [rehypeCleanDocusaurus],
          remarkPlugins: [remarkFixIndexLinks],
          // The pages directly under /docs are listed at the top instead of each in a section of its own.
          routeRules: [
            {route: '/docs', categoryName: 'Documentation'},
            ...llmsPages.map((route) => ({route, depth: 1})),
            ...llmsSections.map(([route, categoryName]) => ({route, categoryName})),
          ],
        },
      },
    ],
  ],
  markdown: {
    mermaid: true,
    hooks: {
      onBrokenMarkdownLinks: 'warn',
    }
  },
  themes: ['@docusaurus/theme-mermaid'],
  presets: [
    [
      'classic',
      {
        docs: {
          sidebarPath: './sidebars.ts',
          // Please change this to your repo.
          // Remove this to remove the "edit this page" links.
          editUrl:
            'https://github.com/conveyordata/data-product-portal/tree/main/docs/user-facing/',
            lastVersion: "0.9.x",
            versions: {
              current: {
                label: "Next (unreleased)",
                path: "next",
              },
            },
        },
        blog: {
          showReadingTime: true,
          feedOptions: {
            type: ['rss', 'atom'],
            xslt: true,
          },
          // Please change this to your repo.
          // Remove this to remove the "edit this page" links.
          editUrl:
            'https://github.com/facebook/docusaurus/tree/main/packages/create-docusaurus/templates/shared/',
          // Useful options to enforce blogging best practices
          onInlineTags: 'warn',
          onInlineAuthors: 'warn',
          onUntruncatedBlogPosts: 'warn',
        },
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
      [
        'redocusaurus',
        {
          specs: [
            {
              id: 'api',
              spec: 'static/openapi.json',
              route: '/docs/api/',
            },
          ],
          theme: {
            primaryColor: '#543EDC',
          },
        },
      ]
  ],

  themeConfig: {
    navbar: {
      title: 'Data Product Portal',
      logo: {
        alt: 'Data Product Portal Logo',
        src: 'img/favicon.svg',
      },
      items: [
        {to: '/docs/intro', label: 'Docs', position: 'left'},
        {to: '/docs/api', label: 'API spec', position: 'left'},
        {
          href: 'https://github.com/conveyordata/data-product-portal',
          label: 'GitHub',
          position: 'right',
        },
        {
          type: 'docsVersionDropdown',
          position: 'right',
        },
      ],
    },
    footer: {
      style: 'dark',
      links: [
        {
          title: 'Docs',
          items: [
            { label: 'Getting Started', to: '/docs/getting-started/quickstart' },
            { label: 'User Guides', to: '/docs/category/user-guide' },
          ],
        },
        {
          title: 'Community',
          items: [
            { label: 'GitHub Issues', href: 'https://github.com/conveyordata/data-product-portal/issues' },
          ],
        },
        {
          title: 'More',
          items: [
            { label: 'Release notes', to: '/docs/release-notes' },
          ],
        },
      ],
      copyright: `Copyright © ${new Date().getFullYear()} Dataminded. Built with Docusaurus.`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ["bash", "csharp", "java", "php", "ruby", "scala"],
    },
    mermaid: {
      theme: { light: 'neutral', dark: 'dark' },
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
