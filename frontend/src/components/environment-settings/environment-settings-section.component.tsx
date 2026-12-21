import { SettingOutlined } from '@ant-design/icons';
import { Alert, Button, Flex, Form, Space, Typography } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { EmptyState } from '@/components/empty-state/empty-state.component';
import { SettingsSectionHeader } from '@/pages/settings/components/settings-tabs/components/settings-section-header/settings-section-header.component';
import { dispatchMessage } from '@/utils/feedback';
import { EnvironmentChangesModal } from './environment-changes-modal.component';
import { EnvironmentSettingsMatrix } from './environment-settings-matrix.component';
import { SharedConfigurationFields } from './shared-configuration-fields.component';
import { type EnvironmentSettingsAsset, useEnvironmentSettings } from './use-environment-settings';

type Props = {
    dataProductId: string;
    technicalAsset: EnvironmentSettingsAsset;
    canEdit: boolean;
};

export function EnvironmentSettingsSection({ dataProductId, technicalAsset, canEdit }: Props) {
    const { t } = useTranslation();
    const settings = useEnvironmentSettings(dataProductId, technicalAsset);
    const [confirmOpen, setConfirmOpen] = useState(false);

    if (!settings.hasSettings) {
        return (
            <EmptyState
                icon={<SettingOutlined />}
                title={t('No Settings')}
                description={t('This type of Technical Asset has no settings.')}
            />
        );
    }

    const save = async () => {
        const hadSharedChanges = settings.sharedChanges.length > 0;
        if (await settings.save()) {
            dispatchMessage({
                content: hadSharedChanges ? t('Settings saved') : t('Environment Settings saved'),
                type: 'success',
            });
        }
        setConfirmOpen(false);
    };

    const unsavedChangesLabel = () => {
        if (!settings.hasChanges) {
            return t('No unsaved changes');
        }
        const envNames = settings.changedEnvironments.map((e) => e.acronym).join(', ');
        if (settings.sharedChanges.length > 0 && settings.changedEnvironments.length > 0) {
            return t('Unsaved configuration changes and in {{environments}}', { environments: envNames });
        }
        if (settings.sharedChanges.length > 0) {
            return t('Unsaved configuration changes');
        }
        return t('Unsaved changes in {{environments}}', { environments: envNames });
    };

    return (
        <Flex vertical gap="medium">
            {settings.hasEditableSharedFields && (
                <>
                    <SettingsSectionHeader
                        title={t('Configuration')}
                        description={
                            canEdit
                                ? t('Shared settings that apply across all Environments of this Technical Asset.')
                                : t('Shared settings for this Technical Asset.')
                        }
                    />
                    <Form layout="vertical" component="div">
                        <SharedConfigurationFields
                            uiMetadata={settings.sharedMetadata}
                            values={settings.sharedValues}
                            onChange={settings.setSharedValue}
                            disabled={!canEdit || settings.isSaving}
                            generalError={settings.sharedGeneralError}
                            fieldErrors={settings.sharedFieldErrors}
                            idPrefix="settings-technical-asset-config"
                        />
                    </Form>
                </>
            )}
            {settings.hasEnvironmentSettings && (
                <>
                    <SettingsSectionHeader
                        title={t('Environment Settings')}
                        description={
                            canEdit
                                ? t('Editable per Environment. Only Environments you changed are updated.')
                                : t('Each Environment keeps its own value.')
                        }
                    />
                    <EnvironmentSettingsFields settings={settings} disabled={!canEdit || settings.isSaving} />
                </>
            )}
            {canEdit && (
                <Flex justify="space-between" align="center">
                    <Typography.Text type="secondary">{unsavedChangesLabel()}</Typography.Text>
                    <Space>
                        <Button disabled={!settings.hasChanges || settings.isSaving} onClick={settings.reset}>
                            {t('Cancel')}
                        </Button>
                        <Button
                            type="primary"
                            disabled={!settings.hasChanges || settings.hasErrors}
                            loading={settings.isValidating}
                            onClick={async () => {
                                if (await settings.validateNow()) setConfirmOpen(true);
                            }}
                        >
                            {t('Save')}
                        </Button>
                    </Space>
                </Flex>
            )}
            <EnvironmentChangesModal
                open={confirmOpen}
                environments={settings.environments}
                changes={settings.changes}
                sharedChanges={settings.sharedChanges}
                loading={settings.isSaving}
                onConfirm={save}
                onCancel={() => setConfirmOpen(false)}
            />
        </Flex>
    );
}

export function EnvironmentSettingsFields({
    settings,
    disabled,
}: {
    settings: ReturnType<typeof useEnvironmentSettings>;
    disabled: boolean;
}) {
    const { t } = useTranslation();
    return (
        <>
            {settings.errors.length > 0 && (
                <Alert type="error" showIcon title={t('Some Environment Settings are not valid')} />
            )}
            <EnvironmentSettingsMatrix
                environments={settings.environments}
                metadata={settings.metadata}
                value={settings.values}
                onChange={settings.setValues}
                baseline={settings.stored}
                baselineNote={(value) => t('Was {{value}}', { value })}
                errors={settings.errors}
                disabled={disabled}
            />
        </>
    );
}
