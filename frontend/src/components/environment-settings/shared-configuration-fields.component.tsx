import { Alert, Checkbox, Flex, Form, Input, Radio, Select } from 'antd';
import type { BaseOptionType } from 'antd/es/select';
import type { ReactElement } from 'react';
import { UIElementType, type UiElementMetadata } from '@/store/api/services/generated/pluginsApi.ts';
import { type ConfigurationValues, isFieldHidden } from './environment-settings.helper.ts';

type Props = {
    uiMetadata: UiElementMetadata[];
    values: ConfigurationValues;
    onChange: (name: string, value: unknown) => void;
    disabled: boolean;
    generalError?: string | null;
    fieldErrors?: Record<string, string>;
    idPrefix?: string;
};

export function SharedConfigurationFields({
    uiMetadata,
    values,
    onChange,
    disabled,
    generalError,
    fieldErrors = {},
    idPrefix = 'technical-asset-config',
}: Props) {
    const renderField = (field: UiElementMetadata) => {
        if (isFieldHidden(field, values)) {
            return null;
        }

        const isDisabled = disabled || !field.editable || Boolean(field.disabled);
        const inputId = `${idPrefix}-${field.name}`;
        const value = values[field.name];
        const validationError = fieldErrors[field.name];

        let inputComponent: ReactElement;
        switch (field.type) {
            case UIElementType.Checkbox:
                inputComponent = (
                    <Checkbox
                        id={inputId}
                        checked={Boolean(value)}
                        disabled={isDisabled}
                        onChange={(event) => onChange(field.name, event.target.checked)}
                    >
                        {field.label}
                    </Checkbox>
                );
                break;

            case UIElementType.Select: {
                const maxCount = field.select?.max_count ?? 1;
                const isMultiple = maxCount > 1;
                const selectOptions: BaseOptionType[] =
                    field.select?.options?.map((option) => ({
                        label: option.label,
                        value: option.value.toString(),
                        disabled: option.disabled ?? false,
                    })) ?? [];
                const normalizedValue = isMultiple
                    ? Array.isArray(value)
                        ? value.map(String)
                        : []
                    : value === undefined || value === null || value === ''
                      ? undefined
                      : String(value);

                inputComponent = (
                    <Select
                        id={inputId}
                        allowClear={!field.required}
                        showSearch
                        mode={isMultiple ? 'multiple' : undefined}
                        maxCount={isMultiple ? maxCount : undefined}
                        disabled={isDisabled}
                        options={selectOptions}
                        value={normalizedValue}
                        onChange={(nextValue) =>
                            onChange(field.name, isMultiple ? (nextValue ?? []) : (nextValue ?? null))
                        }
                    />
                );
                break;
            }

            case UIElementType.Radio: {
                const radioOptions =
                    field.radio?.options?.map((option) => ({
                        label: option.label,
                        value: option.value.toString(),
                        disabled: option.disabled ?? false,
                    })) ?? [];
                inputComponent = (
                    <Radio.Group
                        id={inputId}
                        disabled={isDisabled}
                        options={radioOptions}
                        value={value === undefined || value === null ? undefined : String(value)}
                        onChange={(event) => onChange(field.name, event.target.value)}
                    />
                );
                break;
            }

            default:
                inputComponent = (
                    <Input
                        id={inputId}
                        disabled={isDisabled}
                        placeholder={field.string?.placeholder ?? undefined}
                        value={value === undefined || value === null ? '' : String(value)}
                        onChange={(event) => onChange(field.name, event.target.value)}
                    />
                );
                break;
        }

        return (
            <Form.Item
                key={field.name}
                label={field.type === UIElementType.Checkbox ? undefined : field.label}
                htmlFor={field.type === UIElementType.Checkbox ? undefined : inputId}
                tooltip={field.tooltip ?? undefined}
                required={field.type !== UIElementType.Checkbox && field.required && !isDisabled}
                validateStatus={validationError ? 'error' : undefined}
                help={validationError}
            >
                {inputComponent}
            </Form.Item>
        );
    };

    return (
        <Flex vertical gap="small">
            {generalError && <Alert type="error" showIcon title={generalError} />}
            {uiMetadata.map(renderField)}
        </Flex>
    );
}
