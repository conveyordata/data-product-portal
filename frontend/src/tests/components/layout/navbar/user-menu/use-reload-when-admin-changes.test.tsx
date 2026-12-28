import { HttpResponse, http } from 'msw';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { useReloadWhenAdminChanges } from '@/components/layout/navbar/user-menu/use-reload-when-admin-changes.ts';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';

function AdminStatus() {
    useReloadWhenAdminChanges();
    const { refetch } = useGetAdminElevationQuery();
    return (
        <button type="button" onClick={refetch}>
            recheck
        </button>
    );
}

function inMs(ms: number) {
    return new Date(Date.now() + ms).toISOString();
}

describe('useReloadWhenAdminChanges', () => {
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

    it('keeps rechecking after a failed check until the server says the elevation ended', async () => {
        const reload = vi.fn();
        vi.stubGlobal('location', { ...window.location, reload });
        const answers = [
            () => HttpResponse.json({ elevation: ElevationStatus.Temporary, expiry: inMs(200) }),
            () => HttpResponse.json({ detail: 'Unavailable' }, { status: 503 }),
            () => HttpResponse.json({ elevation: ElevationStatus.None, expiry: null }),
        ];
        let calls = 0;
        server.use(http.get('*/api/v2/authz/admin', () => answers[Math.min(calls++, answers.length - 1)]()));
        vi.useFakeTimers({ shouldAdvanceTime: true });

        renderWithProviders(<AdminStatus />);

        await waitFor(() => expect(calls).toBe(1));
        await vi.advanceTimersByTimeAsync(1_000);
        await waitFor(() => expect(calls).toBe(2));
        expect(reload).not.toHaveBeenCalled();

        await vi.advanceTimersByTimeAsync(60_000);
        await waitFor(() => expect(reload).toHaveBeenCalledOnce());
    });

    it('reloads once the user becomes admin, but not on the first answer', async () => {
        const reload = vi.fn();
        vi.stubGlobal('location', { ...window.location, reload });
        const answers = [
            { elevation: ElevationStatus.None, expiry: null },
            { elevation: ElevationStatus.Temporary, expiry: inMs(600_000) },
        ];
        let calls = 0;
        server.use(
            http.get('*/api/v2/authz/admin', () => HttpResponse.json(answers[Math.min(calls++, answers.length - 1)])),
        );

        renderWithProviders(<AdminStatus />);
        await waitFor(() => expect(calls).toBe(1));
        expect(reload).not.toHaveBeenCalled();

        await userEvent.click(screen.getByText('recheck'));

        await waitFor(() => expect(reload).toHaveBeenCalledOnce());
    });
});
