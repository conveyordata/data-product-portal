import { HttpResponse, http } from 'msw';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { useAdminStatusWithReload } from '@/components/layout/navbar/user-menu/use-admin-status-with-reload.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, waitFor } from '@/tests/test-utils.tsx';

function AdminStatus() {
    useAdminStatusWithReload();
    return null;
}

function inMs(ms: number) {
    return new Date(Date.now() + ms).toISOString().replace('Z', '');
}

describe('useAdminStatusWithReload', () => {
    afterEach(() => {
        vi.useRealTimers();
        vi.unstubAllGlobals();
    });

    it('rechecks at expiry and reloads only once the server says the elevation ended', async () => {
        const reload = vi.fn();
        vi.stubGlobal('location', { ...window.location, reload });
        const answers = [
            () => ({ is_admin: true, time: inMs(-1_000) }),
            () => ({ is_admin: true, time: inMs(200) }),
            () => ({ is_admin: false, time: null }),
        ];
        let calls = 0;
        server.use(
            http.get('*/api/v2/authz/admin', () => HttpResponse.json(answers[Math.min(calls++, answers.length - 1)]())),
        );
        vi.useFakeTimers({ shouldAdvanceTime: true });

        renderWithProviders(<AdminStatus />);

        await waitFor(() => expect(calls).toBe(1));
        await vi.advanceTimersByTimeAsync(60_000);
        await waitFor(() => expect(calls).toBe(2));
        expect(reload).not.toHaveBeenCalled();

        await vi.advanceTimersByTimeAsync(1_000);
        await waitFor(() => expect(reload).toHaveBeenCalledOnce());
    });
});
