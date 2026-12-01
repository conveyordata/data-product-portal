import { Button, Flex, Modal, Space, Tooltip, Typography } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import BlurredText from '@/components/blurred/blurred-text.tsx';
import { isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { Explorer } from '@/components/explorer/explorer.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import {
    InputPortStatus,
    type OutputPort,
    useGetDataProductInputPortsQuery,
    useGetDataProductQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { createMarketplaceDataProductPath, createMarketplaceOutputPortPath } from '@/types/navigation.ts';

type Props = {
    dataProductId: string;
};

export function BuiltFromSection({ dataProductId }: Props) {
    const { t } = useTranslation();
    const [isLineageOpen, setIsLineageOpen] = useState(false);
    const query = useGetDataProductInputPortsQuery(dataProductId);
    const sources = (query.data?.input_ports ?? [])
        .filter((inputPort) => inputPort.status === InputPortStatus.Approved)
        .map((inputPort) => inputPort.output_port);

    const renderSources = () => {
        if (isAwaitingData(query)) return <LoadingSpinner />;
        if (sources.length === 0) {
            return (
                <Typography.Text type="secondary">
                    {t('This Data Product does not read from other Output Ports.')}
                </Typography.Text>
            );
        }
        return (
            <Flex vertical gap="small">
                {sources.map((outputPort) => (
                    <BuiltFromItem key={outputPort.id} outputPort={outputPort} />
                ))}
            </Flex>
        );
    };

    return (
        <Flex vertical gap="medium">
            <Flex vertical gap="small">
                <Flex justify="space-between" align="baseline">
                    <Typography.Title level={4} style={{ margin: 0 }}>
                        {t('Built from')}
                    </Typography.Title>
                    <Space>
                        <Typography.Text type="secondary">
                            {t('{{count}} Output Ports', { count: sources.length })}
                        </Typography.Text>
                        <Button type="link" size="small" onClick={() => setIsLineageOpen(true)}>
                            {t('View lineage')}
                        </Button>
                    </Space>
                </Flex>
                <Typography.Text type="secondary">
                    {t('The Output Ports of other Data Products this Data Product reads from.')}
                </Typography.Text>
            </Flex>
            {renderSources()}
            {isLineageOpen && (
                <Modal
                    open
                    centered
                    width="90%"
                    footer={null}
                    title={t('Lineage')}
                    onCancel={() => setIsLineageOpen(false)}
                >
                    <div style={{ height: '70vh' }}>
                        <Explorer id={dataProductId} type="dataproduct" />
                    </div>
                </Modal>
            )}
        </Flex>
    );
}

function BuiltFromItem({ outputPort }: { outputPort: OutputPort }) {
    const { t } = useTranslation();
    const { data: dataProduct, isError } = useGetDataProductQuery(outputPort.data_product_id);

    return (
        <Flex justify="space-between" align="center" gap="small">
            <Link to={createMarketplaceOutputPortPath(outputPort.id, outputPort.data_product_id)}>
                <Typography.Text strong ellipsis={{ tooltip: true }}>
                    {outputPort.name}
                </Typography.Text>
            </Link>
            {isError ? (
                <Tooltip title={t('This is a hidden Data Product')}>
                    <BlurredText type="secondary">{t('Hidden Data Product')}</BlurredText>
                </Tooltip>
            ) : (
                dataProduct && (
                    <Link to={createMarketplaceDataProductPath(dataProduct.id)}>
                        <Typography.Text type="secondary" ellipsis={{ tooltip: true }}>
                            {dataProduct.name}
                        </Typography.Text>
                    </Link>
                )
            )}
        </Flex>
    );
}
