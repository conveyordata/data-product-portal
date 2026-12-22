import Icon, { BarChartOutlined, CheckCircleOutlined, ShareAltOutlined } from '@ant-design/icons';
import {
    Button,
    type ButtonProps,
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
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { Link } from 'react-router';
import { OutputPortOutlined } from '@/components/icons';
import QuestionTooltip from '@/components/tooltip/question-tooltip';
import { AppConfig } from '@/config/app-config.ts';
import { GovernanceScore } from '@/pages/data-product/components/data-product-tabs/scorecard/governance-score.tsx';
import { useAppDispatch } from '@/store';
import type {
    SearchDataProductsOutputPort,
    SearchDataProductsResponseItem,
} from '@/store/api/services/generated/dataProductsSearchApi.ts';
import {
    addOutputPortToCart,
    removeOutputPortFromCart,
    selectCartOutputPortIds,
} from '@/store/features/cart/cart-slice.ts';
import { createDataProductIdPath, createMarketplaceOutputPortPath } from '@/types/navigation.ts';
import { getDataProductTypeIcon } from '@/utils/data-product-type-icon.helper.ts';
import styles from './data-product-marketplace-card-layout.module.scss';
import { SelectOutputPortsModal } from './select-output-ports-modal.component';

type CartButtonProps = Pick<ButtonProps, 'color' | 'variant'>;

const ADD_TO_CART_BUTTON_PROPS: CartButtonProps = { color: 'primary', variant: 'solid' };
const IN_CART_BUTTON_PROPS: CartButtonProps = { color: 'green', variant: 'filled' };

const MAX_VISIBLE_OUTPUT_PORTS = 2;
// Width of "Add to cart" in a small button, so the shorter "In cart" label keeps the same width when clicked.
const CART_BUTTON_MIN_WIDTH = 90;

type Props = {
    dataProduct: SearchDataProductsResponseItem;
};

export function DataProductMarketplaceCard({ dataProduct }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const dispatch = useAppDispatch();
    const cartOutputPortIds = useSelector(selectCartOutputPortIds);
    const [modal, setModal] = useState<{ preselectedOutputPortId?: string }>();

    const outputPorts = dataProduct.output_ports;
    const visibleOutputPorts = outputPorts.slice(0, MAX_VISIBLE_OUTPUT_PORTS);
    const hiddenOutputPorts = outputPorts.slice(MAX_VISIBLE_OUTPUT_PORTS);
    const hiddenInCartCount = hiddenOutputPorts.filter((port) => cartOutputPortIds.includes(port.id)).length;

    const toggleOutputPort = (outputPort: SearchDataProductsOutputPort) => {
        if (cartOutputPortIds.includes(outputPort.id)) {
            dispatch(removeOutputPortFromCart({ outputPortId: outputPort.id }));
        } else if (outputPort.access_modes.length > 1) {
            setModal({ preselectedOutputPortId: outputPort.id });
        } else {
            dispatch(
                addOutputPortToCart({ outputPortId: outputPort.id, accessModeId: outputPort.access_modes[0]?.id }),
            );
        }
    };

    const details: DescriptionsProps['items'] = [
        {
            key: 'domain',
            label: (
                <Space>
                    <ShareAltOutlined />
                    {t('Domain')}
                </Space>
            ),
            children: <Typography.Text ellipsis={{ tooltip: true }}>{dataProduct.domain.name}</Typography.Text>,
        },
        {
            key: 'type',
            label: (
                <Space>
                    <Icon component={getDataProductTypeIcon(dataProduct.type.icon_key)} />
                    {t('Type')}
                </Space>
            ),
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
        ...(AppConfig.isGovernanceEnabled()
            ? [
                  {
                      key: 'governance',
                      label: (
                          <Space>
                              <CheckCircleOutlined />
                              {t('Governance score')}
                          </Space>
                      ),
                      children: <GovernanceScore dataProductId={dataProduct.id} />,
                  },
              ]
            : []),
    ];

    const outputPortCount = (
        <Typography.Text strong>
            {t('{{count}} Output Ports', { count: outputPorts.length })}
            {outputPorts.length > 0 && ':'}
        </Typography.Text>
    );

    return (
        <>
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
                            {visibleOutputPorts.map((port) => {
                                const portInCart = cartOutputPortIds.includes(port.id);
                                return (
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
                                        <Button
                                            size="small"
                                            {...(portInCart ? IN_CART_BUTTON_PROPS : ADD_TO_CART_BUTTON_PROPS)}
                                            onClick={() => toggleOutputPort(port)}
                                            style={{ minWidth: CART_BUTTON_MIN_WIDTH }}
                                        >
                                            {portInCart ? t('In cart') : t('Add to cart')}
                                        </Button>
                                    </Flex>
                                );
                            })}
                            {hiddenOutputPorts.length > 0 && (
                                <Flex align="center" justify="space-between" gap="small">
                                    <Typography.Text type="secondary">
                                        {t('+{{count}} more', { count: hiddenOutputPorts.length })}
                                    </Typography.Text>
                                    <Button
                                        size="small"
                                        {...(hiddenInCartCount > 0 ? IN_CART_BUTTON_PROPS : ADD_TO_CART_BUTTON_PROPS)}
                                        onClick={() => setModal({})}
                                        style={{ minWidth: CART_BUTTON_MIN_WIDTH }}
                                    >
                                        {hiddenInCartCount > 0
                                            ? t('{{count}} in cart', { count: hiddenInCartCount })
                                            : t('Add to cart')}
                                    </Button>
                                </Flex>
                            )}
                        </Flex>
                    </Flex>
                </Flex>
            </Card>
            {modal && (
                <SelectOutputPortsModal
                    dataProduct={dataProduct}
                    preselectedOutputPortId={modal.preselectedOutputPortId}
                    onClose={() => setModal(undefined)}
                />
            )}
        </>
    );
}
