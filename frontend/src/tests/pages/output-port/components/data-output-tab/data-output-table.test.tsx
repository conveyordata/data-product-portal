import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { DataOutputTable } from '@/pages/output-port/components/dataset-tabs/data-output-tab/components/data-output-table/data-output-table.component.tsx';
import type { TechnicalAssetLink } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { mockGetPlugins } from '@/tests/mocks/plugins.ts';
import { server } from '@/tests/mocks/server.ts';
import { act, renderWithProviders, screen, waitFor } from '@/tests/test-utils.tsx';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';

const link = {
    id: 'link-1',
    output_port_id: 'op-1',
    technical_asset_id: 'ta-1',
    technical_asset: {
        id: 'ta-1',
        name: 'Orders asset',
        description: 'Orders technical asset',
        owner_id: 'dp-1',
        configuration: { name: 'S3TechnicalAssetConfiguration' },
    },
} as TechnicalAssetLink;

const query = { isFetching: false, isUninitialized: false, isError: false, currentData: {}, refetch: () => undefined };

describe('DataOutputTable', () => {
    it.each([
        [AuthorizationAction.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS, 'dp-1', true],
        [AuthorizationAction.OUTPUT_PORT__REVOKE_TECHNICAL_ASSET_LINK, 'op-1', false],
    ])('shows Revoke Access when %s is allowed on %s: %s', async (allowedAction, allowedResource, visible) => {
        mockGetPlugins();
        let answered = false;
        server.use(
            http.get('*/api/v2/authz/access/:action', ({ params, request }) => {
                answered = true;
                return HttpResponse.json({
                    allowed:
                        params.action === String(allowedAction) &&
                        new URL(request.url).searchParams.get('resource') === allowedResource,
                });
            }),
        );

        renderWithProviders(
            <DataOutputTable dataProductId="dp-1" datasetId="op-1" dataOutputs={[link]} query={query} />,
            { routerProps: { initialEntries: ['/'] } },
        );

        expect(await screen.findByText('Orders asset')).toBeInTheDocument();
        if (visible) {
            expect(await screen.findByText('Revoke Access')).toBeInTheDocument();
        } else {
            await waitFor(() => expect(answered).toBe(true));
            await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
            expect(screen.queryByText('Revoke Access')).not.toBeInTheDocument();
        }
    });
});
