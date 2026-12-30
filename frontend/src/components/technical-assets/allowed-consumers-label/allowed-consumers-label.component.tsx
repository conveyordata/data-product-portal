import { CheckOutlined, CloseOutlined } from '@ant-design/icons';
import { Flex, Space, Tag, Tooltip, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { AllowedConsumers } from '@/store/api/services/generated/pluginsApi.ts';

type Props = {
    allowedConsumers: AllowedConsumers | undefined;
    asField?: boolean;
    hideName?: boolean;
};

export function AllowedConsumersLabel({ allowedConsumers, asField, hideName }: Props) {
    const { t } = useTranslation();

    if (!allowedConsumers || (!asField && allowedConsumers === AllowedConsumers.All)) {
        return null;
    }

    const valueByAllowedConsumers: Record<AllowedConsumers, string> = {
        [AllowedConsumers.All]: t('All'),
        [AllowedConsumers.None]: t('None'),
        [AllowedConsumers.DataProductsAndExplorations]: t('Data Products and Explorations'),
        [AllowedConsumers.Identities]: t('Users and groups'),
    };
    const value = valueByAllowedConsumers[allowedConsumers];
    const allowsDataProducts = [AllowedConsumers.All, AllowedConsumers.DataProductsAndExplorations].includes(
        allowedConsumers,
    );
    const consumers = [
        { name: t('Data Products'), allowed: allowsDataProducts },
        { name: t('Explorations'), allowed: allowsDataProducts },
        {
            name: t('Users and groups'),
            allowed: [AllowedConsumers.All, AllowedConsumers.Identities].includes(allowedConsumers),
        },
    ];

    const label = (
        <Tooltip
            trigger={['hover', 'focus']}
            title={
                <Flex vertical>
                    {t('Allowed Consumers')}
                    {consumers.map(({ name, allowed }) => (
                        <Space key={name} size="small">
                            {allowed ? <CheckOutlined /> : <CloseOutlined />}
                            {name}
                        </Space>
                    ))}
                </Flex>
            }
        >
            {asField ? (
                <Typography.Text tabIndex={0}>{value}</Typography.Text>
            ) : (
                <Tag tabIndex={0} style={{ whiteSpace: 'normal' }}>
                    {allowedConsumers === AllowedConsumers.None
                        ? t('No consumers allowed')
                        : t('Allowed Consumers: {{value}}', { value })}
                </Tag>
            )}
        </Tooltip>
    );

    if (asField) {
        return hideName ? (
            label
        ) : (
            <Space>
                <Typography.Text strong>{t('Allowed Consumers')}</Typography.Text>
                {label}
            </Space>
        );
    }

    return <Flex>{label}</Flex>;
}
