import { Flex, Typography, theme } from 'antd';
import { useTranslation } from 'react-i18next';
import { EmptyState, emptyStateQueryProps, isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { OutputPortOutlined } from '@/components/icons';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import { useGetDataProductOutputPortsQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { OutputPortShopCard } from './output-port-shop-card.tsx';

const CARD_MIN_WIDTH = 360;

type Props = {
    dataProductId: string;
};

export function OutputPortsSection({ dataProductId }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const query = useGetDataProductOutputPortsQuery(dataProductId);
    const { data: { output_ports: outputPorts = [] } = {} } = query;

    const renderContent = () => {
        if (isAwaitingData(query)) return <LoadingSpinner />;
        if (outputPorts.length === 0) {
            return (
                <EmptyState
                    icon={<OutputPortOutlined />}
                    title={t('No Output Ports yet')}
                    description={t('This Data Product has no Output Ports you can request')}
                    subject={t('Output Ports')}
                    {...emptyStateQueryProps(query)}
                />
            );
        }
        return (
            <div
                style={{
                    display: 'grid',
                    gridTemplateColumns: `repeat(auto-fill, minmax(${CARD_MIN_WIDTH}px, 1fr))`,
                    gap: token.padding,
                }}
            >
                {outputPorts.map((outputPort) => (
                    <OutputPortShopCard key={outputPort.id} dataProductId={dataProductId} outputPort={outputPort} />
                ))}
            </div>
        );
    };

    return (
        <Flex vertical gap="medium">
            <Flex vertical gap="small">
                <Flex justify="space-between" align="baseline">
                    <Typography.Title level={4} style={{ margin: 0 }}>
                        {t('Output Ports')}
                    </Typography.Title>
                    <Typography.Text type="secondary">
                        {t('{{count}} available', { count: outputPorts.length })}
                    </Typography.Text>
                </Flex>
                <Typography.Text type="secondary">
                    {t('The parts of this Data Product you can get access to. Add the ones you need to your cart.')}
                </Typography.Text>
            </Flex>
            {renderContent()}
        </Flex>
    );
}
