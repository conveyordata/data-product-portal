import { HttpResponse, http } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import SharingSettings from '@/pages/settings/components/settings-tabs/access-policy-tab/sharing-settings.tsx';
import { TechnicalAssetSharing } from '@/store/api/services/generated/configurationTechnicalAssetSharingApi.ts';
import { mockGetPlugins } from '@/tests/mocks/plugins.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const ENDPOINT = '*/api/v2/configuration/technical_asset_sharing';

function mockIdentityConsumptionEnabled(enabled: boolean) {
    server.use(http.get(`${ENDPOINT}/identity_consumption_enabled`, () => HttpResponse.json({ enabled })));
}

describe('SharingSettings', () => {
    beforeEach(() => {
        mockGetPlugins();
    });

    it('offers only the non-identity choices while identity consumption is off', async () => {
        mockIdentityConsumptionEnabled(false);
        renderWithProviders(<SharingSettings />);

        expect(await screen.findByText('S3')).toBeInTheDocument();
        expect(screen.getAllByText('Not shareable')).toHaveLength(2);
        expect(screen.getAllByText('Only Data Products and Explorations')).toHaveLength(2);
        expect(screen.queryByText('Only identities')).not.toBeInTheDocument();
        expect(screen.queryByText('All')).not.toBeInTheDocument();
    });

    it('offers the identity choices while identity consumption is on', async () => {
        mockIdentityConsumptionEnabled(true);
        renderWithProviders(<SharingSettings />);

        expect(await screen.findAllByText('Only identities')).toHaveLength(2);
        expect(screen.getAllByText('All')).toHaveLength(2);
    });

    it('saves the choice for that Technical Asset type', async () => {
        const user = userEvent.setup();
        mockIdentityConsumptionEnabled(false);
        const update = vi.fn();
        server.use(
            http.put(`${ENDPOINT}/:technicalAssetType`, async ({ request, params }) => {
                const body = await request.json();
                update(params.technicalAssetType, body);
                return HttpResponse.json({ technical_asset_type: params.technicalAssetType, ...Object(body) });
            }),
        );
        renderWithProviders(<SharingSettings />);

        await screen.findByText('S3');
        await user.click(screen.getAllByText('Not shareable')[0]);

        await waitFor(() =>
            expect(update).toHaveBeenCalledExactlyOnceWith('S3TechnicalAssetConfiguration', {
                sharing: TechnicalAssetSharing.None,
            }),
        );
    });
});
