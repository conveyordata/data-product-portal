import { HttpResponse, http } from 'msw';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { useReloadWhenAdminEnds } from '@/components/layout/navbar/user-menu/use-reload-when-admin-ends.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, waitFor } from '@/tests/test-utils.tsx';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';

function AdminStatus() {
    useReloadWhenAdminEnds();
    return null;
}

function inMs(ms: number) {
    return new Date(Date.now() + ms).toISOString().replace('Z', '');
}

describe('useReloadWhenAdminEnds', () => {
    afterEach(() => {
        vi.useRealTimers();
        vi.unstubAllGlobals();
    });

    it('rechecks at expiry and reloads only once the server says the elevation ended', async () => {
        const reload = vi.fn();
        vi.stubGlobal('location', { ...window.location, reload });
        const answers = [
            () => ({ elevation: ElevationStatus.Temporary, expiry: inMs(-1_000) }),
            () => ({ elevation: ElevationStatus.Temporary, expiry: inMs(200) }),
            () => ({ elevation: ElevationStatus.None, expiry: null }),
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
