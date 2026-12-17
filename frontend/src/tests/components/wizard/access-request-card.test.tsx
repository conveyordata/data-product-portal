import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { AccessRequestCard } from '@/components/wizard/access-request-card.tsx';
import { Kind } from '@/store/api/services/generated/assistantApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

const action = {
    kind: Kind.RequestAccess,
    output_port_id: 'port-1',
    data_product_id: 'owner-product',
    title: 'Sales performance',
};

describe('AccessRequestCard', () => {
    it('requests access for the Data Product the user picks, with their justification', async () => {
        let sent: unknown;
        server.use(
            http.get('*/api/v2/data_products', () =>
                HttpResponse.json({
                    data_products: [
                        { id: 'mine', name: 'My forecast' },
                        { id: 'owner-product', name: 'Owner product' },
                    ],
                }),
            ),
            http.post('*/api/v2/data_products/mine/input_ports', async ({ request }) => {
                sent = await request.json();
                return HttpResponse.json({ input_port_ids: [] });
            }),
        );
        renderWithProviders(<AccessRequestCard actions={[action]} />, {
            currentUser: mockUsers[0],
            routerProps: { initialEntries: ['/'] },
        });

        await userEvent.click(screen.getByRole('combobox'));
        expect(screen.queryByText('Owner product')).not.toBeInTheDocument();
        await userEvent.click(await screen.findByText('My forecast'));
        await userEvent.type(screen.getByLabelText('Business justification'), 'Forecast next quarter');
        await userEvent.click(screen.getByRole('button', { name: 'Request access' }));

        expect(await screen.findByText('Your request has been sent to the owners.')).toBeInTheDocument();
        expect(sent).toEqual({ output_ports: [{ output_port_id: 'port-1' }], justification: 'Forecast next quarter' });
    });
});
