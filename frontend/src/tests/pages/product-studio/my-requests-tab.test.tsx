import { HttpResponse, http } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { MyRequestsTab } from '@/pages/product-studio/components/my-requests-tab/my-requests-panel.tsx';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

describe('MyRequestsTab', () => {
    it('says there are no open requests by default and offers to show all of them', async () => {
        const user = userEvent.setup();
        const openOnly = vi.fn();
        server.use(
            http.get('*/api/v2/users/current/my_requests', ({ request }) => {
                openOnly(new URL(request.url).searchParams.get('hide_old_inactive'));
                return HttpResponse.json({ my_requests: [] });
            }),
        );
        renderWithProviders(<MyRequestsTab />, { routerProps: { initialEntries: ['/studio'] } });

        expect(await screen.findByText('No open requests')).toBeInTheDocument();
        expect(screen.queryByText('No requests yet')).not.toBeInTheDocument();
        expect(openOnly).toHaveBeenLastCalledWith('true');

        await user.click(screen.getByText('Show all requests'));

        expect(await screen.findByText('No requests yet')).toBeInTheDocument();
        expect(openOnly).toHaveBeenLastCalledWith('false');
    });
});
