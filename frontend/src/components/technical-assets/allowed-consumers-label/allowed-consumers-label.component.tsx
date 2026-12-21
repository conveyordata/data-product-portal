import { TeamOutlined } from '@ant-design/icons';
import { Flex, Space, Tag, Tooltip } from 'antd';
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
        return (
            <Flex>
                <Tag>{t('No consumers allowed')}</Tag>
            </Flex>
        );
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
        <Flex>
            <Tooltip title={excluded.explanation}>
                <Tag aria-label={excluded.explanation}>
                    <Space size={4}>
                        {t('Not allowsConsumers with:')}
                        {excluded.icons}
                    </Space>
                </Tag>
            </Tooltip>
        </Flex>
    );
}
