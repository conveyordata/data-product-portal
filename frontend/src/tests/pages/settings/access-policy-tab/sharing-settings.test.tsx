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

    const OPTION = { selector: '.ant-select-item-option-content' };

    it('offers only the non-identity choices while identity consumption is off', async () => {
        const user = userEvent.setup();
        mockIdentityConsumptionEnabled(false);
        renderWithProviders(<SharingSettings />);

        await user.click(await screen.findByLabelText('Who may consume S3'));

        expect(await screen.findByText('None', OPTION)).toBeInTheDocument();
        expect(screen.getByText('Only Data Products and Explorations', OPTION)).toBeInTheDocument();
        expect(screen.queryByText('Only identities', OPTION)).not.toBeInTheDocument();
        expect(screen.queryByText('All', OPTION)).not.toBeInTheDocument();
    });

    it('offers all four choices while identity consumption is on', async () => {
        const user = userEvent.setup();
        mockIdentityConsumptionEnabled(true);
        renderWithProviders(<SharingSettings />);

        await user.click(await screen.findByLabelText('Who may consume S3'));

        expect(await screen.findByText('Only identities', OPTION)).toBeInTheDocument();
        expect(screen.getByText('All', OPTION)).toBeInTheDocument();
        expect(screen.getByText('None', OPTION)).toBeInTheDocument();
        expect(screen.getByText('Only Data Products and Explorations', OPTION)).toBeInTheDocument();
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

        await user.click(await screen.findByLabelText('Who may consume S3'));
        await user.click(await screen.findByText('None', OPTION));

        await waitFor(() =>
            expect(update).toHaveBeenCalledExactlyOnceWith('S3TechnicalAssetConfiguration', {
                sharing: TechnicalAssetSharing.None,
            }),
        );
    });
});
