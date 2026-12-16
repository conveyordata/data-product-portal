import { HttpResponse, http } from 'msw';
import { Route, Routes, useLocation } from 'react-router';
import { describe, expect, it } from 'vitest';
import { DataProductsTab } from '@/pages/product-studio/components/data-products-tab/data-products-tab.component.tsx';
import { allowAllAuth } from '@/tests/mocks/auth.ts';
import { mock_domains, mockGetDomains } from '@/tests/mocks/configurationDomains.ts';
import { mockDataProducts, mockDataProductsHttp } from '@/tests/mocks/dataProducts.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { renderWithProviders, screen, userEvent, waitFor, within } from '@/tests/test-utils.tsx';

const currentUser = mockUsers[0];

function Location() {
    const location = useLocation();
    return <div>{location.pathname + location.search}</div>;
}

function setupMocks(dataProducts = mockDataProducts) {
    allowAllAuth();
    mockDataProductsHttp(dataProducts);
    mockGetDomains();
    server.use(
        http.get('*/api/v2/data_products/:id/computational_governance', () =>
            HttpResponse.json({ assessment: null, stale: false, last_failure_at: null, interrupted: false }),
        ),
    );
}

describe('DataProductsTab', () => {
    it('shows loading state while fetching', () => {
        allowAllAuth();
        server.use(
            http.get('*/api/v2/data_products', () => {
                return new Promise(() => {
                    //Never resolve promise
                });
            }),
        );
        const { container } = renderWithProviders(<DataProductsTab />, {
            routerProps: { initialEntries: ['/studio'] },
            currentUser,
        });

        expect(container.querySelector('.ant-spin')).toBeInTheDocument();
    });

    it('displays data products in the table', async () => {
        setupMocks(mockDataProducts);
        renderWithProviders(<DataProductsTab />, {
            routerProps: { initialEntries: ['/studio'] },
            currentUser,
        });

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
        });
        expect(screen.getByText('Customer Insights')).toBeInTheDocument();
    });

    it('shows each Data Product score and opens its scorecard instead of the row default', async () => {
        setupMocks();
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', ({ params }) =>
                HttpResponse.json({
                    assessment: {
                        score: params.id === 'dp-1' ? 25 : 80,
                        evaluated_at: '2026-12-15T12:00:00Z',
                        assessment_revision: 1,
                        checks: [],
                    },
                    stale: false,
                    interrupted: false,
                    last_failure_at: null,
                }),
            ),
        );
        renderWithProviders(
            <Routes>
                <Route path="/studio" element={<DataProductsTab />} />
                <Route path="/studio/:id" element={<Location />} />
            </Routes>,
            { routerProps: { initialEntries: ['/studio'] }, currentUser },
        );

        const firstRow = (await screen.findByText('Sales Analytics')).closest('tr') as HTMLElement;
        const secondRow = screen.getByText('Customer Insights').closest('tr') as HTMLElement;
        expect(await within(firstRow).findByText('25.0%')).toBeInTheDocument();
        expect(await within(secondRow).findByText('80.0%')).toBeInTheDocument();
        await userEvent.click(within(secondRow).getByText('80.0%'));
        expect(await screen.findByText('/studio/dp-2?tab=scorecard')).toBeInTheDocument();
    });

    it('shows the "yet" empty state for an empty default "My Data Products" view', async () => {
        setupMocks([]);
        renderWithProviders(<DataProductsTab />, {
            routerProps: { initialEntries: ['/studio'] },
            currentUser,
        });

        await waitFor(() => {
            expect(screen.getByText('No Data Products yet')).toBeInTheDocument();
        });
    });

    it('filters data products by search term', async () => {
        setupMocks(mockDataProducts);
        const user = userEvent.setup();
        renderWithProviders(<DataProductsTab />, {
            routerProps: { initialEntries: ['/studio'] },
            currentUser,
        });

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
            expect(screen.getByText('Customer Insights')).toBeInTheDocument();
        });

        const searchInput = screen.getByPlaceholderText('Search Data Products by name');
        await user.type(searchInput, 'Customer');

        await waitFor(() => {
            expect(screen.queryByText('Sales Analytics')).not.toBeInTheDocument();
            expect(screen.getByText('Customer Insights')).toBeInTheDocument();
        });
    });

    it('shows no results when search matches nothing', async () => {
        setupMocks(mockDataProducts);
        const user = userEvent.setup();
        renderWithProviders(<DataProductsTab />, {
            routerProps: { initialEntries: ['/studio'] },
            currentUser,
        });

        await waitFor(() => {
            expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
        });

        const searchInput = screen.getByPlaceholderText('Search Data Products by name');
        await user.type(searchInput, 'nonexistent');

        await waitFor(() => {
            expect(screen.queryByText('Sales Analytics')).not.toBeInTheDocument();
        });
        expect(screen.queryByText('Customer Insights')).not.toBeInTheDocument();
    });

    describe('Create Data Product button', () => {
        it('enables the button when user may create in a Domain', async () => {
            setupMocks(mockDataProducts); // Also gives access on all products
            renderWithProviders(<DataProductsTab />, {
                routerProps: { initialEntries: ['/studio'] },
                currentUser,
            });

            await waitFor(() => {
                expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
            });

            await waitFor(() => {
                expect(screen.getByText('Create Data Product').closest('button')).toBeEnabled();
            });
        });

        it('disables the button and explains why when user may create in no Domain', async () => {
            const user = userEvent.setup();
            setupMocks(mockDataProducts);
            mockGetDomains(mock_domains, []);
            renderWithProviders(<DataProductsTab />, {
                routerProps: { initialEntries: ['/studio'] },
                currentUser,
            });

            await waitFor(() => {
                expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
            });

            const label = screen.getByText('Create Data Product');
            expect(label.closest('button')).toBeDisabled();
            await user.hover(label);
            expect(
                await screen.findByText(
                    "You can't create Data Products in any Domain. Ask the Owner of a Domain for access.",
                ),
            ).toBeInTheDocument();
        });

        it('explains that no Domains exist yet', async () => {
            const user = userEvent.setup();
            setupMocks(mockDataProducts);
            mockGetDomains([]);
            renderWithProviders(<DataProductsTab />, {
                routerProps: { initialEntries: ['/studio'] },
                currentUser,
            });

            await waitFor(() => {
                expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
            });

            await user.hover(screen.getByText('Create Data Product'));
            expect(
                await screen.findByText('There are no Domains yet. An admin can create one in Settings.'),
            ).toBeInTheDocument();
        });

        it('explains that the Domains could not be loaded', async () => {
            const user = userEvent.setup();
            setupMocks(mockDataProducts);
            server.use(
                http.get('*/api/v2/configuration/domains', () =>
                    HttpResponse.json({ detail: 'Internal Server Error' }, { status: 500 }),
                ),
            );
            renderWithProviders(<DataProductsTab />, {
                routerProps: { initialEntries: ['/studio'] },
                currentUser,
            });

            await waitFor(() => {
                expect(screen.getByText('Sales Analytics')).toBeInTheDocument();
            });

            const reason = 'The Domains could not be loaded. Reload the page to try again.';
            await waitFor(() => {
                expect(screen.getByText('Create Data Product').closest('[aria-description]')).toHaveAttribute(
                    'aria-description',
                    reason,
                );
            });
            await user.hover(screen.getByText('Create Data Product'));
            expect(await screen.findByText(reason)).toBeInTheDocument();
        });
    });
});
