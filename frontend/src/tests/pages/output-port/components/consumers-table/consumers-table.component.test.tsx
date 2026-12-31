import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { ConsumersTable } from '@/pages/output-port/components/dataset-tabs/consumers-tab/components/consumers-table/consumers-table.component.tsx';
import { ConsumersTab } from '@/pages/output-port/components/dataset-tabs/consumers-tab/consumers-tab.tsx';
import {
    AbstractDataProductType,
    AccessDurationType,
    InputPortConsumerType,
    InputPortRequestDecision,
    InputPortStatus,
    type OutputPortInputPort,
    RenewalStatus,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { allowAllAuth } from '@/tests/mocks/auth.ts';
import { mockExpiringSoonThreshold } from '@/tests/mocks/configurationAccessDurations.ts';
import { mockDataProductHttp } from '@/tests/mocks/dataProducts.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUserPendingActions } from '@/tests/mocks/userPendingActions.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const requester = {
    id: 'user-1',
    email: 'john@example.com',
    external_id: 'john',
    first_name: 'John',
    last_name: 'Doe',
    has_seen_tour: true,
};

function dateInDays(days: number): string {
    const date = new Date();
    date.setDate(date.getDate() + days);
    return date.toISOString().slice(0, 10);
}

function consumer(
    status: InputPortStatus,
    renewalStatus: RenewalStatus | null,
    validUntil: string | null,
): OutputPortInputPort {
    return {
        id: 'input-port-1',
        status,
        renewal_status: renewalStatus,
        consumer_type: InputPortConsumerType.AbstractDataProduct,
        consuming_abstract_data_product_id: 'consumer-1',
        consuming_abstract_data_product: {
            name: 'Consumer Product',
            namespace: 'consumer-product',
            abstract_data_product_type: AbstractDataProductType.DataProducts,
            is_redacted: false,
        },
        current_request: {
            id: 'request-1',
            justification: 'Because',
            valid_until: validUntil,
            access_duration_type: AccessDurationType.TimeBound,
            requested_by: requester,
            decision: InputPortRequestDecision.Approved,
            created_on: '2026-01-01T00:00:00',
            requested_on: '2026-01-01T00:00:00',
        },
    };
}

function mockApi() {
    mockDataProductHttp('consumer-1');
    allowAllAuth();
    mockUserPendingActions([]);
    mockExpiringSoonThreshold();
}

function renderTable(link: OutputPortInputPort) {
    mockApi();
    return renderWithProviders(
        <ConsumersTable
            dataProductId="dp-1"
            outputPortId="op-1"
            dataProducts={[link]}
            showAccessMode={false}
            query={{ isFetching: false, isUninitialized: false, isError: false, refetch: () => undefined }}
        />,
        {
            routerProps: {},
        },
    );
}

type Buttons = {
    renew: boolean;
    review: boolean;
    revoke: boolean;
};

describe('ConsumersTable', () => {
    it.each<[string, InputPortStatus, RenewalStatus | null, string | null, Buttons]>([
        [
            'Approved, far from expiry',
            InputPortStatus.Approved,
            null,
            dateInDays(365),
            { renew: false, review: false, revoke: true },
        ],
        [
            'Approved, expiring soon',
            InputPortStatus.Approved,
            null,
            dateInDays(5),
            { renew: true, review: false, revoke: true },
        ],
        [
            'Approved, renewal pending',
            InputPortStatus.Approved,
            RenewalStatus.Pending,
            dateInDays(5),
            { renew: false, review: true, revoke: true },
        ],
        [
            'Approved, renewal declined',
            InputPortStatus.Approved,
            RenewalStatus.Denied,
            dateInDays(365),
            { renew: true, review: false, revoke: true },
        ],
        ['Pending', InputPortStatus.Pending, null, null, { renew: false, review: true, revoke: false }],
        ['Revoked', InputPortStatus.Revoked, null, null, { renew: true, review: false, revoke: false }],
        ['Expired', InputPortStatus.Expired, null, dateInDays(-1), { renew: true, review: false, revoke: false }],
        ['Denied', InputPortStatus.Denied, null, null, { renew: true, review: false, revoke: false }],
        ['Cancelled', InputPortStatus.Cancelled, null, null, { renew: true, review: false, revoke: false }],
        [
            'Revoked, renewal pending',
            InputPortStatus.Revoked,
            RenewalStatus.Pending,
            null,
            { renew: false, review: true, revoke: false },
        ],
    ])('%s', async (_description, status, renewalStatus, validUntil, expected) => {
        renderTable(consumer(status, renewalStatus, validUntil));

        await screen.findByText('Consumer Product');
        await waitFor(() =>
            expect({
                renew: screen.queryByText('Renew Access') !== null,
                review: screen.queryByText('Review Access Request') !== null,
                revoke: screen.queryByText('Revoke Access') !== null,
            }).toEqual(expected),
        );
    });

    it('renews access for the consumer after confirmation', async () => {
        const user = userEvent.setup();
        let body: unknown;
        server.use(
            http.post('*/api/v2/data_products/dp-1/output_ports/op-1/input_ports/renew', async ({ request }) => {
                body = await request.json();
                return HttpResponse.json(null);
            }),
        );
        renderTable(consumer(InputPortStatus.Revoked, null, null));

        const renewButton = await screen.findByRole('button', { name: 'Renew Access' });
        await waitFor(() => expect(renewButton).toBeEnabled());
        await user.click(renewButton);
        await user.click(await screen.findByRole('button', { name: 'Confirm' }));

        await waitFor(() => expect(body).toEqual({ consuming_data_product_id: 'consumer-1' }));
    });

    it('refreshes the consumers after renewing access', async () => {
        const user = userEvent.setup();
        let renewed = false;
        mockApi();
        server.use(
            http.get('*/api/v2/data_products/dp-1/output_ports/op-1/input_ports/', () =>
                HttpResponse.json({
                    input_ports: [consumer(renewed ? InputPortStatus.Approved : InputPortStatus.Revoked, null, null)],
                }),
            ),
            http.post('*/api/v2/data_products/dp-1/output_ports/op-1/input_ports/renew', () => {
                renewed = true;
                return HttpResponse.json(null);
            }),
        );
        renderWithProviders(<ConsumersTab dataProductId="dp-1" outputPortId="op-1" />, { routerProps: {} });

        const renewButton = await screen.findByRole('button', { name: 'Renew Access' });
        await waitFor(() => expect(renewButton).toBeEnabled());
        await user.click(renewButton);
        await user.click(await screen.findByRole('button', { name: 'Confirm' }));

        expect(await screen.findByRole('button', { name: 'Revoke Access' })).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: 'Renew Access' })).not.toBeInTheDocument();
    });

    it.each([false, true])('shows the access mode column if any consumer has an access mode: %s', async (visible) => {
        const user = userEvent.setup();
        const withoutMode = consumer(InputPortStatus.Approved, null, null);
        const other = consumer(InputPortStatus.Approved, null, null);
        other.id = 'input-port-2';
        other.consuming_abstract_data_product = {
            name: 'Other Product',
            namespace: 'other-product',
            abstract_data_product_type: AbstractDataProductType.DataProducts,
            is_redacted: false,
        };
        if (visible) {
            other.current_request.access_mode = { id: 'mode-1', name: 'Basic', description: '' };
        }
        mockApi();
        server.use(
            http.get('*/api/v2/data_products/dp-1/output_ports/op-1/input_ports/', () =>
                HttpResponse.json({ input_ports: [withoutMode, other] }),
            ),
        );
        renderWithProviders(<ConsumersTab dataProductId="dp-1" outputPortId="op-1" />, { routerProps: {} });

        await screen.findByText('Other Product');
        await user.type(screen.getByPlaceholderText('Search consumers by name'), 'Consumer');
        await waitFor(() => expect(screen.queryByText('Other Product')).not.toBeInTheDocument());

        if (visible) {
            expect(screen.getByText('Access mode')).toBeInTheDocument();
        } else {
            expect(screen.queryByText('Access mode')).not.toBeInTheDocument();
        }
    });

    it.each([
        [
            'group',
            {
                id: 'group-1',
                external_id: 'account-managers',
                display_name: 'Account managers',
                type: 'group' as const,
            },
            'Account managers',
        ],
        [
            'user',
            { ...requester, id: 'user-2', email: 'jane@example.com', first_name: 'Jane', type: 'user' as const },
            'Jane Doe',
        ],
    ])('lists a %s consumer, and renews or revokes it as an identity', async (_, identity, name) => {
        const bodies: Record<string, unknown> = {};
        server.use(
            http.post(
                '*/api/v2/data_products/dp-1/output_ports/op-1/input_ports/:action',
                async ({ params, request }) => {
                    bodies[String(params.action)] = await request.json();
                    return HttpResponse.json(null);
                },
            ),
        );
        const link = consumer(InputPortStatus.Approved, null, dateInDays(5));
        link.consumer_type = InputPortConsumerType.Identity;
        link.consuming_abstract_data_product_id = null;
        link.consuming_abstract_data_product = null;
        link.consuming_identity_id = identity.id;
        link.consuming_identity = identity;

        for (const [button, action] of [
            ['Renew Access', 'renew'],
            ['Revoke Access', 'revoke'],
        ]) {
            const user = userEvent.setup();
            const { unmount } = renderTable(link);
            expect(await screen.findByText(name)).toBeInTheDocument();
            const actionButton = await screen.findByRole('button', { name: button });
            await waitFor(() => expect(actionButton).toBeEnabled());
            await user.click(actionButton);
            await user.click(await screen.findByRole('button', { name: 'Confirm' }));
            await waitFor(() => expect(bodies[action]).toEqual({ consuming_identity_id: identity.id }));
            unmount();
        }
    });
});
