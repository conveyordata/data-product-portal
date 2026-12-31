import { delay, HttpResponse, http } from 'msw';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Cart from '@/pages/cart/cart.page.tsx';
import {
    AccessDurationType,
    AllowedConsumers,
    type GetOutputPortAccessDurationsResponse,
    type GetOutputPortsResponseItem,
    type OutputPortAccessDuration,
    OutputPortAccessFunction,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { InputPortStatus } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { DataProductChoiceOptions } from '@/store/features/cart/cart-slice.ts';
import { mockGroup, mockIdentitiesHttp } from '@/tests/mocks/identities.ts';
import { mockGetOutputPorts, mockOutputPorts } from '@/tests/mocks/outputPorts.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { act, renderWithProviders, screen, userEvent, waitFor, within } from '@/tests/test-utils.tsx';

const FOR_IDENTITIES = 'I want access for myself or others';
const EXPLORE = 'I want to explore this data';
const BUILD = 'I want to build Data Products';
const SUBMIT = 'Submit access requests';
const JUSTIFICATION = 'Explain why you need access to these Output Ports';
const ALREADY_REQUESTED = /The selected user or group already has access to/;

type CartItem = {
    id: string;
    allowed?: AllowedConsumers;
    accessFunction?: OutputPortAccessFunction;
    myAccess?: InputPortStatus;
    groupAccess?: InputPortStatus;
};

const renderCart = (
    items: CartItem[],
    savedChoice: DataProductChoiceOptions | null = null,
    currentUser = mockUsers[0],
) => {
    mockIdentitiesHttp();
    mockGetOutputPorts(
        items.map(
            ({
                id,
                allowed = AllowedConsumers.All,
                accessFunction = OutputPortAccessFunction.Restricted,
            }): GetOutputPortsResponseItem => ({
                ...mockOutputPorts[0],
                id,
                name: `Port ${id}`,
                allowed_consumers: allowed,
                access_type: { ...mockOutputPorts[0].access_type, access_function: accessFunction },
            }),
        ),
    );
    const submitted = vi.fn();
    const lookedUp = vi.fn();
    server.use(
        http.get('*/api/v2/:kind/:id/input_ports', ({ params }) => {
            lookedUp(`${params.kind}/${params.id}`);
            const accessOf = ({ id, myAccess, groupAccess }: CartItem) => {
                if (params.id === mockGroup.id) return groupAccess;
                if (params.id === mockUsers[0].id) return myAccess;
                return id === 'free' ? undefined : InputPortStatus.Approved;
            };
            return HttpResponse.json({
                input_ports: items
                    .map((item) => ({ output_port_id: item.id, status: accessOf(item) }))
                    .filter(({ status }) => status)
                    .map((inputPort) => ({ ...inputPort, current_request: { decision: inputPort.status } })),
            });
        }),
        http.post('*/api/v2/:kind/:id/input_ports', async ({ params, request }) => {
            submitted(`${params.kind}/${params.id}`, await request.json());
            return HttpResponse.json({ input_port_ids: ['input-port-1'] });
        }),
    );
    const { rerender, unmount } = renderWithProviders(<Cart />, {
        routerProps: { initialEntries: ['/cart'] },
        preloadedState: {
            cart: { DatasetIds: items.map(({ id }) => id), dataProductTypeChoice: savedChoice },
        },
        currentUser,
    });
    return { submitted, lookedUp, rerender, unmount };
};

const tile = async (title: string) => (await screen.findByText(title)).closest('.ant-card');
const selected = (name: string) => screen.getByTitle(name);
const pick = async (user: ReturnType<typeof userEvent.setup>, search: string, name: string) => {
    await user.type(screen.getByLabelText('Who needs access?'), search);
    await user.click(await screen.findByText(name, { selector: '.ant-select-item-option .ant-typography' }));
};
const submitButton = async () => (await screen.findByText(SUBMIT)).closest('button');

const permanent = { access_duration_type: AccessDurationType.Permanent, days: -1 };

const mockIdentityDuration = (identityDuration: OutputPortAccessDuration) =>
    server.use(
        http.get('*/api/v2/data_products/:dataProductId/output_ports/:id/access_durations', ({ params }) =>
            HttpResponse.json<GetOutputPortAccessDurationsResponse>({
                id: String(params.id),
                data_product_access_duration: permanent,
                exploration_access_duration: permanent,
                identity_access_duration: identityDuration,
            }),
        ),
    );

describe('Cart for yourself or others', () => {
    beforeEach(() => localStorage.clear());
    afterEach(() => localStorage.clear());

    it('requests access for the current user', async () => {
        const user = userEvent.setup();
        const { submitted } = renderCart([{ id: 'a' }, { id: 'b' }]);

        await user.click(await screen.findByText(FOR_IDENTITIES));
        await user.type(await screen.findByPlaceholderText(JUSTIFICATION), 'Quarterly forecast');
        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        await user.click(await screen.findByText(SUBMIT));

        await waitFor(() =>
            expect(submitted).toHaveBeenCalledWith(`users/${mockUsers[0].id}`, {
                output_ports: [{ output_port_id: 'a' }, { output_port_id: 'b' }],
                justification: 'Quarterly forecast',
            }),
        );
        expect(await screen.findByText(/Your cart is empty/)).toBeInTheDocument();
    });

    it.each([
        { search: 'bob@example.com', name: 'Bob Jones', path: `users/${mockUsers[1].id}` },
        { search: 'finance', name: 'Finance Team', path: `groups/${mockGroup.id}` },
    ])('requests access for $name instead of yourself', async ({ search, name, path }) => {
        const user = userEvent.setup();
        const { submitted } = renderCart([{ id: 'free' }]);
        await user.click(await screen.findByText(FOR_IDENTITIES));

        await pick(user, search, name);
        await user.type(await screen.findByPlaceholderText(JUSTIFICATION), 'Quarterly forecast');
        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        await user.click(await screen.findByText(SUBMIT));

        await waitFor(() => expect(submitted).toHaveBeenCalledTimes(1));
        expect(submitted).toHaveBeenCalledWith(path, {
            output_ports: [{ output_port_id: 'free' }],
            justification: 'Quarterly forecast',
        });
        expect(await screen.findByText(/Your cart is empty/)).toBeInTheDocument();
    });

    it('checks existing access of the selected group instead of your own', async () => {
        const user = userEvent.setup();
        renderCart([
            { id: 'a', myAccess: InputPortStatus.Approved },
            { id: 'b', groupAccess: InputPortStatus.Pending },
        ]);
        await user.click(await screen.findByText(FOR_IDENTITIES));
        expect(await screen.findByText(ALREADY_REQUESTED)).toBeInTheDocument();

        await pick(user, 'finance', 'Finance Team');
        await user.click(await screen.findByText('Remove from cart'));

        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        expect(screen.getByText('Port a')).toBeInTheDocument();
        expect(screen.queryByText('Port b')).not.toBeInTheDocument();
    });

    it('keeps who you picked when returning to the cart, but not for another user', async () => {
        const user = userEvent.setup();
        const { rerender, unmount } = renderCart([{ id: 'a' }], DataProductChoiceOptions.identity);
        await screen.findByPlaceholderText(JUSTIFICATION);
        await pick(user, 'finance', 'Finance Team');

        rerender(<div />);
        rerender(<Cart />);
        await waitFor(() => expect(selected('Finance Team')).toBeInTheDocument());
        unmount();

        const reloaded = renderCart([{ id: 'a' }], DataProductChoiceOptions.identity);
        server.use(
            http.get('*/api/v2/groups', async () => {
                await delay(200);
                return HttpResponse.json({ groups: [mockGroup] });
            }),
        );
        await waitFor(() => expect(reloaded.lookedUp).toHaveBeenCalledWith(`groups/${mockGroup.id}`));
        expect(reloaded.lookedUp).not.toHaveBeenCalledWith(`users/${mockGroup.id}`);
        reloaded.unmount();

        renderCart([{ id: 'a' }], DataProductChoiceOptions.identity, mockUsers[1]);
        await waitFor(() => expect(selected('Bob Jones')).toBeInTheDocument());
        expect(screen.queryByTitle('Finance Team')).not.toBeInTheDocument();
    });

    it('keeps the cart when the API refuses the request', async () => {
        const user = userEvent.setup();
        renderCart([{ id: 'a' }]);
        const refused = vi.fn();
        server.use(
            http.post(`*/api/v2/users/${mockUsers[0].id}/input_ports`, () => {
                refused();
                return HttpResponse.json({ detail: 'already has access' }, { status: 400 });
            }),
        );

        await user.click(await screen.findByText(FOR_IDENTITIES));
        await user.type(await screen.findByPlaceholderText(JUSTIFICATION), 'Quarterly forecast');
        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        await user.click(await screen.findByText(SUBMIT));

        await waitFor(() => expect(refused).toHaveBeenCalled());
        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        expect(screen.getByText('Port a')).toBeInTheDocument();
    });

    it('keeps the cart when the user leaves before the request finishes', async () => {
        const user = userEvent.setup();
        const { rerender } = renderCart([{ id: 'a' }]);
        let finish: () => void = () => undefined;
        const pending = new Promise<void>((resolve) => {
            finish = resolve;
        });
        const answered = vi.fn();
        server.use(
            http.post(`*/api/v2/users/${mockUsers[0].id}/input_ports`, async () => {
                await pending;
                answered();
                return HttpResponse.json({ input_port_ids: ['ip-1'] });
            }),
        );
        await user.click(await screen.findByText(FOR_IDENTITIES));
        await user.type(await screen.findByPlaceholderText(JUSTIFICATION), 'Quarterly forecast');
        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        await user.click(await screen.findByText(SUBMIT));

        rerender(<div />);
        finish();
        await waitFor(() => expect(answered).toHaveBeenCalled());
        await act(() => new Promise((resolve) => setTimeout(resolve, 100)));
        rerender(<Cart />);

        expect(await screen.findByText('Port a')).toBeInTheDocument();
    });

    it('shows how long access for users and groups lasts in the summary', async () => {
        const user = userEvent.setup();
        mockIdentityDuration({ access_duration_type: AccessDurationType.TimeBound, days: 45 });
        renderCart([{ id: 'a' }]);

        await user.click(await screen.findByText(FOR_IDENTITIES));

        expect(await screen.findByText('Timebound access (45 days)')).toBeInTheDocument();
    });

    it('shows permanent access in the summary and no second row of tiles', async () => {
        const user = userEvent.setup();
        mockIdentityDuration(permanent);
        renderCart([{ id: 'a' }]);

        await user.click(await screen.findByText(FOR_IDENTITIES));

        expect(await screen.findByText('Permanent access')).toBeInTheDocument();
        expect(screen.queryByText(/Create a new/)).not.toBeInTheDocument();
    });

    it.each([
        { allowed: AllowedConsumers.All, greyedOut: [] },
        { allowed: AllowedConsumers.Identities, greyedOut: [EXPLORE, BUILD] },
        { allowed: AllowedConsumers.DataProductsAndExplorations, greyedOut: [FOR_IDENTITIES] },
    ])('keeps the tiles in the same place when the cart allows $allowed', async ({ allowed, greyedOut }) => {
        renderCart([{ id: 'a', allowed }]);

        for (const title of greyedOut) {
            await waitFor(async () => expect(await tile(title)).toHaveAttribute('aria-disabled', 'true'));
        }
        await screen.findByText(FOR_IDENTITIES);
        expect(
            screen.getAllByText(/^I want (to explore|to build|access)/).map(({ textContent }) => textContent),
        ).toEqual([EXPLORE, BUILD, FOR_IDENTITIES]);
    });

    it('preselects the tile when the cart only allows users and groups', async () => {
        renderCart([{ id: 'a', allowed: AllowedConsumers.Identities }]);

        expect(await screen.findByPlaceholderText(JUSTIFICATION)).toBeInTheDocument();
        for (const title of [EXPLORE, BUILD]) {
            expect(await tile(title)).toHaveAttribute('aria-disabled', 'true');
        }
    });

    it.each([
        {
            item: { id: 'a', allowed: AllowedConsumers.DataProductsAndExplorations },
            reason: "Your cart has Output Ports that don't allow users and groups: Port a. Remove them from the cart to choose this option.",
        },
        {
            item: { id: 'a', accessFunction: OutputPortAccessFunction.Private },
            reason: 'Your cart has Invite only Output Ports, where only the owner can grant users and groups access: Port a. Remove them from the cart to choose this option.',
        },
    ])('greys the tile out for one Output Port and explains it on hover: $reason', async ({ item, reason }) => {
        const user = userEvent.setup();
        renderCart([item, { id: 'b' }]);
        await waitFor(async () => expect(await tile(FOR_IDENTITIES)).toHaveAttribute('aria-disabled', 'true'));
        const title = screen.getByText(FOR_IDENTITIES);

        expect(title.className).toBe(screen.getByText(EXPLORE).className);
        expect(screen.getByText('Use it directly, for example to open a dashboard or app')).toBeInTheDocument();
        expect(screen.queryByText(reason)).not.toBeInTheDocument();
        await user.hover(title);
        expect(await screen.findByText(reason)).toBeInTheDocument();
        await user.click(title);

        expect(screen.queryByPlaceholderText(JUSTIFICATION)).not.toBeInTheDocument();
        expect(await tile(BUILD)).toHaveAttribute('aria-disabled', 'false');
    });

    it('greys out exploring for an Invite only Output Port, also when it was chosen before', async () => {
        const user = userEvent.setup();
        renderCart(
            [{ id: 'a', accessFunction: OutputPortAccessFunction.Private }, { id: 'b' }],
            DataProductChoiceOptions.exploration,
        );

        await waitFor(async () => expect(await tile(EXPLORE)).toHaveAttribute('aria-disabled', 'true'));
        expect(await tile(BUILD)).toHaveAttribute('aria-disabled', 'false');
        expect(screen.queryByText(/Create a new/)).not.toBeInTheDocument();
        await user.hover(screen.getByText(EXPLORE));
        expect(
            await screen.findByText(
                "Your cart has Invite only Output Ports, which Explorations can't use: Port a. Remove them from the cart to choose this option.",
            ),
        ).toBeInTheDocument();
    });

    it('leaves only the tile that fits every Output Port', async () => {
        renderCart([{ id: 'a' }, { id: 'b', allowed: AllowedConsumers.Identities }]);

        expect(await screen.findByPlaceholderText(JUSTIFICATION)).toBeInTheDocument();
        for (const title of [EXPLORE, BUILD]) {
            expect(await tile(title)).toHaveAttribute('aria-disabled', 'true');
        }
        await waitFor(async () => expect(await submitButton()).toBeEnabled());
    });

    it('explains on the page why no tile fits', async () => {
        renderCart([
            { id: 'a', allowed: AllowedConsumers.Identities },
            { id: 'b', allowed: AllowedConsumers.DataProductsAndExplorations },
        ]);

        expect(await screen.findByText(/don't allow Data Products and Explorations: Port a\./)).toBeInTheDocument();
        expect(screen.getByText(/don't allow users and groups: Port b\./)).toBeInTheDocument();
        for (const title of [EXPLORE, BUILD, FOR_IDENTITIES]) {
            expect(await tile(title)).toHaveAttribute('aria-disabled', 'true');
        }
    });

    it('shows the Allowed Consumers only after opening an Output Port in the summary', async () => {
        const user = userEvent.setup();
        renderCart([{ id: 'a', allowed: AllowedConsumers.Identities }]);
        await screen.findByPlaceholderText(JUSTIFICATION);
        expect(screen.queryByText(/Allowed Consumers/)).not.toBeInTheDocument();

        await user.click(screen.getByText('Port a'));

        expect(await screen.findByText('Allowed Consumers')).toBeInTheDocument();
        expect(screen.getByText('Users and groups')).toBeInTheDocument();
    });

    it.each([InputPortStatus.Approved, InputPortStatus.Pending])(
        'blocks submit until an Output Port with %s access is removed from the cart',
        async (myAccess) => {
            const user = userEvent.setup();
            renderCart([{ id: 'a', myAccess }, { id: 'b' }]);

            await user.click(await screen.findByText(FOR_IDENTITIES));

            const alert = within((await screen.findByText(ALREADY_REQUESTED)).closest('[role="alert"]') as HTMLElement);
            expect(await submitButton()).toBeDisabled();
            expect(alert.getByText('Port a')).toBeInTheDocument();
            expect(alert.queryByText('Port b')).not.toBeInTheDocument();

            await user.click(screen.getByText('Remove from cart'));

            await waitFor(async () => expect(await submitButton()).toBeEnabled());
            expect(screen.queryByText(ALREADY_REQUESTED)).not.toBeInTheDocument();
        },
    );

    it('allows requesting again after a denial', async () => {
        const user = userEvent.setup();
        renderCart([{ id: 'a', myAccess: InputPortStatus.Denied }]);

        await user.click(await screen.findByText(FOR_IDENTITIES));

        await waitFor(async () => expect(await submitButton()).toBeEnabled());
        expect(screen.queryByText(ALREADY_REQUESTED)).not.toBeInTheDocument();
    });

    it('picks up a denial when returning to the cart', async () => {
        const user = userEvent.setup();
        const item: CartItem = { id: 'a', myAccess: InputPortStatus.Pending };
        const { rerender } = renderCart([item]);
        await user.click(await screen.findByText(FOR_IDENTITIES));
        await screen.findByText(ALREADY_REQUESTED);

        rerender(<div />);
        item.myAccess = InputPortStatus.Denied;
        rerender(<Cart />);

        await waitFor(() => expect(screen.queryByText(ALREADY_REQUESTED)).not.toBeInTheDocument());
        expect(await submitButton()).toBeEnabled();
    });
});
