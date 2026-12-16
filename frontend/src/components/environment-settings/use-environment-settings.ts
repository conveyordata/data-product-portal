import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useDebouncedCallback } from 'use-debounce';
import {
    type GetTechnicalAssetResponse,
    type TechnicalAssetConfigurationUpdate,
    useUpdateTechnicalAssetConfigurationMutation,
    useValidateTechnicalAssetConfigurationMutation,
} from '@/store/api/services/generated/dataProductsTechnicalAssetsApi';
import { useGetPluginsQuery } from '@/store/api/services/generated/pluginsApi';
import { dispatchMessage } from '@/utils/feedback';
import {
    type ConfigurationValues,
    computeChanges,
    computeSharedChanges,
    type EnvironmentSettingsError,
    type EnvironmentValues,
    getChangedSharedConfiguration,
    getEditableFields,
    getEnvironmentSettingsErrors,
    getSharedConfigurationErrors,
    isEmptyFieldValue,
    isFieldHidden,
} from './environment-settings.helper';

export type EnvironmentSettingsAsset = Pick<
    GetTechnicalAssetResponse,
    'id' | 'configuration' | 'environments' | 'environment_values'
>;

const NO_VALUES: EnvironmentValues = {};
const NO_SHARED_VALUES: ConfigurationValues = {};
const VALIDATE_DEBOUNCE = 500;

export function useEnvironmentSettings(dataProductId: string, technicalAsset: EnvironmentSettingsAsset | undefined) {
    const { t } = useTranslation();
    const { data: { plugins } = {} } = useGetPluginsQuery();
    const [update, { isLoading: isSaving }] = useUpdateTechnicalAssetConfigurationMutation();
    const [validate] = useValidateTechnicalAssetConfigurationMutation();

    const stored: EnvironmentValues = technicalAsset?.environment_values ?? NO_VALUES;
    const sharedStored: ConfigurationValues = technicalAsset?.configuration ?? NO_SHARED_VALUES;

    const [values, setValues] = useState<EnvironmentValues>(stored);
    const [sharedValues, setSharedValues] = useState<ConfigurationValues>(sharedStored);
    const [errors, setErrors] = useState<EnvironmentSettingsError[]>([]);
    const [sharedFieldErrors, setSharedFieldErrors] = useState<Record<string, string>>({});
    const [sharedGeneralError, setSharedGeneralError] = useState<string | null>(null);
    const [isValidating, setIsValidating] = useState(false);
    const latestCheck = useRef(0);

    useEffect(() => setValues(stored), [stored]);
    useEffect(() => setSharedValues(sharedStored), [sharedStored]);

    const pluginMetadata = useMemo(
        () => plugins?.find((plugin) => plugin.plugin === technicalAsset?.configuration.name),
        [plugins, technicalAsset],
    );

    const sharedMetadata = useMemo(() => pluginMetadata?.ui_metadata ?? [], [pluginMetadata]);
    const editableSharedFields = useMemo(() => getEditableFields(sharedMetadata), [sharedMetadata]);
    const hasEditableSharedFields = editableSharedFields.length > 0;

    const environments = useMemo(() => technicalAsset?.environments.map((e) => e.environment) ?? [], [technicalAsset]);
    const metadata = useMemo(() => {
        const ids = new Set(environments.map((e) => e.id));
        return pluginMetadata?.environment_ui_metadata?.filter((item) => ids.has(item.environment_id)) ?? [];
    }, [pluginMetadata, environments]);

    const hasEnvironmentSettings = metadata.length > 0;
    const hasSettings = hasEditableSharedFields || hasEnvironmentSettings;

    const changes = useMemo(() => computeChanges(metadata, stored, values), [metadata, stored, values]);
    const changedEnvironments = environments.filter((e) => changes[e.id]?.length);

    const sharedChanges = useMemo(
        () => computeSharedChanges(sharedMetadata, sharedStored, sharedValues),
        [sharedMetadata, sharedStored, sharedValues],
    );
    const changedSharedConfiguration = useMemo(
        () => getChangedSharedConfiguration(sharedMetadata, sharedStored, sharedValues),
        [sharedMetadata, sharedStored, sharedValues],
    );

    const hasChanges = sharedChanges.length > 0 || changedEnvironments.length > 0;
    const hasErrors = errors.length > 0 || Object.keys(sharedFieldErrors).length > 0 || sharedGeneralError !== null;

    const setSharedValue = useCallback((name: string, value: unknown) => {
        setSharedValues((previous) => ({ ...previous, [name]: value }));
    }, []);

    const buildPayload = useCallback(
        (
            submittedShared: ConfigurationValues,
            submittedEnvironment: EnvironmentValues,
        ): TechnicalAssetConfigurationUpdate | null => {
            const sharedPatch = getChangedSharedConfiguration(sharedMetadata, sharedStored, submittedShared);
            const envDiff = computeChanges(metadata, stored, submittedEnvironment);
            const hasEnvDiff = environments.some((e) => envDiff[e.id]?.length);
            const hasSharedDiff = Object.keys(sharedPatch).length > 0;
            if (!hasSharedDiff && !hasEnvDiff) {
                return null;
            }
            const payload: TechnicalAssetConfigurationUpdate = {};
            if (hasSharedDiff) {
                payload.configuration = sharedPatch;
            }
            if (hasEnvDiff) {
                payload.environment_values = submittedEnvironment;
            }
            return payload;
        },
        [sharedMetadata, sharedStored, metadata, stored, environments],
    );

    const validateRequiredSharedFields = useCallback(
        (submittedShared: ConfigurationValues): Record<string, string> => {
            const missing: Record<string, string> = {};
            for (const field of editableSharedFields) {
                if (
                    field.required &&
                    !isFieldHidden(field, submittedShared) &&
                    isEmptyFieldValue(field, submittedShared[field.name])
                ) {
                    missing[field.name] = t('Please provide {{ label }}', { label: field.label });
                }
            }
            return missing;
        },
        [editableSharedFields, t],
    );

    const runCheck = async (
        submittedShared: ConfigurationValues,
        submittedEnvironment: EnvironmentValues,
    ): Promise<boolean> => {
        if (!technicalAsset) return false;
        const payload = buildPayload(submittedShared, submittedEnvironment);
        if (!payload) return true;
        const id = ++latestCheck.current;
        try {
            await validate({
                dataProductId,
                id: technicalAsset.id,
                technicalAssetConfigurationUpdate: payload,
            }).unwrap();
            if (id === latestCheck.current) {
                setErrors([]);
                setSharedFieldErrors({});
                setSharedGeneralError(null);
            }
            return true;
        } catch (error) {
            const cellErrors = getEnvironmentSettingsErrors(error);
            const sharedErrors = getSharedConfigurationErrors(error);
            const hasSharedErrors =
                Object.keys(sharedErrors.fieldErrors).length > 0 || sharedErrors.generalError !== null;
            if (cellErrors.length === 0 && !hasSharedErrors) return true;
            if (id === latestCheck.current) {
                setErrors(cellErrors);
                setSharedFieldErrors(sharedErrors.fieldErrors);
                setSharedGeneralError(sharedErrors.generalError);
            }
            return false;
        }
    };

    const check = useDebouncedCallback(runCheck, VALIDATE_DEBOUNCE);

    const validateNow = async (): Promise<boolean> => {
        check.cancel();
        const missing = validateRequiredSharedFields(sharedValues);
        if (Object.keys(missing).length > 0) {
            setSharedFieldErrors(missing);
            return false;
        }
        setIsValidating(true);
        try {
            return await runCheck(sharedValues, values);
        } finally {
            setIsValidating(false);
        }
    };

    useEffect(() => {
        check.cancel();
        latestCheck.current++;
        setErrors([]);
        setSharedFieldErrors({});
        setSharedGeneralError(null);
        if (hasChanges) check(sharedValues, values);
    }, [sharedValues, values, hasChanges, check]);

    const reset = () => {
        setValues(stored);
        setSharedValues(sharedStored);
        setErrors([]);
        setSharedFieldErrors({});
        setSharedGeneralError(null);
    };

    const save = async (): Promise<boolean> => {
        if (!technicalAsset) return false;
        const payload = buildPayload(sharedValues, values);
        if (!payload) return true;
        check.cancel();
        latestCheck.current++;
        try {
            await update({
                dataProductId,
                id: technicalAsset.id,
                technicalAssetConfigurationUpdate: payload,
            }).unwrap();
            setErrors([]);
            setSharedFieldErrors({});
            setSharedGeneralError(null);
            return true;
        } catch (error) {
            const cellErrors = getEnvironmentSettingsErrors(error);
            const sharedErrors = getSharedConfigurationErrors(error);
            const hasSharedErrors =
                Object.keys(sharedErrors.fieldErrors).length > 0 || sharedErrors.generalError !== null;
            setErrors(cellErrors);
            setSharedFieldErrors(sharedErrors.fieldErrors);
            setSharedGeneralError(sharedErrors.generalError);
            if (cellErrors.length === 0 && !hasSharedErrors) {
                dispatchMessage({ content: t('Failed to save settings'), type: 'error' });
            }
            return false;
        }
    };

    return {
        environments,
        metadata,
        stored,
        values,
        setValues,
        changes,
        changedEnvironments,
        errors,
        sharedMetadata,
        sharedStored,
        sharedValues,
        setSharedValue,
        sharedChanges,
        changedSharedConfiguration,
        sharedFieldErrors,
        sharedGeneralError,
        hasEditableSharedFields,
        hasEnvironmentSettings,
        hasSettings,
        hasChanges,
        hasErrors,
        reset,
        save,
        isSaving,
        validateNow,
        isValidating,
    };
}
