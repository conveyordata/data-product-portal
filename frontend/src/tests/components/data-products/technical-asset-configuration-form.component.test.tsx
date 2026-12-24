import { Form } from 'antd';
import { describe, expect, it } from 'vitest';
import { TechnicalAssetConfigurationForm } from '@/components/data-products/technical-asset-form/technical-asset-configuration-form.component.tsx';
import { TechnicalMapping } from '@/store/api/services/generated/dataProductsTechnicalAssetsApi.ts';
import { UIElementType, type UiElementMetadata } from '@/store/api/services/generated/pluginsApi.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';
import type { TechnicalAssetsCreateForm } from '@/types/technical-asset';

function TestForm({
    field,
    mapping,
    formDisabled,
}: {
    field: Partial<UiElementMetadata>;
    mapping: TechnicalMapping;
    formDisabled?: boolean;
}) {
    const [form] = Form.useForm<TechnicalAssetsCreateForm>();
    return (
        <Form form={form} disabled={formDisabled}>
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

    it.each([
        { type: UIElementType.String, label: 'Schema' },
        { type: UIElementType.Checkbox, label: 'Schema' },
        { type: UIElementType.Select, label: 'Schema' },
        { type: UIElementType.Radio, label: 'Option', radio: { options: [{ label: 'Option', value: 'option' }] } },
    ])('disables a $type field while the form is disabled', ({ label, ...field }) => {
        renderWithProviders(<TestForm field={field} mapping={TechnicalMapping.Custom} formDisabled />);
        expect(screen.getByLabelText(label)).toBeDisabled();
    });
});
