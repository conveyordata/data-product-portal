import '@testing-library/jest-dom/vitest';
import { cleanup, configure } from '@testing-library/react';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from './mocks/server';

// findBy and waitFor wait up to 5 s, not 1: with every core busy, an antd dropdown's
// data can take over a second to arrive, which made tests flaky in CI.
configure({ asyncUtilTimeout: 5000 });

(globalThis as Record<string, unknown>).config = {
    API_BASE_URL: 'http://localhost:8080',
    OIDC_ENABLED: false,
    POSTHOG_ENABLED: false,
};

Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: (query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        dispatchEvent: () => false,
    }),
});

class ResizeObserverStub {
    observe() {
        //do not remove
    }
    unobserve() {
        //do not remove
    }
    disconnect() {
        //do not remove
    }
}
globalThis.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver;

Range.prototype.getClientRects = () => document.createElement('div').getClientRects();
Range.prototype.getBoundingClientRect = () => new DOMRect();

beforeAll(() => {
    const { getComputedStyle } = window;
    window.getComputedStyle = (elt) => getComputedStyle(elt);
});

beforeAll(() => server.listen({ onUnhandledFrame: 'warn' }));
afterEach(() => {
    server.resetHandlers();
    cleanup();
});
afterAll(() => server.close());
