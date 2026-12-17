import { HttpResponse, http } from 'msw';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';
import { TechnicalAssetForm } from '@/pages/technical-asset-edit/technical-asset-form/technical-asset-form.component.tsx';
import { UIElementType } from '@/store/api/services/generated/pluginsApi.ts';
import { mockEnvironments } from '@/tests/mocks/configurationEnvironments.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

function setupHandlers(
    calls: Array<{ endpoint: string; body: unknown }>,
    options: { editable?: boolean; configStatus?: number } = {},
) {
    const editable = options.editable ?? true;
    const configStatus = options.configStatus ?? 200;

    server.use(
        http.get('*/api/v2/data_products/dp-1/technical_assets/ta-1', () =>
            HttpResponse.json({
                id: 'ta-1',
                name: 'Orders schema',
                namespace: 'orders',
                description: 'Orders data',
                status: 'active',
                technical_mapping: 'default',
                owner_id: 'dp-1',
                owner: {
                    id: 'dp-1',
                    name: 'Sales',
                    namespace: 'sales',
                    description: 'Sales',
                    status: 'active',
                    tags: [],
                    usage: null,
                    domain: { id: 'dom-1', name: 'Commerce', namespace: 'commerce', description: '' },
                    type: { id: 'type-1', name: 'Source', description: '', icon_key: 'default' },
                    lifecycle: { id: 'lc-1', name: 'Prod', value: 1, color: '#000', is_default: true },
                    data_product_settings: [],
                    environments: [],
                },
                tags: [],
                access_modes: [],
                environments: mockEnvironments.slice(0, 1).map((environment) => ({
                    environment_id: environment.id,
                    environment,
                    creation_date: '',
                })),
                environment_values: {},
                configuration: {
                    name: 'EditablePlugin',
                    path: '/raw/orders',
                    feature_enabled: false,
                    feature_note: '',
                },
                platform_id: 'plat-1',
                service_id: 'svc-1',
                technical_info: [],
                result_string: '/raw/orders',
                output_port_links: [],
            }),
        ),
        http.get('*/api/v2/data_products/dp-1', () =>
            HttpResponse.json({
                id: 'dp-1',
                name: 'Sales',
                namespace: 'sales',
                description: 'Sales',
                status: 'active',
                tags: [],
                environments: [],
            }),
        ),
        http.get('*/api/v2/configuration/tags', () => HttpResponse.json({ tags: [] })),
        http.get('*/api/v2/resource_names/constraints', () => HttpResponse.json({ max_length: 63 })),
        http.get('*/api/v2/authz/access/*', () => HttpResponse.json({ allowed: true })),
        http.get('*/api/v2/plugins', () =>
            HttpResponse.json({
                plugins: [
                    {
                        plugin: 'EditablePlugin',
                        namespace_max_length: 63,
                        ui_metadata: [
                            {
                                name: 'path',
                                label: 'Path',
                                type: UIElementType.String,
                                required: true,
                                editable: false,
                            },
                            {
                                name: 'feature_enabled',
                                label: 'Feature enabled',
                                type: UIElementType.Checkbox,
                                required: false,
                                editable,
                            },
                            {
                                name: 'feature_note',
                                label: 'Feature note',
                                type: UIElementType.String,
                                required: false,
                                editable,
                                depends_on: [{ field_name: 'feature_enabled', value: true }],
                            },
                        ],
                        environment_ui_metadata: [],
                    },
                ],
            }),
        ),
        http.post('*/api/v2/data_products/dp-1/technical_assets/ta-1/configuration/validate', () =>
            HttpResponse.json(null),
        ),
        http.put('*/api/v2/data_products/dp-1/technical_assets/ta-1/configuration', async ({ request }) => {
            const body = await request.json();
            calls.push({ endpoint: 'configuration', body });
            if (configStatus === 400) {
                return HttpResponse.json(
                    {
                        detail: [
                            {
                                environment_id: null,
                                field: 'feature_note',
                                message: 'Invalid note',
                            },
                        ],
                    },
                    { status: 400 },
                );
            }
            return HttpResponse.json({ id: 'ta-1' });
        }),
        http.put('*/api/v2/data_products/dp-1/technical_assets/ta-1', async ({ request }) => {
            const body = await request.json();
            calls.push({ endpoint: 'metadata', body });
            return HttpResponse.json({ id: 'ta-1' });
        }),
    );
}

describe('TechnicalAssetForm (edit)', () => {
    it('hides the Configuration section when the plugin has no editable fields', async () => {
        setupHandlers([], { editable: false });
        renderWithProviders(
            <MemoryRouter>
                <TechnicalAssetForm mode="edit" dataProductId="dp-1" technicalAssetId="ta-1" />
            </MemoryRouter>,
        );

        expect(await screen.findByLabelText('Name')).toHaveValue('Orders schema');
        expect(screen.queryByText('Configuration')).not.toBeInTheDocument();
    });

    it('saves configuration before metadata and skips metadata request when metadata did not change', async () => {
        const calls: Array<{ endpoint: string; body: unknown }> = [];
        setupHandlers(calls);
        renderWithProviders(
            <MemoryRouter>
                <TechnicalAssetForm mode="edit" dataProductId="dp-1" technicalAssetId="ta-1" />
            </MemoryRouter>,
        );

        const pathInput = await screen.findByLabelText('Path');
        expect(pathInput).toBeDisabled();

        await userEvent.click(screen.getByLabelText('Feature enabled'));
        await userEvent.type(await screen.findByLabelText('Feature note'), 'updated');
        await userEvent.click(screen.getByText('Save'));
        await userEvent.click(await screen.findByText('Save Changes'));

        await waitFor(() =>
            expect(calls).toEqual([
                {
                    endpoint: 'configuration',
                    body: { configuration: { feature_enabled: true, feature_note: 'updated' } },
                },
            ]),
        );
    });

    it('stops before updating metadata when configuration save fails with 400', async () => {
        const calls: Array<{ endpoint: string; body: unknown }> = [];
        setupHandlers(calls, { configStatus: 400 });
        renderWithProviders(
            <MemoryRouter>
                <TechnicalAssetForm mode="edit" dataProductId="dp-1" technicalAssetId="ta-1" />
            </MemoryRouter>,
        );

        const nameInput = await screen.findByLabelText('Name');
        await waitFor(() => expect(nameInput).toBeEnabled());
        await userEvent.clear(nameInput);
        await userEvent.type(nameInput, 'Renamed');
        await userEvent.click(screen.getByLabelText('Feature enabled'));
        await userEvent.type(await screen.findByLabelText('Feature note'), 'bad');

        await userEvent.click(screen.getByText('Save'));
        await userEvent.click(await screen.findByText('Save Changes'));

        expect(await screen.findByText('Invalid note')).toBeInTheDocument();
        expect(calls.map((c) => c.endpoint)).toEqual(['configuration']);
    });
});
