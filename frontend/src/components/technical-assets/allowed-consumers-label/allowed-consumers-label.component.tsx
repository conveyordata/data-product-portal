import { TeamOutlined } from '@ant-design/icons';
import { Space, Tooltip, Typography } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { DataProductOutlined, ExplorationOutlined } from '@/components/icons';
import { AllowedConsumers } from '@/store/api/services/generated/pluginsApi.ts';

type Props = {
    allowedConsumers: AllowedConsumers | undefined;
};

export function AllowedConsumersLabel({ allowedConsumers }: Props) {
    const { t } = useTranslation();

    if (allowedConsumers === AllowedConsumers.None) {
        return <Typography.Text type="secondary">{t('No consumers allowed')}</Typography.Text>;
    }

    const excludedBySharing: Partial<Record<AllowedConsumers, { explanation: string; icons: ReactNode }>> = {
        [AllowedConsumers.DataProductsAndExplorations]: {
            explanation: t('Not allowsConsumers with Users and groups'),
            icons: <TeamOutlined />,
        },
        [AllowedConsumers.Identities]: {
            explanation: t('Not allowsConsumers with Data Products and Explorations'),
            icons: (
                <>
                    <DataProductOutlined />
                    <ExplorationOutlined />
                </>
            ),
        },
    };
    const excluded = allowedConsumers && excludedBySharing[allowedConsumers];

    if (!excluded) {
        return null;
    }

    return (
        <Tooltip title={excluded.explanation}>
            <Typography.Text type="secondary" aria-label={excluded.explanation}>
                <Space size={4}>
                    {t('Not allowsConsumers with:')}
                    {excluded.icons}
                </Space>
            </Typography.Text>
        </Tooltip>
    );
}
