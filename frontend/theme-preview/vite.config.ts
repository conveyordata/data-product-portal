import { execFileSync } from 'node:child_process';
import path from 'node:path';
import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';
import svgr from 'vite-plugin-svgr';

const frontend = path.resolve(import.meta.dirname, '..');
const base = process.env.THEME_BASE || 'origin/main';

function baseTheme(): Plugin {
    const file = path.join(frontend, 'src/theme/antd-theme.base.ts');
    return {
        name: 'base-theme',
        resolveId: (id) => (id === 'virtual:base-theme' ? file : undefined),
        load: (id) =>
            id === file
                ? execFileSync('git', ['show', `${base}:./src/theme/antd-theme.ts`], {
                      cwd: frontend,
                      encoding: 'utf8',
                  })
                : undefined,
    };
}

function singleFile(): Plugin {
    return {
        name: 'single-file',
        enforce: 'post',
        generateBundle(_, bundle) {
            const files = Object.values(bundle);
            const html = files.find((file) => file.fileName === 'index.html');
            if (html?.type !== 'asset') return;
            let page = String(html.source);
            for (const file of files) {
                if (file === html) continue;
                const inline =
                    file.type === 'chunk'
                        ? `<script type="module">${file.code.replace(/<\/script/g, '<\\/script')}</script>`
                        : `<style>${file.source}</style>`;
                const tag = new RegExp(`<(script|link)[^>]*${file.fileName}[^>]*>(</script>)?`);
                page = page.replace(tag, () => inline);
                delete bundle[file.fileName];
            }
            html.source = page;
        },
    };
}

export default defineConfig({
    root: import.meta.dirname,
    base: './',
    publicDir: false,
    define: { __THEME_BASE__: JSON.stringify(base) },
    resolve: { alias: { '@': path.join(frontend, 'src'), '~@': path.join(frontend, 'src') } },
    plugins: [baseTheme(), react(), svgr({ include: '**/*.svg?react', svgrOptions: { icon: true } }), singleFile()],
    css: { modules: { localsConvention: 'camelCase' } },
    build: {
        // The theme doesn't use SF Pro, and it would add 19 MB.
        assetsInlineLimit: (file) => !file.includes('SF-Pro'),
        cssCodeSplit: false,
        chunkSizeWarningLimit: 10_000,
    },
});
