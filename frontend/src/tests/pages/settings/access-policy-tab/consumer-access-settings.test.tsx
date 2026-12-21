import { HttpResponse, http } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ConsumerAccessSettings from '@/pages/settings/components/settings-tabs/access-policy-tab/consumer-access-settings.tsx';
import { AllowedConsumers } from '@/store/api/services/generated/configurationAllowedConsumersApi.ts';
import { mockGetPlugins } from '@/tests/mocks/plugins.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const ENDPOINT = '*/api/v2/configuration/allowed_consumers';

describe('ConsumerAccessSettings', () => {
    beforeEach(() => {
        mockGetPlugins();
    });

    const OPTION = { selector: '.ant-select-item-option-content' };

    it('offers all four choices', async () => {
        const user = userEvent.setup();
        renderWithProviders(<ConsumerAccessSettings />);

        await user.click(await screen.findByLabelText('S3 allowsConsumers with'));

        expect(await screen.findByText('All', OPTION)).toBeInTheDocument();
        expect(screen.getByText('None', OPTION)).toBeInTheDocument();
        expect(screen.getByText('Users and groups', OPTION)).toBeInTheDocument();
        expect(screen.getByText('Data Products and Explorations', OPTION)).toBeInTheDocument();
    });

    it('offers a retry when the Technical Asset types fail to load', async () => {
        server.use(http.get('*/api/v2/plugins', () => HttpResponse.json({}, { status: 500 })));
        renderWithProviders(<ConsumerAccessSettings />);

        expect(await screen.findByText("Couldn't load Technical Asset types")).toBeInTheDocument();
        expect(screen.getByText('Try again')).toBeInTheDocument();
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
        renderWithProviders(<ConsumerAccessSettings />);

        await user.click(await screen.findByLabelText('S3 allowsConsumers with'));
        await user.click(await screen.findByText('Users and groups', OPTION));

        await waitFor(() =>
            expect(update).toHaveBeenCalledExactlyOnceWith('S3TechnicalAssetConfiguration', {
                allowed_consumers: AllowedConsumers.Identities,
            }),
        );
        expect(await screen.findByText('Allowed Consumers saved')).toBeInTheDocument();
    });

    it('shows the consumers a setting would cut off', async () => {
        const user = userEvent.setup();
        const detail = 'This would cut off current consumers: Marketing';
        server.use(http.put(`${ENDPOINT}/:technicalAssetType`, () => HttpResponse.json({ detail }, { status: 409 })));
        renderWithProviders(<ConsumerAccessSettings />);

        await user.click(await screen.findByLabelText('S3 allowsConsumers with'));
        await user.click(await screen.findByText('None', OPTION));

        expect(await screen.findByText(detail)).toBeInTheDocument();
    });
});
