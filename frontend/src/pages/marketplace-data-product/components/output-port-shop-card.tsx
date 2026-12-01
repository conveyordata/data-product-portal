import { Button, Card, Descriptions, type DescriptionsProps, Divider, Flex, Space, Tag, Typography, theme } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { Link } from 'react-router';
import { OutputPortAccessIcon } from '@/components/output-ports/output-port-access-icon/output-port-access-icon.tsx';
import { QualityBadge } from '@/components/quality-badge/quality-badge.component.tsx';
import { useAppDispatch } from '@/store';
import type { OutputPort } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { useGetLatestDataQualitySummaryForOutputPortQuery } from '@/store/api/services/generated/dataProductsOutputPortsDataQualityApi.ts';
import {
    addOutputPortToCart,
    removeOutputPortFromCart,
    selectCartOutputPortIds,
} from '@/store/features/cart/cart-slice.ts';
import { createMarketplaceOutputPortPath } from '@/types/navigation.ts';
import { SelectAccessModeModal } from './select-access-mode-modal.tsx';

type Props = {
    dataProductId: string;
    outputPort: OutputPort;
};

export function OutputPortShopCard({ dataProductId, outputPort }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const dispatch = useAppDispatch();
    const isInCart = useSelector(selectCartOutputPortIds).includes(outputPort.id);
    const [isModalOpen, setIsModalOpen] = useState(false);
    const { currentData: quality } = useGetLatestDataQualitySummaryForOutputPortQuery({
        dataProductId,
        id: outputPort.id,
    });

    const shop = () => {
        if (isInCart) {
            dispatch(removeOutputPortFromCart({ outputPortId: outputPort.id }));
        } else if (outputPort.access_modes.length > 1) {
            setIsModalOpen(true);
        } else {
            dispatch(
                addOutputPortToCart({ outputPortId: outputPort.id, accessModeId: outputPort.access_modes[0]?.id }),
            );
        }
    };

    const details: DescriptionsProps['items'] = [
        {
            key: 'access type',
            label: t('Access Type'),
            children: <OutputPortAccessIcon accessType={outputPort.access_type} />,
        },
        {
            key: 'quality',
            label: t('Quality'),
            children: <QualityBadge status={quality?.overall_status} />,
        },
    ];

    return (
        <>
            <Card
                // Subgrid rows (title, description, details) come from the parent grid to align cards per row
                styles={{
                    root: { display: 'grid', gridRow: 'span 3', gridTemplateRows: 'subgrid', rowGap: 0 },
                    body: {
                        display: 'grid',
                        gridRow: 'span 3',
                        gridTemplateRows: 'subgrid',
                        rowGap: token.paddingXXS,
                        padding: token.padding,
                    },
                }}
            >
                <Flex vertical justify="space-between">
                    <Flex justify="space-between" align="start" gap="small">
                        <Link to={createMarketplaceOutputPortPath(outputPort.id, dataProductId)}>
                            <Typography.Title
                                level={5}
                                ellipsis={{ rows: 2, tooltip: true }}
                                style={{ marginBottom: 0 }}
                            >
                                {outputPort.name}
                            </Typography.Title>
                        </Link>
                        <Button size="small" color={isInCart ? 'green' : 'primary'} variant="solid" onClick={shop}>
                            {isInCart ? t('In cart') : t('Add to cart')}
                        </Button>
                    </Flex>
                    <Divider style={{ margin: `${token.marginXS}px 0 0` }} />
                </Flex>
                <Flex vertical gap="small">
                    <Typography.Paragraph ellipsis={{ rows: 2, tooltip: true }} style={{ marginBottom: 0 }}>
                        {outputPort.description || t('No description available.')}
                    </Typography.Paragraph>
                    {outputPort.tags.length > 0 && (
                        <Space size="small" wrap>
                            {outputPort.tags.map((tag) => (
                                <Tag color="success" key={tag.id}>
                                    {tag.value}
                                </Tag>
                            ))}
                        </Space>
                    )}
                </Flex>
                <Descriptions
                    layout="vertical"
                    size="small"
                    colon={false}
                    column={2}
                    style={{ marginTop: token.marginSM }}
                    items={details}
                />
            </Card>
            {isModalOpen && <SelectAccessModeModal outputPort={outputPort} onClose={() => setIsModalOpen(false)} />}
        </>
    );
}
