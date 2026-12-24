import { HttpResponse, http } from 'msw';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Cart from '@/pages/cart/cart.page.tsx';
import {
    AllowedConsumers,
    type GetOutputPortsResponseItem,
    OutputPortAccessFunction,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { InputPortStatus } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { mockGetOutputPorts, mockOutputPorts } from '@/tests/mocks/outputPorts.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const FOR_MYSELF = 'I want access for myself';
const EXPLORE = 'I want to explore this data';
const BUILD = 'I want to build Data Products';
const SUBMIT = 'Submit access requests';
const JUSTIFICATION = 'Explain why you need access to these Output Ports';

type CartItem = {
    id: string;
    allowed?: AllowedConsumers;
    accessFunction?: OutputPortAccessFunction;
    myAccess?: InputPortStatus;
};

const renderCart = (items: CartItem[]) => {
    mockGetOutputPorts(
        items.map(
            ({ id, accessFunction = OutputPortAccessFunction.Restricted }): GetOutputPortsResponseItem => ({
                ...mockOutputPorts[0],
                id,
                name: `Port ${id}`,
                access_type: { ...mockOutputPorts[0].access_type, access_function: accessFunction },
            }),
        ),
    );
    const itemFor = (id: unknown) => items.find((item) => item.id === id);
    const submitted = vi.fn();
    server.use(
        http.get('*/api/v2/data_products/:dp/output_ports/:id', ({ params }) =>
            HttpResponse.json({
                id: params.id,
                allowed_consumers: itemFor(params.id)?.allowed ?? AllowedConsumers.All,
            }),
        ),
        http.get('*/api/v2/data_products/:dp/output_ports/:id/input_ports', ({ params }) => {
            const status = itemFor(params.id)?.myAccess;
            return HttpResponse.json({
                input_ports: [
                    { consuming_identity_id: mockUsers[1].id, status: InputPortStatus.Approved },
                    ...(status ? [{ consuming_identity_id: mockUsers[0].id, status }] : []),
                ],
            });
        }),
        http.post('*/api/v2/identities/input_ports', async ({ request }) => {
            submitted(await request.json());
            return HttpResponse.json({ input_port_ids: [] });
        }),
    );
    const { rerender } = renderWithProviders(<Cart />, {
        routerProps: { initialEntries: ['/cart'] },
        preloadedState: { cart: { DatasetIds: items.map(({ id }) => id) } },
        currentUser: mockUsers[0],
    });
    return { submitted, rerender };
};

const tile = async (title: string) => (await screen.findByText(title)).closest('.ant-card');
const submitButton = async () => (await screen.findByText(SUBMIT)).closest('button');

describe('Cart for yourself', () => {
    beforeEach(() => localStorage.clear());
    afterEach(() => localStorage.clear());

    it('requests access for the current user', async () => {
        const user = userEvent.setup();
        const { submitted } = renderCart([{ id: 'a' }, { id: 'b' }]);

        await user.click(await screen.findByText(FOR_MYSELF));
        await user.type(await screen.findByPlaceholderText(JUSTIFICATION), 'Quarterly forecast');
        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        await user.click(await screen.findByText(SUBMIT));

        await waitFor(() =>
            expect(submitted).toHaveBeenCalledWith({
                consuming_identity_ids: [mockUsers[0].id],
                output_ports: [{ output_port_id: 'a' }, { output_port_id: 'b' }],
                justification: 'Quarterly forecast',
            }),
        );
        expect(await screen.findByText(/Your cart is empty/)).toBeInTheDocument();
    });

    it('shows permanent access in the summary and no second row of tiles', async () => {
        const user = userEvent.setup();
        renderCart([{ id: 'a' }]);

        await user.click(await screen.findByText(FOR_MYSELF));

        expect(await screen.findByText('Permanent access')).toBeInTheDocument();
        expect(screen.queryByText(/Create a new/)).not.toBeInTheDocument();
    });

    it.each([
        { allowed: AllowedConsumers.All, greyedOut: [] },
        { allowed: AllowedConsumers.Identities, greyedOut: [EXPLORE, BUILD] },
        { allowed: AllowedConsumers.DataProductsAndExplorations, greyedOut: [FOR_MYSELF] },
    ])('keeps the tiles in the same place when the cart allows $allowed', async ({ allowed, greyedOut }) => {
        renderCart([{ id: 'a', allowed }]);

        for (const title of greyedOut) {
            await waitFor(async () => expect(await tile(title)).toHaveAttribute('aria-disabled', 'true'));
        }
        await screen.findByText(FOR_MYSELF);
        expect(
            screen.getAllByText(/^I want (to explore|to build|access)/).map(({ textContent }) => textContent),
        ).toEqual([EXPLORE, BUILD, FOR_MYSELF]);
    });

    it('preselects the tile when the cart only allows users and groups', async () => {
        renderCart([{ id: 'a', allowed: AllowedConsumers.Identities }]);

        expect(await screen.findByPlaceholderText(JUSTIFICATION)).toBeInTheDocument();
        for (const title of [EXPLORE, BUILD]) {
            expect(await tile(title)).toHaveAttribute('aria-disabled', 'true');
        }
        expect(
            screen.getAllByText("Your cart only has Output Ports that don't allow Data Products and Explorations"),
        ).toHaveLength(2);
    });

    it.each([
        {
            item: { id: 'a', allowed: AllowedConsumers.DataProductsAndExplorations },
            reason: "Your cart only has Output Ports that don't allow users and groups",
        },
        {
            item: { id: 'a', accessFunction: OutputPortAccessFunction.Private },
            reason: 'Your cart only has Invite only Output Ports, where only the owner can grant users and groups access',
        },
    ])('greys the tile out: $reason', async ({ item, reason }) => {
        const user = userEvent.setup();
        renderCart([item]);

        await screen.findByText(reason);
        expect(await tile(FOR_MYSELF)).toHaveAttribute('aria-disabled', 'true');
        await user.click(screen.getByText(FOR_MYSELF));

        expect(screen.queryByPlaceholderText(JUSTIFICATION)).not.toBeInTheDocument();
        expect(await tile(BUILD)).not.toHaveAttribute('aria-disabled', 'true');
    });

    it('blocks a mixed cart and names the Output Port that does not fit', async () => {
        const user = userEvent.setup();
        renderCart([{ id: 'a' }, { id: 'b', allowed: AllowedConsumers.DataProductsAndExplorations }]);

        await user.click(await screen.findByText(FOR_MYSELF));

        expect(await screen.findByText(/Your choice is not possible for Port b\./)).toBeInTheDocument();
        expect(await submitButton()).toBeDisabled();
    });

    it.each([InputPortStatus.Approved, InputPortStatus.Pending])(
        'skips an Output Port with %s access and submits the rest',
        async (myAccess) => {
            const user = userEvent.setup();
            renderCart([{ id: 'a', myAccess }, { id: 'b' }]);

            await user.click(await screen.findByText(FOR_MYSELF));

            expect(await screen.findByText(/open request for, Port a\. It will be skipped/)).toBeInTheDocument();
            expect(await submitButton()).toBeEnabled();
        },
    );

    it('skips an Invite only Output Port the owner already granted', async () => {
        const user = userEvent.setup();
        renderCart([
            { id: 'a', accessFunction: OutputPortAccessFunction.Private, myAccess: InputPortStatus.Approved },
            { id: 'b' },
        ]);

        await user.click(await screen.findByText(FOR_MYSELF));

        expect(await screen.findByText(/open request for, Port a\. It will be skipped/)).toBeInTheDocument();
        expect(screen.queryByText(/Your choice is not possible/)).not.toBeInTheDocument();
        expect(await submitButton()).toBeEnabled();
    });

    it('blocks submit when nothing is left to request', async () => {
        const user = userEvent.setup();
        renderCart([{ id: 'a', myAccess: InputPortStatus.Approved }]);

        await user.click(await screen.findByText(FOR_MYSELF));

        expect(await screen.findByText(/everything in your cart/)).toBeInTheDocument();
        expect(await submitButton()).toBeDisabled();
    });

    it('allows requesting again after a denial', async () => {
        const user = userEvent.setup();
        renderCart([{ id: 'a', myAccess: InputPortStatus.Denied }]);

        await user.click(await screen.findByText(FOR_MYSELF));

        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        expect(screen.queryByText(/everything in your cart/)).not.toBeInTheDocument();
    });

    it('picks up a denial when returning to the cart', async () => {
        const user = userEvent.setup();
        const item: CartItem = { id: 'a', myAccess: InputPortStatus.Pending };
        const { rerender } = renderCart([item]);
        await user.click(await screen.findByText(FOR_MYSELF));
        await screen.findByText(/everything in your cart/);

        rerender(<div />);
        item.myAccess = InputPortStatus.Denied;
        rerender(<Cart />);

        await waitFor(() => expect(screen.queryByText(/everything in your cart/)).not.toBeInTheDocument());
        expect(await submitButton()).toBeEnabled();
    });
});
