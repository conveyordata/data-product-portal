import { BarChartOutlined, DashboardOutlined } from '@ant-design/icons';
import {
    Card,
    Descriptions,
    type DescriptionsProps,
    Divider,
    Flex,
    Popover,
    Space,
    Tag,
    Typography,
    theme,
} from 'antd';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { OutputPortsCartButton } from '@/components/cart/output-ports-cart-button.component.tsx';
import { GovernanceScore } from '@/components/governance/governance-score.component.tsx';
import { DomainOutlined, OutputPortOutlined } from '@/components/icons';
import QuestionTooltip from '@/components/tooltip/question-tooltip';
import { AppConfig } from '@/config/app-config.ts';
import type { SearchDataProductsResponseItem } from '@/store/api/services/generated/dataProductsSearchApi.ts';
import { createDataProductIdPath, createMarketplaceOutputPortPath } from '@/types/navigation.ts';
import styles from './data-product-marketplace-card-layout.module.scss';

const MAX_OUTPUT_PORT_ROWS = 3;

type Props = {
    dataProduct: SearchDataProductsResponseItem;
};

export function DataProductMarketplaceCard({ dataProduct }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();

    const outputPorts = dataProduct.output_ports;
    const visibleOutputPorts =
        outputPorts.length > MAX_OUTPUT_PORT_ROWS ? outputPorts.slice(0, MAX_OUTPUT_PORT_ROWS - 1) : outputPorts;
    const hiddenOutputPorts = outputPorts.slice(visibleOutputPorts.length);

    const details: DescriptionsProps['items'] = [
        {
            key: 'domain',
            label: (
                <Space>
                    <DomainOutlined />
                    {t('Domain')}
                </Space>
            ),
            children: <Typography.Text ellipsis={{ tooltip: true }}>{dataProduct.domain.name}</Typography.Text>,
        },
        AppConfig.isGovernanceEnabled()
            ? {
                  key: 'governance',
                  label: (
                      <Space>
                          <DashboardOutlined />
                          {t('Score')}
                      </Space>
                  ),
                  children: <GovernanceScore dataProductId={dataProduct.id} />,
              }
            : {
                  key: 'type',
                  label: t('Type'),
                  children: <Typography.Text ellipsis={{ tooltip: true }}>{dataProduct.type.name}</Typography.Text>,
              },
        {
            key: 'usage',
            label: (
                <Space>
                    <BarChartOutlined />
                    {t('Usage')}
                </Space>
            ),
            children: (
                <Typography.Text ellipsis={{ tooltip: true }}>
                    {t('{{count}} consumers', { count: dataProduct.consumer_count })}
                </Typography.Text>
            ),
        },
    ];

    const outputPortCount = (
        <Typography.Text strong>
            {t('{{count}} Output Ports', { count: outputPorts.length })}
            {outputPorts.length > 0 && ':'}
        </Typography.Text>
    );

    return (
        <Card
            data-cy="data-product-card"
            variant="borderless"
            // Subgrid rows (title, description, details, output ports) come from the marketplace grid to align cards per row
            styles={{
                root: {
                    display: 'grid',
                    gridRow: 'span 4',
                    gridTemplateRows: 'subgrid',
                    rowGap: 0,
                },
                body: {
                    display: 'grid',
                    gridRow: 'span 4',
                    gridTemplateRows: 'subgrid',
                    rowGap: token.paddingXXS,
                    padding: token.padding,
                },
            }}
        >
            <Flex vertical justify="space-between" align="start">
                <Link to={createDataProductIdPath(dataProduct.id)}>
                    <Typography.Title level={5} ellipsis={{ rows: 2, tooltip: true }} style={{ marginBottom: 0 }}>
                        {dataProduct.name}
                    </Typography.Title>
                </Link>
                <Divider style={{ margin: `${token.marginXS}px 0 0` }} />
            </Flex>
            <Flex vertical gap="small">
                <Typography.Paragraph ellipsis={{ rows: 2, tooltip: true }} style={{ marginBottom: 0 }}>
                    {dataProduct.description || t('No description available.')}
                </Typography.Paragraph>
                {dataProduct.tags.length > 0 && (
                    <Space size="small" wrap>
                        {dataProduct.tags.map((tag) => (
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
                column={3}
                className={styles.cardDetails}
                style={{ marginTop: token.marginSM }}
                items={details}
            />
            <Flex vertical style={{ minWidth: 0 }}>
                <Divider style={{ margin: `${token.marginSM}px 0` }} />
                <Flex gap="small" align="start">
                    <Space size="small">
                        <OutputPortOutlined style={{ color: token.colorPrimary }} />
                        {outputPorts.length > 0 ? (
                            outputPortCount
                        ) : (
                            <QuestionTooltip
                                title={t(
                                    "This Data Product doesn't share any data yet. Ask its owner, listed on its page, to add an Output Port.",
                                )}
                            >
                                {outputPortCount}
                            </QuestionTooltip>
                        )}
                    </Space>
                    <Flex vertical gap="small" style={{ flex: 1, minWidth: 0 }}>
                        {visibleOutputPorts.map((port) => (
                            <Flex
                                key={port.id}
                                data-cy="output-port-row"
                                align="center"
                                justify="space-between"
                                gap="small"
                            >
                                <Popover
                                    title={port.name}
                                    content={port.description}
                                    styles={{ root: { maxWidth: 280 } }}
                                >
                                    <Link
                                        to={createMarketplaceOutputPortPath(port.id, dataProduct.id)}
                                        style={{
                                            overflow: 'hidden',
                                            textOverflow: 'ellipsis',
                                            whiteSpace: 'nowrap',
                                        }}
                                    >
                                        {port.name}
                                    </Link>
                                </Popover>
                                <OutputPortsCartButton
                                    outputPorts={[port]}
                                    dataProductName={dataProduct.name}
                                    compact
                                />
                            </Flex>
                        ))}
                        {hiddenOutputPorts.length > 0 && (
                            <Flex align="center" justify="space-between" gap="small">
                                <Typography.Text type="secondary">
                                    {t('+{{count}} more', { count: hiddenOutputPorts.length })}
                                </Typography.Text>
                                <OutputPortsCartButton
                                    outputPorts={hiddenOutputPorts}
                                    dataProductName={dataProduct.name}
                                    compact
                                />
                            </Flex>
                        )}
                    </Flex>
                </Flex>
            </Flex>
        </Card>
    );
}
