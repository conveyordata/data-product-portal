import { ReactFlowProvider } from '@xyflow/react';
import { describe, expect, it, vi } from 'vitest';
import { Sidebar, type SidebarFilters } from '@/components/global-explorer/sidebar/sidebar.tsx';
import { DataProductIconKey } from '@/store/api/services/generated/configurationDataProductTypesApi.ts';
import { mockGetDataProductTypes } from '@/tests/mocks/configurationDataProductTypes.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const filters: SidebarFilters = {
    explorationsEnabled: false,
    outputPortsEnabled: false,
    domainsEnabled: true,
    dataProductTypeIds: [],
};

function renderSidebar(sidebarFilters: SidebarFilters, onFilterChange = vi.fn()) {
    mockGetDataProductTypes([
        {
            id: 'type-1',
            name: 'Reporting',
            description: '',
            icon_key: DataProductIconKey.Reporting,
            data_product_count: 1,
        },
        {
            id: 'type-2',
            name: 'Source aligned',
            description: '',
            icon_key: DataProductIconKey.Default,
            data_product_count: 1,
        },
    ]);
    renderWithProviders(
        <ReactFlowProvider>
            <Sidebar
                nodes={[]}
                sidebarFilters={sidebarFilters}
                onFilterChange={onFilterChange}
                nodeId={null}
                nodeClick={vi.fn()}
            />
        </ReactFlowProvider>,
    );
    return onFilterChange;
}

describe('Explorer sidebar Data Product Type filter', () => {
    it('lets the user select several types', async () => {
        const onFilterChange = renderSidebar(filters);
        const user = userEvent.setup();

        await user.click(screen.getByLabelText('Filter by Data Product Type'));
        await user.click(await screen.findByText('Reporting'));

        await waitFor(() =>
            expect(onFilterChange).toHaveBeenCalledWith({ ...filters, dataProductTypeIds: ['type-1'] }),
        );
    });

    it('shows the selected types and can clear them', async () => {
        const onFilterChange = renderSidebar({ ...filters, dataProductTypeIds: ['type-1', 'type-2'] });
        const user = userEvent.setup();

        expect(await screen.findByText('Reporting')).toBeInTheDocument();
        expect(screen.getByText('Source aligned')).toBeInTheDocument();

        const clear = document.querySelector('.ant-select-clear');
        expect(clear).not.toBeNull();
        await user.click(clear as Element);
        expect(onFilterChange).toHaveBeenCalledWith({ ...filters, dataProductTypeIds: [] });
    });
});
