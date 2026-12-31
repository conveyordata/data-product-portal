import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { MyRequestsTab } from '@/pages/product-studio/components/my-requests-tab/my-requests-panel.tsx';
import type { InputPortRequest, UserInputPort } from '@/store/api/services/generated/usersApi.ts';
import { mockGroup } from '@/tests/mocks/identities.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { renderWithProviders, screen, userEvent, waitFor, within } from '@/tests/test-utils.tsx';

const consumer = { name: 'Sales', namespace: 'sales', is_redacted: false };

const inputPortRequest = (
    inputPort: Partial<UserInputPort>,
    decision: InputPortRequest['decision'] = 'pending',
): InputPortRequest => {
    const request = {
        id: `request-${decision}`,
        justification: 'Forecast',
        valid_until: null,
        access_duration_type: 'permanent' as const,
        requested_by: mockUsers[0],
        decision,
        created_on: '2026-12-01T10:00:00Z',
        requested_on: '2026-12-01T10:00:00Z',
    };
    return {
        ...request,
        request_type: 'InputPort',
        input_port: {
            id: 'ip-1',
            consumer_type: 'abstract_data_product',
            output_port_id: 'op-1',
            output_port: {
                id: 'op-1',
                name: 'Orders',
                namespace: 'orders',
                description: '',
                status: 'active',
                access_type: { id: 'type-1', name: 'Restricted', access_function: 'restricted' },
                data_product_id: 'dp-1',
                tags: [],
                access_modes: [],
            },
            current_request: request,
            ...inputPort,
        },
    };
};

const renderRequests = (requests: InputPortRequest[]) => {
    server.use(http.get('*/api/v2/users/current/my_requests', () => HttpResponse.json({ my_requests: requests })));
    renderWithProviders(<MyRequestsTab />, { routerProps: {}, currentUser: mockUsers[0] });
};

describe('MyRequestsTab', () => {
    it.each<[string, Partial<UserInputPort>, string]>([
        [
            'a Data Product',
            {
                consuming_abstract_data_product_id: 'dp-2',
                consuming_abstract_data_product: { ...consumer, abstract_data_product_type: 'data_products' },
            },
            '/api/v2/data_products/dp-2/input_ports/op-1/cancel',
        ],
        [
            'an Exploration',
            {
                consuming_abstract_data_product_id: 'ex-1',
                consuming_abstract_data_product: { ...consumer, abstract_data_product_type: 'explorations' },
            },
            '/api/v2/explorations/ex-1/input_ports/op-1/cancel',
        ],
        [
            'a user',
            { consuming_identity_id: mockUsers[0].id, consuming_identity: { ...mockUsers[0], type: 'user' } },
            `/api/v2/users/${mockUsers[0].id}/input_ports/op-1/cancel`,
        ],
        [
            'a group',
            { consuming_identity_id: mockGroup.id, consuming_identity: mockGroup },
            `/api/v2/groups/${mockGroup.id}/input_ports/op-1/cancel`,
        ],
    ])('cancels a pending request for %s', async (_, inputPort, expectedPath) => {
        const user = userEvent.setup();
        const cancelled: string[] = [];
        server.use(
            http.post('*/cancel', ({ request }) => {
                cancelled.push(new URL(request.url).pathname);
                return HttpResponse.json({ input_port_id: 'ip-1' });
            }),
        );
        renderRequests([inputPortRequest(inputPort)]);

        await user.click(await screen.findByRole('button', { name: 'Cancel Request' }));
        await user.click(within(await screen.findByRole('tooltip')).getByRole('button', { name: 'Confirm' }));

        await waitFor(() => expect(cancelled).toEqual([expectedPath]));
        expect(await screen.findByText('Request to link Output Port Orders has been cancelled')).toBeInTheDocument();
    });

    it('does not offer to cancel a decided request', async () => {
        renderRequests([
            inputPortRequest({ consuming_identity_id: mockGroup.id, consuming_identity: mockGroup }, 'approved'),
        ]);

        expect(await screen.findByText(/requests read access to Orders/)).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: 'Cancel Request' })).not.toBeInTheDocument();
    });
});
