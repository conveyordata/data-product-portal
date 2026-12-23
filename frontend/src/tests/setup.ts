import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterAll, afterEach, beforeAll } from 'vitest';
import 'vitest-canvas-mock';
import { server } from './mocks/server';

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
