import { Form } from 'antd';
import { describe, expect, it } from 'vitest';
import { TechnicalAssetConfigurationForm } from '@/components/data-products/technical-asset-form/technical-asset-configuration-form.component.tsx';
import { TechnicalMapping } from '@/store/api/services/generated/dataProductsTechnicalAssetsApi.ts';
import { UIElementType, type UiElementMetadata } from '@/store/api/services/generated/pluginsApi.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';
import type { TechnicalAssetsCreateForm } from '@/types/technical-asset';

function TestForm({ field, mapping }: { field: Partial<UiElementMetadata>; mapping: TechnicalMapping }) {
    const [form] = Form.useForm<TechnicalAssetsCreateForm>();
    return (
        <Form form={form}>
            <TechnicalAssetConfigurationForm
                form={form}
                namespace="sales"
                technical_mapping={mapping}
                configurationType="TestConfiguration"
                uiMetadataGroups={[
                    { name: 'schema', label: 'Schema', type: UIElementType.String, required: false, ...field },
                ]}
                resultLabel="Result"
                resultTooltip="Result"
            />
        </Form>
    );
}

describe('TechnicalAssetConfigurationForm disabled fields', () => {
    it('disables a field the plugin marks as disabled', () => {
        renderWithProviders(<TestForm field={{ disabled: true }} mapping={TechnicalMapping.Custom} />);
        expect(screen.getByLabelText('Schema')).toBeDisabled();
    });

    it('disables a checkbox the plugin marks as disabled', () => {
        renderWithProviders(
            <TestForm field={{ type: UIElementType.Checkbox, disabled: true }} mapping={TechnicalMapping.Custom} />,
        );
        expect(screen.getByLabelText('Schema')).toBeDisabled();
    });

    it('disables a field that takes the namespace, and fills it in', async () => {
        renderWithProviders(
            <TestForm field={{ use_namespace_when_not_source_aligned: true }} mapping={TechnicalMapping.Default} />,
        );
        expect(screen.getByLabelText('Schema')).toBeDisabled();
        expect(await screen.findByDisplayValue('sales')).toBeInTheDocument();
    });

    it('keeps that field editable with a custom mapping', () => {
        renderWithProviders(
            <TestForm field={{ use_namespace_when_not_source_aligned: true }} mapping={TechnicalMapping.Custom} />,
        );
        expect(screen.getByLabelText('Schema')).toBeEnabled();
    });
});
