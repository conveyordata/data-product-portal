import type {
    ConfigurationFieldError,
    EnvironmentFieldError,
} from '@/store/api/services/generated/dataProductsTechnicalAssetsApi.ts';
import {
    type EnvironmentUiMetadata,
    UIElementType,
    type UiElementMetadata,
} from '@/store/api/services/generated/pluginsApi';

export type ConfigurationValues = Record<string, unknown>;

export type EnvironmentValues = Record<string, Record<string, unknown>>;

export type EnvironmentSettingsError = EnvironmentFieldError;

export type SharedConfigurationErrors = {
    fieldErrors: Record<string, string>;
    generalError: string | null;
};

export type EnvironmentChange = {
    field: string;
    label: string;
    from: string;
    to: string;
};

export const displayValue = (value: unknown) => (value === undefined || value === null ? '' : String(value));

export const isSameValue = (a: unknown, b: unknown) => displayValue(a) === displayValue(b);

const renderPlaceholders = (value: unknown, shared: Record<string, unknown>) =>
    typeof value === 'string'
        ? value.replace(/\{(\w+)(?::\.(\d+))?\}/g, (_, name: string, length?: string) =>
              displayValue(shared[name]).slice(0, length ? Number(length) : undefined),
          )
        : value;

const initialValue = (field: UiElementMetadata, shared: Record<string, unknown>): unknown => {
    switch (field.type) {
        case UIElementType.Select:
            return field.select?.initial_value ?? undefined;
        case UIElementType.Radio:
            return field.radio?.initial_value ?? undefined;
        case UIElementType.Checkbox:
            return field.checkbox?.initial_value ?? false;
        default:
            return renderPlaceholders(field.string?.initial_value ?? '', shared);
    }
};

export const buildDefaultValues = (
    metadata: EnvironmentUiMetadata[],
    shared: Record<string, unknown> = {},
): EnvironmentValues =>
    Object.fromEntries(
        metadata.map(({ environment_id, ui_metadata }) => [
            environment_id,
            Object.fromEntries(ui_metadata.map((field) => [field.name, initialValue(field, shared)])),
        ]),
    );

export const followDefaults = (
    previous: EnvironmentValues,
    next: EnvironmentValues,
    current: EnvironmentValues,
): EnvironmentValues =>
    Object.fromEntries(
        Object.entries(next).map(([environmentId, fields]) => [
            environmentId,
            Object.fromEntries(
                Object.entries(fields).map(([name, value]) => [
                    name,
                    isSameValue(current[environmentId]?.[name], previous[environmentId]?.[name])
                        ? value
                        : current[environmentId]?.[name],
                ]),
            ),
        ]),
    );

export const optionLabel = (field: UiElementMetadata, value: unknown) => {
    const options = field.select?.options ?? field.radio?.options ?? [];
    return options.find((option) => isSameValue(option.value, value))?.label ?? displayValue(value);
};

export const computeChanges = (
    metadata: EnvironmentUiMetadata[],
    baseline: EnvironmentValues,
    current: EnvironmentValues,
): Record<string, EnvironmentChange[]> =>
    Object.fromEntries(
        metadata.map(({ environment_id, ui_metadata }) => [
            environment_id,
            ui_metadata
                .filter(
                    (field) =>
                        !isSameValue(baseline[environment_id]?.[field.name], current[environment_id]?.[field.name]),
                )
                .map((field) => ({
                    field: field.name,
                    label: field.label,
                    from: optionLabel(field, baseline[environment_id]?.[field.name]),
                    to: optionLabel(field, current[environment_id]?.[field.name]),
                })),
        ]),
    );

export const getEnvironmentSettingsErrors = (error: unknown): EnvironmentSettingsError[] => {
    if (!error || typeof error !== 'object') {
        return [];
    }
    const { detail, data } = error as { detail?: unknown; data?: { detail?: unknown } };
    const errors = data?.detail ?? detail;
    return Array.isArray(errors) ? errors.filter((item) => item && typeof item.environment_id === 'string') : [];
};

export const getEditableFields = (uiMetadata: UiElementMetadata[]): UiElementMetadata[] =>
    uiMetadata.filter((field) => Boolean(field.editable) && !field.disabled);

export const isFieldHidden = (field: UiElementMetadata, values: ConfigurationValues): boolean => {
    if (field.hidden) {
        return true;
    }
    if (!field.depends_on?.length) {
        return false;
    }
    return field.depends_on.some((dependency) => {
        const current = values[dependency.field_name];
        if (typeof dependency.value === 'boolean') {
            const normalizedCurrent = current === undefined || current === null || current === '' ? false : current;
            return !isSameValue(normalizedCurrent, dependency.value);
        }
        return !isSameValue(current, dependency.value);
    });
};

export const isEmptyFieldValue = (field: UiElementMetadata, value: unknown): boolean => {
    if (field.type === UIElementType.Checkbox) {
        return false;
    }
    if (Array.isArray(value)) {
        return value.length === 0;
    }
    return value === undefined || value === null || String(value).trim() === '';
};

const normalizeSharedFieldValue = (field: UiElementMetadata, value: unknown): unknown => {
    if (field.type === UIElementType.Checkbox) {
        return Boolean(value);
    }
    if (field.type === UIElementType.Select && (field.select?.max_count ?? 1) > 1) {
        return Array.isArray(value) ? value.map(String) : [];
    }
    return displayValue(value);
};

export const isSameSharedFieldValue = (field: UiElementMetadata, left: unknown, right: unknown): boolean => {
    const a = normalizeSharedFieldValue(field, left);
    const b = normalizeSharedFieldValue(field, right);
    if (Array.isArray(a) && Array.isArray(b)) {
        return a.length === b.length && a.every((item, index) => item === b[index]);
    }
    return a === b;
};

const formatSharedFieldValue = (field: UiElementMetadata, value: unknown): string => {
    if (field.type === UIElementType.Checkbox) {
        return value ? 'true' : 'false';
    }
    if (Array.isArray(value)) {
        return value.map((item) => optionLabel(field, item)).join(', ');
    }
    return optionLabel(field, value);
};

export const computeSharedChanges = (
    uiMetadata: UiElementMetadata[],
    baseline: ConfigurationValues,
    current: ConfigurationValues,
): EnvironmentChange[] =>
    getEditableFields(uiMetadata)
        .filter(
            (field) =>
                !isFieldHidden(field, current) &&
                !isSameSharedFieldValue(field, baseline[field.name], current[field.name]),
        )
        .map((field) => ({
            field: field.name,
            label: field.label,
            from: formatSharedFieldValue(field, baseline[field.name]),
            to: formatSharedFieldValue(field, current[field.name]),
        }));

export const getChangedSharedConfiguration = (
    uiMetadata: UiElementMetadata[],
    baseline: ConfigurationValues,
    current: ConfigurationValues,
): ConfigurationValues => {
    const changed: ConfigurationValues = {};
    for (const field of getEditableFields(uiMetadata)) {
        if (isFieldHidden(field, current)) {
            continue;
        }
        if (!isSameSharedFieldValue(field, baseline[field.name], current[field.name])) {
            const value = current[field.name];
            if (field.type === UIElementType.Checkbox) {
                changed[field.name] = Boolean(value);
            } else if (value === '' && (baseline[field.name] === null || typeof baseline[field.name] === 'number')) {
                changed[field.name] = null;
            } else {
                changed[field.name] = value;
            }
        }
    }
    return changed;
};

const isConfigurationFieldError = (item: unknown): item is ConfigurationFieldError =>
    Boolean(item) && typeof item === 'object' && typeof (item as ConfigurationFieldError).message === 'string';

export const getSharedConfigurationErrors = (error: unknown): SharedConfigurationErrors => {
    const empty: SharedConfigurationErrors = { fieldErrors: {}, generalError: null };
    if (!error || typeof error !== 'object') {
        return empty;
    }
    const { detail, data } = error as { detail?: unknown; data?: { detail?: unknown } };
    const raw = data?.detail ?? detail;
    if (!Array.isArray(raw)) {
        return empty;
    }
    const fieldErrors: Record<string, string> = {};
    const generalMessages: string[] = [];
    for (const item of raw) {
        if (!isConfigurationFieldError(item) || typeof item.environment_id === 'string') {
            continue;
        }
        if (typeof item.field === 'string' && item.field.length > 0) {
            fieldErrors[item.field] = item.message;
        } else {
            generalMessages.push(item.message);
        }
    }
    return {
        fieldErrors,
        generalError: generalMessages.length > 0 ? generalMessages.join('; ') : null,
    };
};
