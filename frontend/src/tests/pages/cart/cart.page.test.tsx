import { HttpResponse, http } from 'msw';
import { Link, Route, Routes } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import Cart from '@/pages/cart/cart.page.tsx';
import { DataProductInputPorts } from '@/pages/data-product/components/data-product-tabs/input-ports/input-port-tab.tsx';
import { ExplorationInputPorts } from '@/pages/exploration/components/exploration-input-ports.tsx';
import { useAppDispatch } from '@/store';
import {
    AccessDurationType,
    type GetOutputPortAccessDurationsResponse,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import {
    InputPortRequestDecision,
    InputPortStatus,
    RenewalStatus,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { ResourceNameValidityType } from '@/store/api/services/generated/resourceNamesApi.ts';
import { addOutputPortToCart, selectAccessModeForOutputPortInCart } from '@/store/features/cart/cart-slice.ts';
import { allowAllAuth } from '@/tests/mocks/auth.ts';
import { mockExpiringSoonThreshold } from '@/tests/mocks/configurationAccessDurations.ts';
import { mockAccessModes, mockAccessModesHttp } from '@/tests/mocks/configurationAccessModes.ts';
import { mockDataProductLifecycles } from '@/tests/mocks/configurationDataProductLifecycles.ts';
import { mockGetDataProductTypes } from '@/tests/mocks/configurationDataProductTypes.ts';
import { mockGetDomains } from '@/tests/mocks/configurationDomains.ts';
import { mockGetEnvironments } from '@/tests/mocks/configurationEnvironments.ts';
import { mockDataProductOutputPorts } from '@/tests/mocks/dataProductOutputPorts.ts';
import { mockDataProductInputPorts, mockDataProducts, mockDataProductsHttp } from '@/tests/mocks/dataProducts.ts';
import { mockExplorationInputPorts, mockExplorations, mockExplorationsHttp } from '@/tests/mocks/explorations.ts';
import { mockGetOutputPorts, mockOutputPorts } from '@/tests/mocks/outputPorts.ts';
import {
    mockGetResourceNamesConstraints,
    mockResourceNamesSanitize,
    mockResourceNamesValidate,
} from '@/tests/mocks/resource_names.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockGetTags } from '@/tests/mocks/tags.ts';
import { mockUsers, mockUsersHttp } from '@/tests/mocks/users.ts';
import { act, renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';
import { ApplicationPaths } from '@/types/navigation.ts';

afterEach(() => {
    localStorage.clear();
});

const createNewExploration = async (user: ReturnType<typeof userEvent.setup>) => {
    const existingChoice = await screen.findByText('Create a new Exploration');
    await user.click(existingChoice);
};

const PickAccessMode = ({ accessModeId }: { accessModeId: string }) => {
    const dispatch = useAppDispatch();
    return (
        <Link
            to="/cart"
            onClick={() => dispatch(selectAccessModeForOutputPortInCart({ outputPortId: 'op-1', accessModeId }))}
        >
            Pick access mode
        </Link>
    );
};

const MarketplaceStub = ({ outputPortId }: { outputPortId: string }) => {
    const dispatch = useAppDispatch();
    return (
        <Link to={ApplicationPaths.MarketplaceCart} onClick={() => dispatch(addOutputPortToCart({ outputPortId }))}>
            Add and go to cart
        </Link>
    );
};

describe('Cart', () => {
    beforeEach(() => {
        const permanent = { access_duration_type: AccessDurationType.Permanent, days: 0 };
        server.use(
            http.get('*/api/v2/data_products/:dataProductId/output_ports/:id/access_durations', ({ params }) =>
                HttpResponse.json<GetOutputPortAccessDurationsResponse>({
                    id: String(params.id),
                    data_product_access_duration: permanent,
                    exploration_access_duration: permanent,
                }),
            ),
        );
    });
    const selectDataProducts = async (user: ReturnType<typeof userEvent.setup>) => {
        const dataProductChoice = await screen.findByText('I want to build Data Products');
        await user.click(dataProductChoice);
    };
    const selectExplorations = async (user: ReturnType<typeof userEvent.setup>) => {
        const explorationsChoice = await screen.findByText('I want to explore this data');
        await user.click(explorationsChoice);
    };
    const selectExistingExplorations = async (user: ReturnType<typeof userEvent.setup>) => {
        const existingChoice = await screen.findByText('Select an existing Exploration');
        await user.click(existingChoice);
    };
    describe('Empty cart page', () => {
        it('Should show a message to direct to the Marketplace', async () => {
            mockGetOutputPorts([]);
            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                currentUser: mockUsers[0],
            });

            await screen.findByText(/Your cart is empty/);
        });
    });
    describe('Cart should support existing data products', () => {
        const selectExistingDataProducts = async (user: ReturnType<typeof userEvent.setup>) => {
            const existingChoice = await screen.findByText('Select an existing Data Product');
            await user.click(existingChoice);
        };
        it('should allow users to select an existing data product', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            // Mock the output ports search (cart items)
            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[0].id, []);
            mockDataProductOutputPorts(mockDataProducts[0].id, []);

            const submitHandler = vi.fn(() => HttpResponse.json({}));
            server.use(http.post(`*/api/v2/data_products/${mockDataProducts[0].id}/input_ports`, submitHandler));

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await selectExistingDataProducts(user);

            const selectDataProduct1 = await screen.findByText(mockDataProducts[0].name);
            await user.click(selectDataProduct1);

            const justificationTextArea = await screen.findByPlaceholderText(
                'Explain why you need access to these Output Ports',
            );
            await user.type(justificationTextArea, 'I need this data for my analysis.');

            const submitButton = await screen.findByText('Submit access requests');
            await user.click(submitButton);

            // Assert the submit API was called
            await waitFor(() => {
                expect(submitHandler).toHaveBeenCalled();
            });
        });

        it('When selecting an existing data product with overlap in input ports and the cart it should show a warning', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[0].id);
            mockDataProductOutputPorts(mockDataProducts[0].id, []);

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await selectExistingDataProducts(user);

            const selectDataProduct1 = await screen.findByText(mockDataProducts[0].name);
            await user.click(selectDataProduct1);

            await waitFor(() => {
                expect(screen.getByText(/The selected Data Product already has access to/)).toBeInTheDocument();
            });
        });

        it('When selecting an existing data product with overlap in output ports and the cart should show a warning', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[0].id, []);
            mockDataProductOutputPorts(mockDataProducts[0].id);

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await selectExistingDataProducts(user);

            const selectDataProduct1 = await screen.findByText(mockDataProducts[0].name);
            await user.click(selectDataProduct1);

            await waitFor(() => {
                expect(screen.getByText(/part of the selected Data Product/)).toBeInTheDocument();
            });
        });

        it('hides the Output Ports of the previous Data Product while the next one loads', async () => {
            const user = userEvent.setup();
            allowAllAuth();
            const [first, second] = mockDataProducts;
            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts(first.id, []);
            mockDataProductInputPorts(second.id, []);
            mockDataProductOutputPorts(first.id);
            const secondRequested = vi.fn();
            server.use(
                http.get(`*/api/v2/data_products/${second.id}/output_ports`, () => {
                    secondRequested();
                    return new Promise<never>(() => undefined);
                }),
            );
            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1'] } },
                currentUser: mockUsers[0],
            });
            await selectDataProducts(user);
            await selectExistingDataProducts(user);
            await user.click(await screen.findByText(first.name));
            expect(await screen.findByText(/part of the selected Data Product/)).toBeInTheDocument();

            await user.click(screen.getByRole('combobox'));
            await user.click(await screen.findByText(second.name));

            await waitFor(() => expect(secondRequested).toHaveBeenCalled());
            await waitFor(() =>
                expect(screen.queryByText(/part of the selected Data Product/)).not.toBeInTheDocument(),
            );
        });
    });

    describe('Cart should support creating a new data product', () => {
        beforeEach(() => mockGetEnvironments());

        const createNewDataProduct = async (user: ReturnType<typeof userEvent.setup>) => {
            const existingChoice = await screen.findByText('Create a new Data Product');
            await user.click(existingChoice);
        };

        const fillRequiredDataProductFields = async (
            user: ReturnType<typeof userEvent.setup>,
            {
                name = 'My New Data Product',
                description = 'A detailed description of the data product.',
                hidden = false,
                justification = 'I need this data for my analysis.',
            } = {},
        ) => {
            const nameInput = await screen.findByRole('textbox', { name: /name/i });
            await user.type(nameInput, name);

            if (hidden) {
                await user.click(screen.getByText('Hidden'));
                await waitFor(() => {
                    expect(
                        screen.getByText(/Only use a hidden Data Product when it's really required/i),
                    ).toBeInTheDocument();
                });
            }

            await user.click(screen.getByRole('combobox', { name: /type/i }));
            await user.click(await screen.findByText('Reporting'));

            await user.click(screen.getByRole('combobox', { name: /status/i }));
            await user.click(await screen.findByText('Draft'));

            await user.type(screen.getByRole('textbox', { name: /description/i }), description);

            const justificationTextArea = await screen.findByPlaceholderText(
                'Explain why you need access to these Output Ports',
            );
            await user.type(justificationTextArea, justification);
        };

        it('Should succeed when filling in the form completely', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockUsersHttp(mockUsers);
            mockGetTags();
            mockGetResourceNamesConstraints();
            mockResourceNamesSanitize();
            mockResourceNamesValidate();
            mockGetDataProductTypes();
            mockDataProductLifecycles();
            mockGetDomains();

            const createdDataProductId = 'new-dp-id';
            const createHandler = vi.fn(() => HttpResponse.json({ id: createdDataProductId }));
            server.use(http.post('*/api/v2/data_products', createHandler));

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await createNewDataProduct(user);
            await fillRequiredDataProductFields(user);

            const submitButton = await screen.findByText('Create');
            await user.click(submitButton);

            await waitFor(() => {
                expect(createHandler).toHaveBeenCalled();
            });
        });

        it('lets the user type a namespace when the name has no usable characters', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            mockGetOutputPorts();
            mockUsersHttp(mockUsers);
            mockGetTags();
            mockGetResourceNamesConstraints();
            mockResourceNamesSanitize('');
            mockResourceNamesValidate();
            mockGetDataProductTypes();
            mockDataProductLifecycles();
            mockGetDomains();

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1'] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await createNewDataProduct(user);
            const namespace = () => document.querySelector('[data-cy="namespace"]');
            expect(namespace()).toBeDisabled();

            await user.type(await screen.findByRole('textbox', { name: /name/i }), '!!!');

            await waitFor(() => expect(namespace()).toBeEnabled());
        });

        it('keeps suggesting the namespace when the user starts typing after the form settled', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            mockGetOutputPorts();
            mockUsersHttp(mockUsers);
            mockGetTags();
            mockGetResourceNamesConstraints();
            mockResourceNamesSanitize(undefined, 300);
            mockResourceNamesValidate();
            mockGetDataProductTypes();
            mockDataProductLifecycles();
            mockGetDomains();

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1'] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await createNewDataProduct(user);
            const namespace = () => document.querySelector<HTMLInputElement>('[data-cy="namespace"]');

            await act(() => new Promise((resolve) => setTimeout(resolve, 700)));
            await user.type(await screen.findByRole('textbox', { name: /name/i }), 'sales');

            await waitFor(() => expect(namespace()?.value).toBe('sales'));
            expect(namespace()).toBeDisabled();
        });

        it('should warn before creating a hidden data product', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockUsersHttp(mockUsers);
            mockGetTags();
            mockGetResourceNamesConstraints();
            mockResourceNamesSanitize();
            mockResourceNamesValidate();
            mockGetDataProductTypes();
            mockDataProductLifecycles();
            mockGetDomains();

            const createHandler = vi.fn(() => HttpResponse.json({ id: 'new-hidden-dp-id' }));
            server.use(http.post('*/api/v2/data_products', createHandler));

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await createNewDataProduct(user);
            await fillRequiredDataProductFields(user, {
                name: 'My Hidden Data Product',
                description: 'Secret product details',
                hidden: true,
            });

            await user.click(screen.getByRole('button', { name: 'Create' }));
            await waitFor(() => {
                expect(screen.getAllByRole('button', { name: 'Create' }).length).toBeGreaterThan(1);
            });

            const confirmButtons = screen.getAllByRole('button', { name: 'Create' });
            await user.click(confirmButtons[confirmButtons.length - 1]);

            await waitFor(() => {
                expect(createHandler).toHaveBeenCalled();
            });
        });
    }, 20000);

    describe('Cart should support creating a new exploration', () => {
        it('Should succeed when filling in the form completely', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            // Mock the output ports search (cart items)
            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockUsersHttp(mockUsers);
            mockGetResourceNamesConstraints();
            mockResourceNamesSanitize();
            mockResourceNamesValidate();
            mockGetDomains();

            const createHandler = vi.fn(() => HttpResponse.json({ id: 'id-1' }));
            server.use(http.post('*/api/v2/explorations', createHandler));

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectExplorations(user);
            await createNewExploration(user);

            const nameInput = await screen.findByRole('textbox', { name: /name/i });
            await user.type(nameInput, 'My New exploration');

            const justificationTextArea = await screen.findByPlaceholderText(
                'Explain why you need access to these Output Ports',
            );
            await user.type(justificationTextArea, 'I need this data for my analysis.');

            const submitButton = await screen.findByRole('button', { name: 'Create' });
            await waitFor(() => expect(submitButton).not.toBeDisabled());
            await user.click(submitButton);

            // Assert the create and link APIs were called
            await waitFor(() => {
                expect(createHandler).toHaveBeenCalled();
            });
        }, 15000);

        it('Should show an error on duplicate namespace', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            // Mock the output ports search (cart items)
            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockUsersHttp(mockUsers);
            mockGetResourceNamesConstraints();
            mockResourceNamesSanitize();
            mockResourceNamesValidate(ResourceNameValidityType.Duplicate);
            mockGetDomains();

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectExplorations(user);
            await createNewExploration(user);

            const nameInput = await screen.findByRole('textbox', { name: /name/i });
            await user.type(nameInput, 'My New exploration');

            // Assert the validation error is shown
            await waitFor(() => {
                expect(screen.getByText('An Exploration with this name already exists')).toBeInTheDocument();
            });
        });
    });

    describe('Cart should reject an exploration name without usable characters', () => {
        it('shows an error and does not create the exploration', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            mockGetOutputPorts();
            mockUsersHttp(mockUsers);
            mockGetResourceNamesConstraints();
            mockResourceNamesSanitize('');
            mockResourceNamesValidate();
            mockGetDomains();

            const createHandler = vi.fn(() => HttpResponse.json({ id: 'id-1' }));
            server.use(http.post('*/api/v2/explorations', createHandler));

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1'] } },
                currentUser: mockUsers[0],
            });

            await selectExplorations(user);
            await createNewExploration(user);
            await user.type(await screen.findByRole('textbox', { name: /name/i }), '!!!');
            await user.type(
                await screen.findByPlaceholderText('Explain why you need access to these Output Ports'),
                'I need this data for my analysis.',
            );

            const submitButton = await screen.findByRole('button', { name: 'Create' });
            await waitFor(() => expect(submitButton).not.toBeDisabled());
            await user.click(submitButton);

            expect(
                await screen.findByText('The name of the Exploration must contain a letter or a digit'),
            ).toBeInTheDocument();
            expect(createHandler).not.toHaveBeenCalled();
        });
    });

    describe('Cart should support existing explorations', () => {
        it('should allow users to select an existing exploration', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            // Mock the output ports search (cart items)
            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockExplorationsHttp();
            mockExplorationInputPorts(mockExplorations[0].id, []);

            const submitHandler = vi.fn(() => HttpResponse.json({}));
            server.use(http.post(`*/api/v2/explorations/${mockExplorations[0].id}/input_ports`, submitHandler));

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectExplorations(user);
            await selectExistingExplorations(user);

            const selectExploration1 = await screen.findByText(mockExplorations[0].name);
            await user.click(selectExploration1);

            const justificationTextArea = await screen.findByPlaceholderText(
                'Explain why you need access to these Output Ports',
            );
            await waitFor(() => {
                expect(justificationTextArea).toHaveValue(mockExplorations[0].description);
            });

            // Assert that the pre-fill warning is shown
            expect(
                screen.getByText('Pre-filled from the Exploration description. Please review before submitting.'),
            ).toBeInTheDocument();

            // Assert that typing removes the warning
            await user.type(justificationTextArea, ' Extra info.');
            await waitFor(() => {
                expect(
                    screen.queryByText('Pre-filled from the Exploration description. Please review before submitting.'),
                ).toBeNull();
            });

            const submitButton = await screen.findByText('Submit access requests');
            await user.click(submitButton);

            // Assert the submit API was called
            await waitFor(() => {
                expect(submitHandler).toHaveBeenCalled();
            });
        });

        it('When selecting an existing data product with overlap in input ports and the cart it should show a warning', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            const cartOutputPortId = 'op-1';

            mockGetOutputPorts();
            mockExplorationsHttp();
            mockExplorationInputPorts(mockExplorations[0].id);

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectExplorations(user);
            await selectExistingExplorations(user);

            const selectExploration1 = await screen.findByText(mockExplorations[0].name);
            await user.click(selectExploration1);

            await waitFor(() => {
                expect(screen.getByText(/The selected Exploration already has access to/)).toBeInTheDocument();
            });
        });

        it('should clear stale overlap warnings when switching from existing to new exploration', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            const cartOutputPortId = 'op-1';

            mockGetDomains();
            mockGetOutputPorts();
            mockExplorationsHttp();
            mockExplorationInputPorts(mockExplorations[0].id);

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectExplorations(user);
            await selectExistingExplorations(user);

            const selectExploration1 = await screen.findByText(mockExplorations[0].name);
            await user.click(selectExploration1);

            await waitFor(() => {
                expect(screen.getByText(/The selected Exploration already has access to/)).toBeInTheDocument();
            });

            await createNewExploration(user);

            await waitFor(() => {
                expect(screen.queryByText(/The selected Exploration already has access to/)).toBeNull();
            });
        });
    });

    describe.each([
        {
            kind: 'Data Product',
            choice: 'I want to build Data Products',
            name: mockDataProducts[0].name,
            url: `*/api/v2/data_products/${mockDataProducts[0].id}/input_ports`,
        },
        {
            kind: 'Exploration',
            choice: 'I want to explore this data',
            name: mockExplorations[0].name,
            url: `*/api/v2/explorations/${mockExplorations[0].id}/input_ports`,
        },
    ])('Cart with Output Ports an existing $kind already has', ({ kind, choice, name, url }) => {
        const openCart = async (
            inputPort: { status: InputPortStatus; renewal_status?: RenewalStatus },
            validUntil?: string,
            decision = InputPortRequestDecision.Approved,
        ) => {
            const user = userEvent.setup();
            allowAllAuth();
            mockGetOutputPorts([
                { ...mockOutputPorts[0], id: 'op-1', name: 'Port 1', access_modes: mockAccessModes },
                { ...mockOutputPorts[0], id: 'op-2', name: 'Port 2', access_modes: [] },
            ]);
            mockDataProductsHttp();
            mockExplorationsHttp();
            mockDataProductOutputPorts(mockDataProducts[0].id, []);
            server.use(
                http.get(url, () =>
                    HttpResponse.json({
                        input_ports: [
                            {
                                output_port_id: 'op-1',
                                current_request: { decision, valid_until: validUntil },
                                ...inputPort,
                            },
                        ],
                    }),
                ),
            );
            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1', 'op-2'] } },
                currentUser: mockUsers[0],
            });
            await user.click(await screen.findByText(choice));
            await user.click(await screen.findByText(`Select an existing ${kind}`));
            await user.click(await screen.findByText(name));
            return { user };
        };
        const overlap = new RegExp(`The selected ${kind} already has access to`);
        const submitButton = () => screen.getByText('Submit access requests').closest('button');

        it.each([
            { status: InputPortStatus.Approved },
            { status: InputPortStatus.Pending },
            { status: InputPortStatus.Expired, renewal_status: RenewalStatus.Pending },
        ])('blocks submit until it is removed from the cart: $status $renewal_status', async (inputPort) => {
            const { user } = await openCart(inputPort);
            expect(await screen.findByText(overlap)).toBeInTheDocument();
            expect(submitButton()).toBeDisabled();

            await user.click(screen.getByText('Remove from cart'));

            await waitFor(() => expect(submitButton()).toBeEnabled());
            expect(screen.queryByText(overlap)).not.toBeInTheDocument();
            expect(screen.queryByText('Port 1')).not.toBeInTheDocument();
            expect(screen.getByText('Port 2')).toBeInTheDocument();
        });

        it.each([
            [InputPortStatus.Denied, undefined, InputPortRequestDecision.Denied],
            [InputPortStatus.Expired, '2000-01-01', InputPortRequestDecision.Approved],
            [InputPortStatus.Approved, '2000-01-01', InputPortRequestDecision.Approved],
            [InputPortStatus.Approved, undefined, InputPortRequestDecision.Denied],
            [InputPortStatus.Revoked, undefined, InputPortRequestDecision.Approved],
            [InputPortStatus.Cancelled, undefined, InputPortRequestDecision.Cancelled],
        ])(
            'allows requesting again an Output Port with %s access until %s, last %s',
            async (status, validUntil, decision) => {
                const { user } = await openCart({ status }, validUntil, decision);
                await waitFor(() => expect(submitButton()).toBeDisabled());

                await user.click(await screen.findByText('Port 1'));
                await user.click(await screen.findByText('Select access mode'));
                await user.click(await screen.findByText('Read Only'));

                await waitFor(() => expect(submitButton()).toBeEnabled());
                expect(screen.queryByText(overlap)).not.toBeInTheDocument();
            },
        );
    });

    describe('Cart should persist selection choices across navigation', () => {
        it('should restore the exploration and existing/new selection when navigating away and back', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            const cartOutputPortId = 'op-1';
            mockGetOutputPorts();
            mockExplorationsHttp();
            mockExplorationInputPorts(mockExplorations[0].id, []);

            const cartWithRoutes = (
                <Routes>
                    <Route
                        path="/cart"
                        element={
                            <>
                                <Cart />
                                <Link to="/other">Go away</Link>
                            </>
                        }
                    />
                    <Route path="/other" element={<Link to="/cart">Back to cart</Link>} />
                </Routes>
            );

            renderWithProviders(cartWithRoutes, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: [cartOutputPortId] } },
                currentUser: mockUsers[0],
            });

            await selectExplorations(user);
            await selectExistingExplorations(user);

            // Navigate away and back
            await user.click(screen.getByText('Go away'));
            await screen.findByText('Back to cart');
            await user.click(screen.getByText('Back to cart'));

            await waitFor(() => {
                expect(screen.getByText('Select an existing Exploration')).toBeInTheDocument();
                expect(screen.getByText('I want to explore this data')).toBeInTheDocument();
            });
        });
    });
    describe('Cart should hide the access mode dropdown for output ports without access modes', () => {
        it('should not show the access mode dropdown when the output port has no access modes', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[0].id, []);
            mockDataProductOutputPorts(mockDataProducts[0].id, []);

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1'] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await user.click(await screen.findByText('op1'));

            await screen.findByText('Owner');
            expect(screen.queryByText('Access mode')).not.toBeInTheDocument();
        });
    });
    describe('Cart should only offer the access modes of the output port', () => {
        it('should not offer access modes the output port does not define', async () => {
            const user = userEvent.setup();
            allowAllAuth();

            mockAccessModesHttp([
                ...mockAccessModes,
                {
                    id: '3',
                    name: 'Admin',
                    description: 'Admin access to data',
                    technical_asset_types: ['S3TechnicalAssetConfiguration'],
                    default_for_technical_asset_types: [],
                    in_use_technical_asset_types: [],
                },
            ]);
            mockGetOutputPorts([
                {
                    ...mockOutputPorts[0],
                    access_modes: mockAccessModes.map(({ id, name, description }) => ({ id, name, description })),
                },
            ]);
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[0].id, []);
            mockDataProductOutputPorts(mockDataProducts[0].id, []);

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1'] } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await user.click(await screen.findByText('op1'));
            await user.click(await screen.findByText('Select access mode'));

            await screen.findByText('Read Write');
            expect(screen.queryByText('Admin')).not.toBeInTheDocument();
        });

        it.each([
            { scenario: 'some access modes', initialModes: mockAccessModes.slice(0, 1) },
            { scenario: 'no access modes', initialModes: [] },
        ])(
            'should keep an access mode added after the cart was last opened with $scenario',
            async ({ initialModes }) => {
                const user = userEvent.setup();
                allowAllAuth();
                const [readOnly, readWrite] = mockAccessModes;
                mockGetOutputPorts([{ ...mockOutputPorts[0], access_modes: initialModes }]);
                renderWithProviders(
                    <Routes>
                        <Route
                            path="/cart"
                            element={
                                <>
                                    <Link to="/marketplace">Go to marketplace</Link>
                                    <Cart />
                                </>
                            }
                        />
                        <Route path="/marketplace" element={<PickAccessMode accessModeId={readWrite.id} />} />
                    </Routes>,
                    {
                        routerProps: { initialEntries: ['/cart'] },
                        preloadedState: { cart: { DatasetIds: ['op-1'], accessModeId: readOnly.id } },
                        currentUser: mockUsers[0],
                    },
                );
                await screen.findByText('op1');

                await user.click(screen.getByText('Go to marketplace'));
                mockGetOutputPorts([{ ...mockOutputPorts[0], access_modes: [readOnly, readWrite] }]);
                await user.click(await screen.findByText('Pick access mode'));

                await user.click(await screen.findByText('op1'));
                await screen.findByText('Read Write');
            },
        );

        it('should block submission while the output ports are being refreshed', async () => {
            const user = userEvent.setup();
            allowAllAuth();
            const outputPorts = [{ ...mockOutputPorts[0], access_modes: mockAccessModes }];
            mockGetOutputPorts(outputPorts);
            mockDataProductsHttp();
            renderWithProviders(
                <Routes>
                    <Route
                        path="/cart"
                        element={
                            <>
                                <Link to="/marketplace">Go to marketplace</Link>
                                <Cart />
                            </>
                        }
                    />
                    <Route path="/marketplace" element={<Link to="/cart">Back to cart</Link>} />
                </Routes>,
                {
                    routerProps: { initialEntries: ['/cart'] },
                    preloadedState: { cart: { DatasetIds: ['op-1'], accessModeId: mockAccessModes[0].id } },
                    currentUser: mockUsers[0],
                },
            );
            await selectDataProducts(user);
            await user.click(await screen.findByText('Select an existing Data Product'));
            const submitButton = () => screen.getByText('Submit access requests').closest('button');
            await waitFor(() => expect(submitButton()).toBeEnabled());

            let finishRefresh: () => void = () => undefined;
            const refresh = new Promise<void>((resolve) => {
                finishRefresh = resolve;
            });
            server.use(
                http.get('*/api/v2/output_ports', async () => {
                    await refresh;
                    return HttpResponse.json({ output_ports: outputPorts });
                }),
            );
            await user.click(screen.getByText('Go to marketplace'));
            await user.click(await screen.findByText('Back to cart'));

            await screen.findByText('Submit access requests');
            expect(submitButton()).toBeDisabled();
            finishRefresh();
            await waitFor(() => expect(submitButton()).toBeEnabled());
        });

        it.each([
            {
                scenario:
                    'block submission until a replacement is selected for an access mode the output port does not define',
                saved: '3',
                initialText: 'Select access mode',
                replacement: 'Read Only',
                submitted: '1',
            },
            {
                scenario: 'not submit a saved access mode when the output port has no access modes left',
                saved: '2',
                modes: [],
                initialText: 'Owner',
                replacement: undefined,
                submitted: undefined,
            },
            {
                scenario: 'keep a saved access mode the output port defines',
                saved: '2',
                initialText: 'Read Write',
                replacement: undefined,
                submitted: '2',
            },
        ])('should $scenario', async ({ saved, modes = mockAccessModes, initialText, replacement, submitted }) => {
            const user = userEvent.setup();
            allowAllAuth();

            mockAccessModesHttp([...mockAccessModes, { ...mockAccessModes[0], id: '3', name: 'Admin' }]);
            mockGetOutputPorts([
                {
                    ...mockOutputPorts[0],
                    access_modes: modes.map(({ id, name, description }) => ({
                        id,
                        name,
                        description,
                    })),
                },
            ]);
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[0].id, []);
            mockDataProductOutputPorts(mockDataProducts[0].id, []);
            const submitHandler = vi.fn();
            server.use(
                http.post(`*/api/v2/data_products/${mockDataProducts[0].id}/input_ports`, async ({ request }) => {
                    submitHandler(await request.json());
                    return HttpResponse.json({});
                }),
            );

            renderWithProviders(<Cart />, {
                routerProps: { initialEntries: ['/cart'] },
                preloadedState: { cart: { DatasetIds: ['op-1'], accessModeId: saved } },
                currentUser: mockUsers[0],
            });

            await selectDataProducts(user);
            await user.click(await screen.findByText('op1'));
            await screen.findByText(initialText);

            await user.click(await screen.findByText('Select an existing Data Product'));
            await user.click(await screen.findByText(mockDataProducts[0].name));
            await user.type(
                await screen.findByPlaceholderText('Explain why you need access to these Output Ports'),
                'I need this data for my analysis.',
            );
            if (replacement) {
                expect(screen.getByText('Submit access requests').closest('button')).toBeDisabled();
                await user.click(await screen.findByText('Select access mode'));
                await user.click(await screen.findByText(replacement));
            }
            await user.click(await screen.findByText('Submit access requests'));

            await waitFor(() => expect(submitHandler).toHaveBeenCalled());
            expect(submitHandler.mock.calls[0][0].output_ports).toEqual([
                { output_port_id: 'op-1', ...(submitted && { access_mode_id: submitted }) },
            ]);
        });
    });

    describe('Shop for new data from Input Ports preselects the consumer in Cart', () => {
        it('preselects the Data Product when shopping from its Input Ports tab', async () => {
            const user = userEvent.setup();
            allowAllAuth();
            mockExpiringSoonThreshold();
            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[1].id, []);
            mockDataProductOutputPorts(mockDataProducts[1].id, []);

            const submitHandler = vi.fn(() => HttpResponse.json({}));
            server.use(http.post(`*/api/v2/data_products/${mockDataProducts[1].id}/input_ports`, submitHandler));

            renderWithProviders(
                <Routes>
                    <Route path="/dp" element={<DataProductInputPorts dataProductId={mockDataProducts[1].id} />} />
                    <Route path={ApplicationPaths.Marketplace} element={<MarketplaceStub outputPortId="op-1" />} />
                    <Route path={ApplicationPaths.MarketplaceCart} element={<Cart />} />
                </Routes>,
                {
                    routerProps: { initialEntries: ['/dp'] },
                    currentUser: mockUsers[0],
                },
            );

            const shopButton = await screen.findByText('Shop for new data');
            await waitFor(() => expect(shopButton.closest('button')).toBeEnabled());
            await user.click(shopButton);

            await user.click(await screen.findByText('Add and go to cart'));

            expect(await screen.findByTitle(mockDataProducts[1].name)).toBeInTheDocument();
            expect(screen.queryByText(mockDataProducts[0].name)).not.toBeInTheDocument();

            const justificationTextArea = await screen.findByPlaceholderText(
                'Explain why you need access to these Output Ports',
            );
            await user.type(justificationTextArea, 'Need this Output Port for Customer Insights.');
            await user.click(screen.getByText('Submit access requests'));

            await waitFor(() => {
                expect(submitHandler).toHaveBeenCalled();
            });
        });

        it('replaces a previously saved Data Product and justification when shopping from another Data Product', async () => {
            const user = userEvent.setup();
            allowAllAuth();
            mockExpiringSoonThreshold();
            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts(mockDataProducts[1].id, []);
            mockDataProductOutputPorts(mockDataProducts[1].id, []);
            localStorage.setItem(
                'cart-existing-data-product-form',
                JSON.stringify({ dataProductId: mockDataProducts[0].id, justification: 'Stale justification' }),
            );

            renderWithProviders(
                <Routes>
                    <Route path="/dp" element={<DataProductInputPorts dataProductId={mockDataProducts[1].id} />} />
                    <Route path={ApplicationPaths.Marketplace} element={<MarketplaceStub outputPortId="op-1" />} />
                    <Route path={ApplicationPaths.MarketplaceCart} element={<Cart />} />
                </Routes>,
                {
                    routerProps: { initialEntries: ['/dp'] },
                    currentUser: mockUsers[0],
                },
            );

            const shopButton = await screen.findByText('Shop for new data');
            await waitFor(() => expect(shopButton.closest('button')).toBeEnabled());
            await user.click(shopButton);

            await user.click(await screen.findByText('Add and go to cart'));

            expect(await screen.findByTitle(mockDataProducts[1].name)).toBeInTheDocument();
            expect(screen.queryByText(mockDataProducts[0].name)).not.toBeInTheDocument();
            expect(screen.getByPlaceholderText('Explain why you need access to these Output Ports')).toHaveValue('');
        });

        it('preselects the Exploration when shopping from its Input Ports tab', async () => {
            const user = userEvent.setup();
            allowAllAuth();
            mockExpiringSoonThreshold();
            mockGetOutputPorts();
            mockExplorationsHttp();
            mockExplorationInputPorts(mockExplorations[1].id, []);
            server.use(
                http.get(`*/api/v2/explorations/${mockExplorations[1].id}`, () =>
                    HttpResponse.json({ ...mockExplorations[1], owner: mockUsers[0] }),
                ),
            );

            const submitHandler = vi.fn(() => HttpResponse.json({}));
            server.use(http.post(`*/api/v2/explorations/${mockExplorations[1].id}/input_ports`, submitHandler));

            renderWithProviders(
                <Routes>
                    <Route path="/exp" element={<ExplorationInputPorts explorationId={mockExplorations[1].id} />} />
                    <Route path={ApplicationPaths.Marketplace} element={<MarketplaceStub outputPortId="op-1" />} />
                    <Route path={ApplicationPaths.MarketplaceCart} element={<Cart />} />
                </Routes>,
                {
                    routerProps: { initialEntries: ['/exp'] },
                    currentUser: mockUsers[0],
                },
            );

            const shopButton = await screen.findByText('Shop for new data');
            await waitFor(() => expect(shopButton.closest('button')).toBeEnabled());
            await user.click(shopButton);

            await user.click(await screen.findByText('Add and go to cart'));

            expect(await screen.findByTitle(mockExplorations[1].name)).toBeInTheDocument();
            await waitFor(() => {
                expect(screen.getByPlaceholderText('Explain why you need access to these Output Ports')).toHaveValue(
                    mockExplorations[1].description,
                );
            });

            await user.click(screen.getByText('Submit access requests'));

            await waitFor(() => {
                expect(submitHandler).toHaveBeenCalled();
            });
        });

        it('leaves cart choices unset when shopping from an empty Data Product ID', async () => {
            const user = userEvent.setup();
            allowAllAuth();
            mockExpiringSoonThreshold();
            mockGetOutputPorts();
            mockDataProductsHttp();
            mockDataProductInputPorts('', []);

            renderWithProviders(
                <Routes>
                    <Route path="/dp" element={<DataProductInputPorts dataProductId="" />} />
                    <Route path={ApplicationPaths.Marketplace} element={<MarketplaceStub outputPortId="op-1" />} />
                    <Route path={ApplicationPaths.MarketplaceCart} element={<Cart />} />
                </Routes>,
                {
                    routerProps: { initialEntries: ['/dp'] },
                    currentUser: mockUsers[0],
                },
            );

            const shopButton = await screen.findByText('Shop for new data');
            expect(shopButton.closest('button')).toBeDisabled();
            expect(localStorage.getItem('CartExplorationChoices')).toBeNull();
            expect(localStorage.getItem('cart-existing-data-product-form')).toBeNull();

            await user.click(shopButton);
            expect(screen.queryByText('Add and go to cart')).not.toBeInTheDocument();
        });
    });
});
