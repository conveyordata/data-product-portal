import { HttpResponse, http } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { TechnicalAssetLinkModal } from '@/components/output-ports/output-port-card/technical-asset-link-modal.component.tsx';
import type { GetTechnicalAssetsResponseItem } from '@/store/api/services/generated/dataProductsTechnicalAssetsApi.ts';
import { mockGetPlugins } from '@/tests/mocks/plugins.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

const asset = (id: string, name: string) =>
    ({
        id,
        name,
        namespace: id,
        result_string: `s3://bucket/${id}`,
        configuration: { name: 'S3TechnicalAssetConfiguration' },
    }) as unknown as GetTechnicalAssetsResponseItem;

describe('TechnicalAssetLinkModal', () => {
    it('keeps only the refused Technical Assets selected when some links fail', async () => {
        const user = userEvent.setup();
        const detail = 'This would cut off current consumers: Marketing';
        const onClose = vi.fn();
        mockGetPlugins();
        server.use(
            http.get('*/api/v2/data_products/:dataProductId/technical_assets', () =>
                HttpResponse.json({ technical_assets: [asset('ta-ok', 'Orders'), asset('ta-refused', 'Customers')] }),
            ),
            http.post(
                '*/api/v2/data_products/:dataProductId/output_ports/:outputPortId/technical_assets/add',
                async ({ request }) => {
                    const { technical_asset_id } = (await request.json()) as { technical_asset_id: string };
                    return technical_asset_id === 'ta-refused'
                        ? HttpResponse.json({ detail }, { status: 409 })
                        : HttpResponse.json({ id: 'link-1' });
                },
            ),
            http.post(
                '*/api/v2/data_products/:dataProductId/output_ports/:outputPortId/technical_assets/approve_link_request',
                () => HttpResponse.json(null),
            ),
        );

        renderWithProviders(
            <TechnicalAssetLinkModal
                onClose={onClose}
                dataProductId="dp-1"
                datasetId="op-1"
                datasetName="Sales"
                existingLinks={[]}
            />,
        );

        for (const name of ['Orders', 'Customers']) {
            const item = (await screen.findByText(name)).closest('.ant-list-item') as HTMLElement;
            await user.click(item.querySelector('input[type="checkbox"]') as HTMLElement);
        }
        await user.click(screen.getByText('Link 2 assets'));

        expect(await screen.findByText(detail)).toBeInTheDocument();
        expect(await screen.findByText('Link 1 assets')).toBeInTheDocument();
        expect(onClose).not.toHaveBeenCalled();
    });

    it('names the cut off consumers when another link fails first', async () => {
        const user = userEvent.setup();
        const detail = 'This would cut off current consumers: Marketing';
        mockGetPlugins();
        server.use(
            http.get('*/api/v2/data_products/:dataProductId/technical_assets', () =>
                HttpResponse.json({
                    technical_assets: [asset('ta-broken', 'Orders'), asset('ta-refused', 'Customers')],
                }),
            ),
            http.post(
                '*/api/v2/data_products/:dataProductId/output_ports/:outputPortId/technical_assets/add',
                async ({ request }) => {
                    const { technical_asset_id } = (await request.json()) as { technical_asset_id: string };
                    return technical_asset_id === 'ta-refused'
                        ? HttpResponse.json({ detail }, { status: 409 })
                        : HttpResponse.json({ detail: 'Internal error' }, { status: 500 });
                },
            ),
        );

        renderWithProviders(
            <TechnicalAssetLinkModal
                onClose={vi.fn()}
                dataProductId="dp-1"
                datasetId="op-1"
                datasetName="Sales"
                existingLinks={[]}
            />,
        );

        for (const name of ['Orders', 'Customers']) {
            const item = (await screen.findByText(name)).closest('.ant-list-item') as HTMLElement;
            await user.click(item.querySelector('input[type="checkbox"]') as HTMLElement);
        }
        await user.click(screen.getByText('Link 2 assets'));

        expect(await screen.findByText(detail)).toBeInTheDocument();
    });
});
