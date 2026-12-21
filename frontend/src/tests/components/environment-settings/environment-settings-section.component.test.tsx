import { HttpResponse, http } from 'msw';
import type { ComponentProps } from 'react';
import { describe, expect, it } from 'vitest';
import { EnvironmentSettingsSection } from '@/components/environment-settings/environment-settings-section.component.tsx';
import { UIElementType } from '@/store/api/services/generated/pluginsApi.ts';
import { mockEnvironments } from '@/tests/mocks/configurationEnvironments.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const sizeField = {
    name: 'size',
    label: 'Size',
    type: UIElementType.Select,
    required: true,
    select: {
        options: [
            { label: 'small', value: 'small' },
            { label: 'large', value: 'large' },
        ],
    },
};

const technicalAsset: ComponentProps<typeof EnvironmentSettingsSection>['technicalAsset'] = {
    id: 'ta-1',
    configuration: { name: 'PostgreSQLTechnicalAssetConfiguration' },
    environments: mockEnvironments.slice(0, 2).map((environment) => ({
        environment_id: environment.id,
        environment,
        creation_date: '',
    })),
    environment_values: { 'env-dev': { size: 'small' }, 'env-prd': { size: 'small' } },
};

function mockPlugins(requests: unknown[] = []) {
    server.use(
        http.get('*/api/v2/plugins', () =>
            HttpResponse.json({
                plugins: [
                    {
                        plugin: 'PostgreSQLTechnicalAssetConfiguration',
                        ui_metadata: [],
                        environment_ui_metadata: [
                            { environment_id: 'env-dev', ui_metadata: [sizeField] },
                            { environment_id: 'env-prd', ui_metadata: [sizeField] },
                        ],
                    },
                ],
            }),
        ),
        http.put('*/technical_assets/ta-1/configuration', async ({ request }) => {
            requests.push(await request.json());
            return HttpResponse.json({ id: 'ta-1' });
        }),
        http.post('*/technical_assets/ta-1/configuration/validate', () => HttpResponse.json(null)),
    );
}

describe('EnvironmentSettingsSection', () => {
    it('keeps Save disabled until something changes, then saves after confirming', async () => {
        const requests: unknown[] = [];
        mockPlugins(requests);
        renderWithProviders(
            <EnvironmentSettingsSection dataProductId="dp-1" technicalAsset={technicalAsset} canEdit />,
        );

        const save = await screen.findByRole('button', { name: 'Save' });
        expect(save).toBeDisabled();

        await userEvent.click(screen.getByLabelText('Size env-prd'));
        await userEvent.click(await screen.findByTitle('large'));
        expect(screen.getByText('Was small')).toBeInTheDocument();

        await userEvent.click(save);
        await userEvent.click(await screen.findByRole('button', { name: 'Save Changes' }));

        await waitFor(() =>
            expect(requests).toEqual([
                { environment_values: { 'env-dev': { size: 'small' }, 'env-prd': { size: 'large' } } },
            ]),
        );
    });

    it('shows backend errors on the cell', async () => {
        mockPlugins();
        server.use(
            http.put('*/technical_assets/ta-1/configuration', () =>
                HttpResponse.json(
                    { detail: [{ environment_id: 'env-prd', field: 'size', message: 'Large is not allowed' }] },
                    { status: 400 },
                ),
            ),
        );
        renderWithProviders(
            <EnvironmentSettingsSection dataProductId="dp-1" technicalAsset={technicalAsset} canEdit />,
        );

        await userEvent.click(await screen.findByLabelText('Size env-prd'));
        await userEvent.click(await screen.findByTitle('large'));
        await userEvent.click(screen.getByRole('button', { name: 'Save' }));
        await userEvent.click(await screen.findByRole('button', { name: 'Save Changes' }));

        expect(await screen.findByText('Large is not allowed')).toBeInTheDocument();
    });

    it('validates a change without saving it', async () => {
        const saves: unknown[] = [];
        mockPlugins(saves);
        server.use(
            http.post('*/technical_assets/ta-1/configuration/validate', () =>
                HttpResponse.json(
                    { detail: [{ environment_id: 'env-prd', field: 'size', message: 'Large is not allowed' }] },
                    { status: 400 },
                ),
            ),
        );
        renderWithProviders(
            <EnvironmentSettingsSection dataProductId="dp-1" technicalAsset={technicalAsset} canEdit />,
        );

        await userEvent.click(await screen.findByLabelText('Size env-prd'));
        await userEvent.click(await screen.findByTitle('large'));

        expect(await screen.findByText('Large is not allowed', {}, { timeout: 2000 })).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
        expect(saves).toEqual([]);
    });

    it('checks before opening the confirmation when Save is clicked right after a change', async () => {
        mockPlugins();
        server.use(
            http.post('*/technical_assets/ta-1/configuration/validate', () =>
                HttpResponse.json(
                    { detail: [{ environment_id: 'env-prd', field: 'size', message: 'Large is not allowed' }] },
                    { status: 400 },
                ),
            ),
        );
        renderWithProviders(
            <EnvironmentSettingsSection dataProductId="dp-1" technicalAsset={technicalAsset} canEdit />,
        );

        await userEvent.click(await screen.findByLabelText('Size env-prd'));
        await userEvent.click(await screen.findByTitle('large'));
        await userEvent.click(screen.getByRole('button', { name: 'Save' }));

        expect(await screen.findByText('Large is not allowed')).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: 'Save Changes' })).not.toBeInTheDocument();
    });

    it('is read-only without update permission', async () => {
        mockPlugins();
        renderWithProviders(
            <EnvironmentSettingsSection dataProductId="dp-1" technicalAsset={technicalAsset} canEdit={false} />,
        );

        await screen.findByText('Each Environment keeps its own value.');
        expect(screen.queryByRole('button', { name: 'Save' })).not.toBeInTheDocument();
    });

    it('shows an empty state when the plugin has no per-environment fields', async () => {
        mockPlugins();
        renderWithProviders(
            <EnvironmentSettingsSection
                dataProductId="dp-1"
                technicalAsset={{
                    ...technicalAsset,
                    configuration: { ...technicalAsset.configuration, name: 'Other' },
                }}
                canEdit
            />,
        );

        expect(await screen.findByText('No Settings')).toBeInTheDocument();
    });

    it('renders shared editable fields with disabled immutable fields, depends_on, hidden omission, and saves partial configuration', async () => {
        const requests: unknown[] = [];
        server.use(
            http.get('*/api/v2/plugins', () =>
                HttpResponse.json({
                    plugins: [
                        {
                            plugin: 'EditablePlugin',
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
                                    editable: true,
                                },
                                {
                                    name: 'feature_note',
                                    label: 'Feature note',
                                    type: UIElementType.String,
                                    required: true,
                                    editable: true,
                                    depends_on: [{ field_name: 'feature_enabled', value: true }],
                                },
                                {
                                    name: 'hidden_token',
                                    label: 'Hidden token',
                                    type: UIElementType.String,
                                    required: false,
                                    editable: false,
                                    hidden: true,
                                },
                            ],
                            environment_ui_metadata: [],
                        },
                    ],
                }),
            ),
            http.post('*/technical_assets/ta-2/configuration/validate', () => HttpResponse.json(null)),
            http.put('*/technical_assets/ta-2/configuration', async ({ request }) => {
                requests.push(await request.json());
                return HttpResponse.json({ id: 'ta-2' });
            }),
        );

        renderWithProviders(
            <EnvironmentSettingsSection
                dataProductId="dp-1"
                technicalAsset={{
                    ...technicalAsset,
                    id: 'ta-2',
                    configuration: {
                        name: 'EditablePlugin',
                        path: '/raw/orders',
                        feature_enabled: false,
                        feature_note: '',
                        hidden_token: 'secret',
                    },
                    environment_values: {},
                }}
                canEdit
            />,
        );

        const pathInput = await screen.findByLabelText('Path');
        expect(pathInput).toBeDisabled();
        expect(screen.queryByLabelText('Hidden token')).not.toBeInTheDocument();
        expect(screen.queryByLabelText('Feature note')).not.toBeInTheDocument();

        await userEvent.click(screen.getByLabelText('Feature enabled'));
        const noteInput = await screen.findByLabelText('Feature note');
        await userEvent.type(noteInput, 'enabled note');

        await userEvent.click(screen.getByText('Save'));
        expect(await screen.findByTestId('changes-shared')).toBeInTheDocument();
        expect(screen.queryByText('No changes. This Environment is not reprovisioned.')).not.toBeInTheDocument();
        await userEvent.click(screen.getByText('Save Changes'));

        await waitFor(() =>
            expect(requests).toEqual([{ configuration: { feature_enabled: true, feature_note: 'enabled note' } }]),
        );
    });

    it('shows inline 400 validation errors for shared fields and saves combined shared and environment changes in one request', async () => {
        const requests: unknown[] = [];
        server.use(
            http.get('*/api/v2/plugins', () =>
                HttpResponse.json({
                    plugins: [
                        {
                            plugin: 'CombinedPlugin',
                            ui_metadata: [
                                {
                                    name: 'max_requests',
                                    label: 'Max requests',
                                    type: UIElementType.String,
                                    required: false,
                                    editable: true,
                                },
                            ],
                            environment_ui_metadata: [
                                { environment_id: 'env-dev', ui_metadata: [sizeField] },
                                { environment_id: 'env-prd', ui_metadata: [sizeField] },
                            ],
                        },
                    ],
                }),
            ),
            http.post('*/technical_assets/ta-3/configuration/validate', async ({ request }) => {
                const body = (await request.json()) as { configuration?: { max_requests?: string } };
                if (body.configuration?.max_requests === '0') {
                    return HttpResponse.json(
                        {
                            detail: [
                                {
                                    environment_id: null,
                                    field: 'max_requests',
                                    message: 'Must be at least 1',
                                },
                            ],
                        },
                        { status: 400 },
                    );
                }
                return HttpResponse.json(null);
            }),
            http.put('*/technical_assets/ta-3/configuration', async ({ request }) => {
                requests.push(await request.json());
                return HttpResponse.json({ id: 'ta-3' });
            }),
        );

        renderWithProviders(
            <EnvironmentSettingsSection
                dataProductId="dp-1"
                technicalAsset={{
                    ...technicalAsset,
                    id: 'ta-3',
                    configuration: { name: 'CombinedPlugin', max_requests: '60' },
                }}
                canEdit
            />,
        );

        const maxInput = await screen.findByLabelText('Max requests');
        await userEvent.clear(maxInput);
        await userEvent.type(maxInput, '0');
        await userEvent.click(screen.getByText('Save'));

        expect(await screen.findByText('Must be at least 1')).toBeInTheDocument();

        await userEvent.clear(maxInput);
        await userEvent.type(maxInput, '120');
        await userEvent.click(screen.getByLabelText('Size env-prd'));
        await userEvent.click(await screen.findByTitle('large'));

        await userEvent.click(screen.getByText('Save'));
        expect(await screen.findByTestId('changes-shared')).toBeInTheDocument();
        expect(screen.getByText('No per-Environment changes.')).toBeInTheDocument();
        await userEvent.click(screen.getByText('Save Changes'));

        await waitFor(() =>
            expect(requests).toEqual([
                {
                    configuration: { max_requests: '120' },
                    environment_values: { 'env-dev': { size: 'small' }, 'env-prd': { size: 'large' } },
                },
            ]),
        );
    });

    it('keeps Save enabled on non-validation server errors for environment-only plugins', async () => {
        mockPlugins();
        server.use(
            http.post('*/technical_assets/ta-1/configuration/validate', () =>
                HttpResponse.json({ detail: 'Something went wrong' }, { status: 500 }),
            ),
            http.put('*/technical_assets/ta-1/configuration', () =>
                HttpResponse.json({ detail: 'Something went wrong' }, { status: 500 }),
            ),
        );
        renderWithProviders(
            <EnvironmentSettingsSection dataProductId="dp-1" technicalAsset={technicalAsset} canEdit />,
        );

        await userEvent.click(await screen.findByLabelText('Size env-prd'));
        await userEvent.click(await screen.findByTitle('large'));

        await userEvent.click(screen.getByText('Save'));
        await userEvent.click(await screen.findByText('Save Changes'));

        await waitFor(() => expect(screen.getByText('Save').closest('button')).not.toBeDisabled());
    });

    it('handles numeric shared fields without false dirty state and sends null when cleared', async () => {
        const requests: unknown[] = [];
        server.use(
            http.get('*/api/v2/plugins', () =>
                HttpResponse.json({
                    plugins: [
                        {
                            plugin: 'NumericPlugin',
                            ui_metadata: [
                                {
                                    name: 'max_requests',
                                    label: 'Max requests',
                                    type: UIElementType.String,
                                    required: false,
                                    editable: true,
                                },
                            ],
                            environment_ui_metadata: [],
                        },
                    ],
                }),
            ),
            http.post('*/technical_assets/ta-4/configuration/validate', () => HttpResponse.json(null)),
            http.put('*/technical_assets/ta-4/configuration', async ({ request }) => {
                requests.push(await request.json());
                return HttpResponse.json({ id: 'ta-4' });
            }),
        );

        renderWithProviders(
            <EnvironmentSettingsSection
                dataProductId="dp-1"
                technicalAsset={{
                    ...technicalAsset,
                    id: 'ta-4',
                    configuration: { name: 'NumericPlugin', max_requests: 60 },
                    environment_values: {},
                }}
                canEdit
            />,
        );

        const maxInput = await screen.findByLabelText('Max requests');
        const saveButton = screen.getByText('Save').closest('button');
        expect(saveButton).toBeDisabled();

        await userEvent.clear(maxInput);
        await userEvent.type(maxInput, '61');
        expect(saveButton).not.toBeDisabled();

        await userEvent.clear(maxInput);
        await userEvent.type(maxInput, '60');
        expect(saveButton).toBeDisabled();

        await userEvent.clear(maxInput);
        await userEvent.click(screen.getByText('Save'));
        await userEvent.click(await screen.findByText('Save Changes'));

        await waitFor(() => expect(requests).toEqual([{ configuration: { max_requests: null } }]));
    });
});
