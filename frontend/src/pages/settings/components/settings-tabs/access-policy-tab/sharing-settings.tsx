import { Flex, Radio, Table } from 'antd';
import { useTranslation } from 'react-i18next';
import { SettingsSectionHeader } from '@/pages/settings/components/settings-tabs/components/settings-section-header/settings-section-header.component.tsx';
import {
    TechnicalAssetSharing,
    useIsIdentityConsumptionEnabledQuery,
    useUpdateTechnicalAssetSharingMutation,
} from '@/store/api/services/generated/configurationTechnicalAssetSharingApi.ts';
import { type UiElementMetadataResponse, useGetPluginsQuery } from '@/store/api/services/generated/pluginsApi.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

export default function SharingSettings() {
    const { t } = useTranslation();
    const { data: { plugins = [] } = {}, isLoading } = useGetPluginsQuery();
    const { data: identityConsumption } = useIsIdentityConsumptionEnabledQuery();
    const [updateSharing, { isLoading: isSaving }] = useUpdateTechnicalAssetSharingMutation();

    const options = [
        { label: t('Not shareable'), value: TechnicalAssetSharing.None },
        { label: t('Only Data Products and Explorations'), value: TechnicalAssetSharing.DataProductsAndExplorations },
        ...(identityConsumption?.enabled
            ? [
                  { label: t('Only identities'), value: TechnicalAssetSharing.Identities },
                  { label: t('All'), value: TechnicalAssetSharing.All },
              ]
            : []),
    ];

    const save = async (technicalAssetType: string, sharing: TechnicalAssetSharing) => {
        try {
            await updateSharing({ technicalAssetType, technicalAssetSharingUpdate: { sharing } }).unwrap();
        } catch {
            dispatchMessage({ content: t('Failed to update the sharing setting'), type: 'error' });
        }
    };

    return (
        <Flex vertical gap="medium">
            <SettingsSectionHeader
                title={t('Sharing settings')}
                description={t('Choose who may consume Output Ports that hold Technical Assets of each type')}
            />
            <Table<UiElementMetadataResponse>
                dataSource={plugins.filter((plugin) => plugin.show_in_form)}
                rowKey="plugin"
                pagination={false}
                size="small"
                loading={isLoading}
                columns={[
                    {
                        title: t('Technical Asset type'),
                        dataIndex: 'display_name',
                    },
                    {
                        title: t('Who may consume'),
                        key: 'sharing',
                        render: ({ plugin, display_name, sharing }: UiElementMetadataResponse) => (
                            <Radio.Group
                                aria-label={t('Who may consume {{type}}', { type: display_name })}
                                optionType="button"
                                size="small"
                                options={options}
                                value={sharing}
                                disabled={isSaving}
                                onChange={(event) => save(plugin, event.target.value)}
                            />
                        ),
                    },
                ]}
            />
        </Flex>
    );
}
