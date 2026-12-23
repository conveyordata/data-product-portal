import { ShareAltOutlined } from '@ant-design/icons';
import { Flex, Select } from 'antd';
import { useTranslation } from 'react-i18next';
import { ListTable } from '@/components/list-table/list-table.component.tsx';
import { SettingsSectionHeader } from '@/pages/settings/components/settings-tabs/components/settings-section-header/settings-section-header.component.tsx';
import {
    AllowedConsumers,
    useUpdateAllowedConsumersMutation,
} from '@/store/api/services/generated/configurationAllowedConsumersApi.ts';
import { type UiElementMetadataResponse, useGetPluginsQuery } from '@/store/api/services/generated/pluginsApi.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

export default function ConsumerAccessSettings() {
    const { t } = useTranslation();
    const pluginsQuery = useGetPluginsQuery();
    const { data: { plugins = [] } = {} } = pluginsQuery;
    const [updateAllowedConsumers, { isLoading: isSaving }] = useUpdateAllowedConsumersMutation();

    const options = [
        { label: t('All'), value: AllowedConsumers.All },
        { label: t('None'), value: AllowedConsumers.None },
        { label: t('Users and groups'), value: AllowedConsumers.Identities },
        { label: t('Data Products and Explorations'), value: AllowedConsumers.DataProductsAndExplorations },
    ];

    const save = async (technicalAssetType: string, allowedConsumers: AllowedConsumers) => {
        try {
            await updateAllowedConsumers({
                technicalAssetType,
                allowedConsumersUpdate: { allowed_consumers: allowedConsumers },
            }).unwrap();
            dispatchMessage({ content: t('Allowed Consumers saved'), type: 'success' });
        } catch {
            dispatchMessage({ content: t('Failed to update the Allowed Consumers'), type: 'error' });
        }
    };

    return (
        <Flex vertical gap="medium">
            <SettingsSectionHeader
                title={t('Sharing settings')}
                description={t('Choose who may consume Output Ports that hold Technical Assets of each type')}
            />
            <ListTable<UiElementMetadataResponse>
                query={pluginsQuery}
                dataSource={plugins.filter((plugin) => plugin.show_in_form)}
                rowKey="plugin"
                pagination={false}
                size="small"
                tableLayout="fixed"
                subject={t('Technical Asset types')}
                emptyState={{
                    icon: <ShareAltOutlined />,
                    title: t('No Technical Asset types enabled'),
                    description: t('Technical Asset types appear here once their plugins are enabled.'),
                }}
                columns={[
                    {
                        title: t('Technical Asset type'),
                        dataIndex: 'display_name',
                    },
                    {
                        title: t('Allowed Consumers'),
                        key: 'allowed_consumers',
                        render: ({ plugin, display_name, allowed_consumers }: UiElementMetadataResponse) => (
                            <Select
                                aria-label={t('{{type}} allowsConsumers with', { type: display_name })}
                                options={options}
                                value={allowed_consumers}
                                disabled={isSaving}
                                onChange={(value) => save(plugin, value)}
                                style={{ width: '100%' }}
                            />
                        ),
                    },
                ]}
            />
        </Flex>
    );
}
