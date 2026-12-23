import { delay, HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { GrantOutputPortAccessModal } from '@/pages/output-port/components/dataset-tabs/consumers-tab/components/grant-output-port-access-modal.tsx';
import { AbstractDataProductStatus, OutputPortAccessFunction } from '@/store/api/services/generated/dataProductsApi.ts';
import { AllowedConsumers } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

function mockApi({
    allowedConsumers = AllowedConsumers.All,
    accessFunction = OutputPortAccessFunction.Restricted,
}: {
    allowedConsumers?: AllowedConsumers;
    accessFunction?: string;
} = {}) {
    const grants: unknown[] = [];
    server.use(
        http.get('*/api/v2/data_products', () =>
            HttpResponse.json({
                data_products: [
                    {
                        id: 'consumer-id',
                        name: 'Consumer',
                        description: 'Consumer description',
                        status: AbstractDataProductStatus.Active,
                    },
                ],
            }),
        ),
        http.get('*/api/v2/explorations', () =>
            HttpResponse.json({
                explorations: [
                    {
                        id: 'exploration-id',
                        name: 'My exploration',
                        description: '',
                        status: AbstractDataProductStatus.Active,
                    },
                ],
            }),
        ),
        http.get('*/api/v2/groups', () =>
            HttpResponse.json({
                groups: [{ id: 'group-id', external_id: 'account-managers', display_name: 'Account managers' }],
            }),
        ),
        http.get('*/api/v2/users', () =>
            HttpResponse.json({
                users: [
                    {
                        id: 'user-id',
                        email: 'jane.doe@example.com',
                        external_id: 'jane',
                        first_name: 'Jane',
                        last_name: 'Doe',
                        has_seen_tour: true,
                        global_role: null,
                    },
                ],
            }),
        ),
        http.get('*/api/v2/data_products/:dataProductId/output_ports/:outputPortId', () =>
            HttpResponse.json({
                access_modes: [],
                access_type: { access_function: accessFunction },
                allowed_consumers: allowedConsumers,
            }),
        ),
        http.post(
            '*/api/v2/data_products/:dataProductId/output_ports/:outputPortId/input_ports/grant',
            async ({ request }) => {
                grants.push(await request.json());
                return HttpResponse.json(null);
            },
        ),
    );
    return grants;
}

function renderModal() {
    renderWithProviders(
        <GrantOutputPortAccessModal
            dataProductId="producer-id"
            outputPortId="output-port-id"
            existingConsumerIds={[]}
            onClose={() => undefined}
        />,
    );
}

async function openConsumers(user: ReturnType<typeof userEvent.setup>) {
    await waitFor(() => expect(screen.getByRole('button', { name: 'Grant Access' })).toBeEnabled());
    await user.click(screen.getByRole('combobox'));
}

function option(name: string) {
    return screen.getByText(name).closest('.ant-select-item-option');
}

describe('GrantOutputPortAccessModal', () => {
    it('grants a Data Product, a group and a user in one go', async () => {
        const grants = mockApi();
        const user = userEvent.setup();
        renderModal();

        await openConsumers(user);
        await user.click(await screen.findByText('Consumer'));
        await user.click(screen.getByText('Account managers'));
        await user.click(screen.getByText('Jane Doe'));
        await user.type(screen.getByLabelText('Business justification'), 'Weekly review');
        await user.click(screen.getByRole('button', { name: 'Grant Access' }));

        await waitFor(() => expect(grants).toHaveLength(3));
        expect(grants).toEqual(
            expect.arrayContaining([
                { consuming_abstract_data_product_id: 'consumer-id', justification: 'Weekly review' },
                { consuming_identity_id: 'group-id', justification: 'Weekly review' },
                { consuming_identity_id: 'user-id', justification: 'Weekly review' },
            ]),
        );
    });

    it('finds a person by their email', async () => {
        mockApi();
        const user = userEvent.setup();
        renderModal();

        await openConsumers(user);
        await user.keyboard('jane.doe@');

        expect(option('Jane Doe')).toBeInTheDocument();
        expect(screen.queryByText('Account managers')).not.toBeInTheDocument();
    });

    it('stays locked until every grant in the batch has finished', async () => {
        mockApi();
        let releaseFirstGrant = (): void => undefined;
        const firstGrantHeld = new Promise<void>((resolve) => {
            releaseFirstGrant = resolve;
        });
        server.use(
            http.post(
                '*/api/v2/data_products/:dataProductId/output_ports/:outputPortId/input_ports/grant',
                async ({ request }) => {
                    const body = (await request.json()) as { consuming_identity_id?: string };
                    if (!body.consuming_identity_id) await firstGrantHeld;
                    return HttpResponse.json(null);
                },
            ),
        );
        const user = userEvent.setup();
        renderModal();

        await openConsumers(user);
        await user.click(await screen.findByText('Consumer'));
        await user.click(screen.getByText('Account managers'));
        await user.type(screen.getByLabelText('Business justification'), 'Weekly review');
        await user.click(screen.getByRole('button', { name: 'Grant Access' }));
        await delay(100);

        expect(screen.getByRole('button', { name: /Grant Access/ })).toBeDisabled();
        expect(screen.getByRole('button', { name: 'Cancel' })).toBeDisabled();
        expect(screen.getAllByRole('combobox')[0]).toBeDisabled();
        releaseFirstGrant();
    });

    it('keeps only the consumers that failed selected, so a retry sends just those', async () => {
        const grants = mockApi();
        server.use(
            http.post(
                '*/api/v2/data_products/:dataProductId/output_ports/:outputPortId/input_ports/grant',
                async ({ request }) => {
                    const body = (await request.json()) as { consuming_identity_id?: string };
                    grants.push(body);
                    return body.consuming_identity_id === 'group-id'
                        ? HttpResponse.json({ detail: 'nope' }, { status: 409 })
                        : HttpResponse.json(null);
                },
            ),
        );
        const user = userEvent.setup();
        renderModal();

        await openConsumers(user);
        await user.click(await screen.findByText('Consumer'));
        await user.click(screen.getByText('Account managers'));
        await user.type(screen.getByLabelText('Business justification'), 'Weekly review');
        await user.click(screen.getByRole('button', { name: 'Grant Access' }));
        expect(await screen.findByText('Failed to grant access to 1 of 2 consumers')).toBeInTheDocument();
        grants.length = 0;
        await user.click(screen.getByRole('button', { name: /Grant Access/ }));

        await waitFor(() => expect(grants).toHaveLength(1));
        expect(grants).toEqual([{ consuming_identity_id: 'group-id', justification: 'Weekly review' }]);
    });

    it('greys out Data Products and Explorations on an Output Port only for users and groups', async () => {
        mockApi({ allowedConsumers: AllowedConsumers.Identities });
        const user = userEvent.setup();
        renderModal();

        await openConsumers(user);

        expect(await screen.findByText('Account managers')).toBeInTheDocument();
        expect(option('Consumer')).toHaveClass('ant-select-item-option-disabled');
        expect(option('My exploration')).toHaveClass('ant-select-item-option-disabled');
        expect(option('Jane Doe')).not.toHaveClass('ant-select-item-option-disabled');
    });

    it('greys out users and groups on an Output Port only for Data Products and Explorations', async () => {
        mockApi({ allowedConsumers: AllowedConsumers.DataProductsAndExplorations });
        const user = userEvent.setup();
        renderModal();

        await openConsumers(user);

        expect(await screen.findByText('Account managers')).toBeInTheDocument();
        expect(option('Account managers')).toHaveClass('ant-select-item-option-disabled');
        expect(option('Jane Doe')).toHaveClass('ant-select-item-option-disabled');
        expect(option('Consumer')).not.toHaveClass('ant-select-item-option-disabled');
    });

    it('greys out Explorations for Invite only Output Ports', async () => {
        mockApi({ accessFunction: OutputPortAccessFunction.Private });
        const user = userEvent.setup();
        renderModal();

        await openConsumers(user);

        expect(await screen.findByText('My exploration')).toBeInTheDocument();
        expect(option('My exploration')).toHaveClass('ant-select-item-option-disabled');
        expect(option('Consumer')).not.toHaveClass('ant-select-item-option-disabled');
    });

    it('disables granting until the output port has loaded', async () => {
        mockApi();
        server.use(
            http.get('*/api/v2/data_products/:dataProductId/output_ports/:outputPortId', () => delay('infinite')),
        );
        renderModal();

        expect(await screen.findByRole('button', { name: 'Grant Access' })).toBeDisabled();
    });
});
