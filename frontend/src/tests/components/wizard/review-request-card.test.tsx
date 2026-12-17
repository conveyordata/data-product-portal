import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { ReviewRequestCard } from '@/components/wizard/review-request-card.tsx';
import { Kind } from '@/store/api/services/generated/assistantApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';

const action = { kind: Kind.ReviewRequest, request_id: 'request-1', title: 'Forecast requests access to Sales' };

function mockPending(ids: string[]) {
    server.use(
        http.get('*/api/v2/users/current/pending_actions', () =>
            HttpResponse.json({ pending_actions: ids.map((id) => ({ id, request_type: 'InputPort' })) }),
        ),
    );
}

describe('ReviewRequestCard', () => {
    it('offers to review a request that waits for the user', async () => {
        mockPending(['request-1']);
        renderWithProviders(<ReviewRequestCard action={action} />, { routerProps: {} });

        expect(await screen.findByRole('button', { name: 'Review' })).toBeInTheDocument();
        expect(screen.getByText('Forecast requests access to Sales')).toBeInTheDocument();
    });

    it('says when the request no longer waits for the user', async () => {
        mockPending([]);
        renderWithProviders(<ReviewRequestCard action={action} />, { routerProps: {} });

        expect(await screen.findByText('This request is no longer waiting for your decision.')).toBeInTheDocument();
    });
});
