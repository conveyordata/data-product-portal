import { delay, HttpResponse, http } from 'msw';
import { Link, Route, Routes } from 'react-router';
import { describe, expect, it, vi } from 'vitest';
import { DataProduct } from '@/pages/data-product/data-product.page.tsx';
import { allowAllAuth } from '@/tests/mocks/auth.ts';
import { mockEnvironments } from '@/tests/mocks/configurationEnvironments.ts';
import { mockDataProductDetailCalls, mockDataProducts } from '@/tests/mocks/dataProducts.ts';
import { mockGetOutputPorts, mockOutputPorts } from '@/tests/mocks/outputPorts.ts';
import { mockGetPlatformTiles } from '@/tests/mocks/plugins.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUserPendingActions } from '@/tests/mocks/userPendingActions.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { fireEvent, renderWithProviders, screen, userEvent, waitFor, within } from '@/tests/test-utils.tsx';
import { DecisionStatus } from '@/types/roles';

const savedScopeProduct = {
    ...mockDataProducts[0],
    about: '',
    environments: [
        { environment_id: 'env-tst', environment: mockEnvironments[2], creation_date: '2026-10-12T10:00:00' },
    ],
};

function mockUserCalls() {
    mockUserPendingActions([]);
    server.use(
        http.get('*/api/v2/users/current', () => {
            return HttpResponse.json(mockUsers[0]);
        }),
        http.get('*/api/v2/users', () => {
            return HttpResponse.json({ users: mockUsers });
        }),
    );
}

function setupDefaultMocks() {
    allowAllAuth();
    mockDataProductDetailCalls();
    mockUserCalls();
    server.use(
        http.get('*/api/v2/data_products/:id/computational_governance', () =>
            HttpResponse.json({ assessment: null, stale: false, last_failure_at: null, interrupted: false }),
        ),
        http.get('*/api/v2/configuration/environments', () => {
            return HttpResponse.json({ environment_configs: [] });
        }),
    );
}

function renderDataProductPage(dataProductId = 'dp-1') {
    return renderWithProviders(
        <>
            <Link to="/studio/dp-2">Next</Link>
            <Routes>
                <Route path="/studio/:dataProductId" element={<DataProduct />} />
            </Routes>
        </>,
        {
            routerProps: {
                initialEntries: [`/studio/${dataProductId}`],
            },
            currentUser: mockUsers[0],
        },
    );
}

function mockOutputPortsOfTwoDataProducts(first: string[], second: string[]) {
    const ports = (ids: string[]) => ids.map((id) => ({ ...mockOutputPorts[0], id, name: id }));
    mockDataProductDetailCalls({ ...mockDataProducts[1], about: '' });
    mockGetOutputPorts(ports([...first, ...second]));
    server.use(
        http.get('*/api/v2/data_products/dp-1/output_ports', () => HttpResponse.json({ output_ports: ports(first) })),
        http.get('*/api/v2/data_products/dp-2/output_ports', async () => {
            await delay(200);
            return HttpResponse.json({ output_ports: ports(second) });
        }),
    );
}

async function enabledCartButton() {
    await waitFor(() => expect(screen.getByText('Add to cart').closest('button')).toBeEnabled());
    return screen.getByText('Add to cart');
}

describe('DataProduct Page', () => {
    it('does not offer the Output Ports of the previous Data Product', async () => {
        localStorage.clear();
        setupDefaultMocks();
        mockOutputPortsOfTwoDataProducts(['op-1'], ['op-2']);
        renderDataProductPage();
        await enabledCartButton();

        fireEvent.click(screen.getByText('Next'));
        await screen.findAllByText('Customer Insights');
        expect(screen.getByText('Add to cart').closest('button')).toBeDisabled();

        fireEvent.click(await enabledCartButton());
        expect(JSON.parse(localStorage.getItem('CartOutputPortIds') ?? '[]')).toEqual([{ outputPortId: 'op-2' }]);
    });

    it('closes the selection dialog when going to another Data Product', async () => {
        setupDefaultMocks();
        mockOutputPortsOfTwoDataProducts(['op-1', 'op-2'], ['op-3', 'op-4']);
        renderDataProductPage();
        fireEvent.click(await enabledCartButton());
        await screen.findByLabelText('op-1');

        fireEvent.click(screen.getByText('Next'));
        await screen.findAllByText('Customer Insights');
        await enabledCartButton();

        expect(screen.queryByLabelText('op-1')).not.toBeInTheDocument();
        expect(screen.queryByLabelText('op-3')).not.toBeInTheDocument();
    });

    it('shows the persisted environment scope', async () => {
        setupDefaultMocks();
        mockDataProductDetailCalls(savedScopeProduct);
        renderDataProductPage();
        expect(await screen.findByText('Environments')).toBeInTheDocument();
        expect(screen.getByText('Test')).toBeInTheDocument();
    });

    it('offers only declared environments in integration menus without fetching defaults', async () => {
        const user = userEvent.setup();
        setupDefaultMocks();
        mockDataProductDetailCalls(savedScopeProduct);
        mockGetPlatformTiles();
        const fetchDefaults = vi.fn(() => HttpResponse.json({ environments: mockEnvironments }));
        const fetchDomain = vi.fn(() => HttpResponse.json({ id: 'domain-1', name: 'Finance', description: 'Finance' }));
        server.use(
            http.get('*/api/v2/configuration/environments', fetchDefaults),
            http.get('*/api/v2/configuration/domains/:id', fetchDomain),
        );
        renderDataProductPage();
        const tile = (await screen.findByText('AWS')).parentElement as HTMLElement;
        const radio = within(tile).getByRole('radio');
        await waitFor(() => expect(radio).toBeEnabled());
        await user.hover(radio.closest('label') as HTMLElement);
        const menu = await screen.findByRole('menu');
        expect(within(menu).getByText('Test')).toBeInTheDocument();
        expect(within(menu).queryByText('Development')).not.toBeInTheDocument();
        expect(within(menu).queryByText('Production')).not.toBeInTheDocument();
        expect(fetchDefaults).not.toHaveBeenCalled();
        expect(fetchDomain).not.toHaveBeenCalled();
    });

    it('shows loading spinner while fetching', () => {
        setupDefaultMocks();
        server.use(
            http.get('*/api/v2/data_products/:id', () => {
                return new Promise(() => {
                    //do not resolve promise
                });
            }),
        );
        const { container } = renderDataProductPage();

        expect(container.querySelector('.ant-spin-spinning')).toBeInTheDocument();
    });

    it('renders the data product information', async () => {
        setupDefaultMocks();
        renderDataProductPage();

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
        });
        expect(screen.getByText('Analytics data product for sales team')).toBeInTheDocument();
        expect(screen.getByText('Draft')).toBeInTheDocument();
        expect(screen.getByText('Sales-domain')).toBeInTheDocument();
        expect(screen.getByText('Reporting')).toBeInTheDocument();
        expect(screen.getByText('analytics-tag')).toBeInTheDocument();
    });

    it('hides the governance score when governance is disabled in the config', async () => {
        vi.stubGlobal('config', { ...config, GOVERNANCE_ENABLED: false });
        setupDefaultMocks();
        renderDataProductPage();

        expect(await screen.findByText('About')).toBeInTheDocument();
        expect(screen.queryByText('Not assessed')).not.toBeInTheDocument();
        expect(screen.queryByText('Governance score')).not.toBeInTheDocument();
        vi.unstubAllGlobals();
    });

    it('opens the governance scorecard', async () => {
        setupDefaultMocks();
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', () =>
                HttpResponse.json({ assessment: null, stale: false, last_failure_at: null, interrupted: false }),
            ),
        );
        renderDataProductPage();

        await userEvent.click(await screen.findByText('Not assessed'));
        expect(await screen.findByText('No assessment yet')).toBeInTheDocument();
    });

    it('shows edit button when user has edit access', async () => {
        setupDefaultMocks();
        const { container } = renderDataProductPage();

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
        });

        expect(container.querySelector('[aria-label="edit"]')).toBeInTheDocument();
    });

    it('does not show join team button when user already has access to product', async () => {
        setupDefaultMocks();
        server.use(
            http.get('*/api/v2/authz/role_assignments/data_product', () => {
                return HttpResponse.json({
                    role_assignments: [{ identity: { id: '1' }, decision: DecisionStatus.Approved }],
                });
            }),
        );
        const { container } = renderDataProductPage();

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
        });

        expect(within(container).queryByText('Join Team')).not.toBeInTheDocument();
    });

    it('shows join team button when user does not have access to product', async () => {
        setupDefaultMocks();
        const { container } = renderDataProductPage();

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
        });

        await waitFor(() => {
            expect(within(container).getByText('Join Team')).toBeInTheDocument();
        });
    });

    it('hides edit button when user lacks edit access', async () => {
        mockDataProductDetailCalls();
        mockUserCalls();
        server.use(
            http.get('*/api/v2/authz/roles/:scope', () => {
                return HttpResponse.json({ roles: [] });
            }),
            http.get('*/api/v2/authz/role_assignments/data_product', () => {
                return HttpResponse.json({ role_assignments: [] });
            }),
            http.get('*/api/v2/authz/access/:action', () => {
                return HttpResponse.json({ allowed: false });
            }),
            http.get('*/api/v2/configuration/environments', () => {
                return HttpResponse.json({ environment_configs: [] });
            }),
        );
        const { container } = renderDataProductPage();

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
        });

        expect(container.querySelector('[aria-label="edit"]')).not.toBeInTheDocument();
    });
});
