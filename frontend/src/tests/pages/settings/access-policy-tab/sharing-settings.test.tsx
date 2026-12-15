import { HttpResponse, http } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import SharingSettings from '@/pages/settings/components/settings-tabs/access-policy-tab/sharing-settings.tsx';
import { TechnicalAssetSharing } from '@/store/api/services/generated/configurationTechnicalAssetSharingApi.ts';
import { mockGetPlugins } from '@/tests/mocks/plugins.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const ENDPOINT = '*/api/v2/configuration/technical_asset_sharing';

describe('SharingSettings', () => {
    beforeEach(() => {
        mockGetPlugins();
    });

    const OPTION = { selector: '.ant-select-item-option-content' };

    it('offers None and Data Products and Explorations', async () => {
        const user = userEvent.setup();
        renderWithProviders(<SharingSettings />);

        await user.click(await screen.findByLabelText('S3 shareable with'));

        expect(await screen.findByText('None', OPTION)).toBeInTheDocument();
        expect(screen.getByText('Data Products and Explorations', OPTION)).toBeInTheDocument();
        expect(screen.queryByText('Identities', OPTION)).not.toBeInTheDocument();
        expect(screen.queryByText('All', OPTION)).not.toBeInTheDocument();
    });

    it('offers a retry when the Technical Asset types fail to load', async () => {
        server.use(http.get('*/api/v2/plugins', () => HttpResponse.json({}, { status: 500 })));
        renderWithProviders(<SharingSettings />);

        expect(await screen.findByText("Couldn't load Technical Asset types")).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
    });

    it('saves the choice for that Technical Asset type', async () => {
        const user = userEvent.setup();
        const update = vi.fn();
        server.use(
            http.put(`${ENDPOINT}/:technicalAssetType`, async ({ request, params }) => {
                const body = await request.json();
                update(params.technicalAssetType, body);
                return HttpResponse.json({ technical_asset_type: params.technicalAssetType, ...Object(body) });
            }),
        );
        renderWithProviders(<SharingSettings />);

        await user.click(await screen.findByLabelText('S3 shareable with'));
        await user.click(await screen.findByText('None', OPTION));

        await waitFor(() =>
            expect(update).toHaveBeenCalledExactlyOnceWith('S3TechnicalAssetConfiguration', {
                sharing: TechnicalAssetSharing.None,
            }),
        );
        expect(await screen.findByText('Sharing setting saved')).toBeInTheDocument();
    });
});
