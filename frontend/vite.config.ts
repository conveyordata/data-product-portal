/// <reference types="vitest/config" />

import path from 'node:path';
import react from '@vitejs/plugin-react';
import { visualizer } from 'rollup-plugin-visualizer';
import { defineConfig } from 'vite';
import svgr from 'vite-plugin-svgr';

// https://vitejs.dev/config/
export default defineConfig({
    test: {
        globals: true,
        environment: 'jsdom',
        environmentOptions: { jsdom: { url: 'http://localhost:8080' } },
        setupFiles: ['./src/tests/setup.ts'],
        testTimeout: 10000,
        // Threads start faster than forks, and without isolation each worker imports
        // antd and the rest once instead of once per test file: about a third of the
        // run's time. Tests reset what they change (setup.ts), so files don't leak.
        pool: 'threads',
        isolate: false,
    },
    resolve: {
        alias: {
            '@': path.resolve(import.meta.dirname, './src/'),
            '~@': path.resolve(import.meta.dirname, './src/'),
        },
    },
    plugins: [
        react(),
        svgr({
            svgrOptions: {
                ref: true,
                svgo: false,
                titleProp: true,
                icon: true,
            },
            include: '**/*.svg?react',
        }),
        visualizer({
            template: 'treemap',
            gzipSize: true,
            brotliSize: true,
            filename: 'dependencies.html',
        }),
    ],
    server: {
        port: 3000,
        open: true,
    },
    preview: {
        port: 3000,
        open: true,
    },
    css: {
        modules: {
            localsConvention: 'camelCase' as const,
        },
    },
});
