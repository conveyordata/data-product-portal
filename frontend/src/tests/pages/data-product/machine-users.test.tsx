import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { MachineUsers } from '@/pages/data-product/components/data-product-tabs/settings-tab/machine-users.component.tsx';
import type { ScopedMachineUser } from '@/store/api/services/generated/machineUsersApi.ts';
import { allowAllAuth } from '@/tests/mocks/auth.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const endpoint = '*/api/v2/data_products/dp-1/machine-users';
const machineUser: ScopedMachineUser = {
    id: 'mu-1',
    external_id: 'data-product-dp-1-abc',
    display_name: 'CI pipeline',
    data_product_id: 'dp-1',
    has_token: true,
};

describe('MachineUsers', () => {
    it('lists the scoped machine users', async () => {
        allowAllAuth();
        server.use(http.get(endpoint, () => HttpResponse.json({ machine_users: [machineUser] })));

        renderWithProviders(<MachineUsers dataProductId="dp-1" />);

        expect(await screen.findByText('CI pipeline')).toBeInTheDocument();
        expect(screen.getByText('Active')).toBeInTheDocument();
    });

    it('renders nothing without permission to manage machine users', async () => {
        server.use(
            http.get('*/api/v2/authz/access/:action', () => HttpResponse.json({ allowed: false })),
            http.get(endpoint, () => HttpResponse.json({ machine_users: [machineUser] })),
        );

        renderWithProviders(<MachineUsers dataProductId="dp-1" />);

        await waitFor(() => expect(screen.queryByText('CI pipeline')).not.toBeInTheDocument());
        expect(screen.queryByText('Add machine user')).not.toBeInTheDocument();
    });

    it('shows the token once after creating a machine user', async () => {
        allowAllAuth();
        let created: unknown;
        server.use(
            http.get(endpoint, () => HttpResponse.json({ machine_users: [] })),
            http.post(endpoint, async ({ request }) => {
                created = await request.json();
                return HttpResponse.json({ id: 'mu-2', token: 'dpp_mu_secret' });
            }),
        );

        renderWithProviders(<MachineUsers dataProductId="dp-1" />);
        await userEvent.click(await screen.findByText('Add machine user'));
        await userEvent.type(await screen.findByLabelText('Name'), 'Deployer');
        await userEvent.click(screen.getByText('Create'));

        expect(await screen.findByText('dpp_mu_secret')).toBeInTheDocument();
        expect(created).toEqual({ display_name: 'Deployer' });
    });
});
