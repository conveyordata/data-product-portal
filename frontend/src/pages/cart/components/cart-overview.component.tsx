import { DeleteOutlined, WarningTwoTone } from '@ant-design/icons';
import {
    Button,
    Card,
    Collapse,
    Descriptions,
    Flex,
    Select,
    Skeleton,
    Space,
    Tag,
    Tooltip,
    Typography,
    theme,
} from 'antd';
import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { Link } from 'react-router';
import { AllowedConsumersLabel } from '@/components/technical-assets/allowed-consumers-label/allowed-consumers-label.component.tsx';
import { DeactivatedTag } from '@/components/user-avatar/deactivated-tag.component.tsx';
import { useCartOverlapCheck } from '@/pages/cart/hooks/use-cart-overlap-check.ts';
import { useAppDispatch } from '@/store';
import type { GetOutputPortsResponseItem } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import {
    type DataProductChoiceOptions,
    removeOutputPortFromCart,
    selectAccessModeForOutputPortInCart,
    selectCartOutputPorts,
} from '@/store/features/cart/cart-slice.ts';
import { createDataProductIdPath } from '@/types/navigation.ts';
import { useGetDataProductOwners } from '@/utils/data-product-role.helper.ts';
import { getIdentityDisplayName, getIdentitySecondaryLabel } from '@/utils/identity.ts';
import { OutputPortAccessDuration } from './output-port-access-duration';

type CartOverviewItemProps = {
    outputPort: GetOutputPortsResponseItem;
};

function CartOverviewItem({ outputPort }: CartOverviewItemProps) {
    const { t } = useTranslation();
    const dispatch = useAppDispatch();
    const dataProductOwners = useGetDataProductOwners(outputPort.data_product_id);
    const cartOutputPorts = useSelector(selectCartOutputPorts);

    const selectedAccessMode = useMemo(
        () =>
            outputPort.access_modes.find(
                (accessMode) =>
                    accessMode.id === cartOutputPorts.find((port) => port.outputPortId === outputPort.id)?.accessModeId,
            ),
        [cartOutputPorts, outputPort],
    );

    const renderOwners = () => {
        if (!dataProductOwners || dataProductOwners.length === 0)
            return <Typography.Text>{t('There are no owners')}</Typography.Text>;

        let maxVisible = 2;
        if (dataProductOwners.length > maxVisible) {
            //We want to show at max 2 owners, but if we have more than 2, we show only 1, and show +x more
            maxVisible = 1;
        }
        const visibleOwners = dataProductOwners.slice(0, maxVisible);
        const remainingCount = dataProductOwners.length - maxVisible;

        return (
            <Space size="small" wrap>
                {visibleOwners.map((owner) => (
                    <Tooltip
                        key={owner.id}
                        title={`${getIdentityDisplayName(owner)} (${getIdentitySecondaryLabel(owner)})`}
                    >
                        <Tag>{owner.type === 'user' ? owner.email : getIdentityDisplayName(owner)}</Tag>
                        {owner.type === 'user' && <DeactivatedTag user={owner} />}
                    </Tooltip>
                ))}
                {remainingCount > 0 && (
                    <Tooltip
                        title={
                            <Space orientation="vertical" size="small">
                                {dataProductOwners.slice(maxVisible).map((owner) => (
                                    <span key={owner.id}>
                                        {getIdentityDisplayName(owner)} ({getIdentitySecondaryLabel(owner)})
                                    </span>
                                ))}
                            </Space>
                        }
                    >
                        <Tag style={{ cursor: 'pointer' }}>+{remainingCount} more</Tag>
                    </Tooltip>
                )}
            </Space>
        );
    };
    return (
        <Descriptions
            column={1}
            size="small"
            items={[
                {
                    key: 'data product',
                    label: <Typography.Text strong>{t('Data Product')}</Typography.Text>,
                    children: (
                        <Link to={createDataProductIdPath(outputPort.data_product_id)} target="_blank">
                            <Typography.Text>{outputPort.data_product_name}</Typography.Text>
                        </Link>
                    ),
                },
                {
                    key: 'owner',
                    label: <Typography.Text strong>{t('Owner')}</Typography.Text>,
                    children: renderOwners(),
                },
                {
                    key: 'allowedConsumers',
                    label: <Typography.Text strong>{t('Allowed Consumers')}</Typography.Text>,
                    children: (
                        <AllowedConsumersLabel allowedConsumers={outputPort.allowed_consumers} asField hideName />
                    ),
                },
                ...(outputPort.access_modes.length > 0
                    ? [
                          {
                              key: 'accessMode',
                              label: <Typography.Text strong>{t('Access mode')}</Typography.Text>,
                              children: (
                                  <Select
                                      size="small"
                                      style={{ width: '100%' }}
                                      value={selectedAccessMode?.id}
                                      placeholder={t('Select access mode')}
                                      options={outputPort.access_modes.map((accessMode) => ({
                                          value: accessMode.id,
                                          label: (
                                              <Tooltip title={accessMode.description || undefined}>
                                                  <span>{accessMode.name}</span>
                                              </Tooltip>
                                          ),
                                      }))}
                                      onChange={(accessModeId) => {
                                          dispatch(
                                              selectAccessModeForOutputPortInCart({
                                                  outputPortId: outputPort.id,
                                                  accessModeId,
                                              }),
                                          );
                                      }}
                                  />
                              ),
                          },
                      ]
                    : []),
            ]}
        />
    );
}

type CartOverviewWarningProps = {
    outputPort: GetOutputPortsResponseItem;
    overlapping?: boolean;
    selectedDataProductId?: string;
    warning?: string;
};
const CartOverviewWarning = ({ outputPort, overlapping, selectedDataProductId, warning }: CartOverviewWarningProps) => {
    const { token } = theme.useToken();
    const { t } = useTranslation();

    const warningTooltip = useMemo(() => {
        if (warning) {
            return warning;
        }
        if (selectedDataProductId === outputPort.data_product_id) {
            return t('You can not request access to your own Output Ports');
        }
        if (overlapping) {
            return t('The selected Data Product already has access, or an access request open for this Output Port');
        }
        return null;
    }, [selectedDataProductId, outputPort.data_product_id, overlapping, warning, t]);
    if (warningTooltip === null) {
        return null;
    }
    return (
        <Tooltip title={warningTooltip}>
            <WarningTwoTone twoToneColor={token.colorWarning} />
        </Tooltip>
    );
};

type CartOverviewProps = {
    cartOutputPorts?: GetOutputPortsResponseItem[];
    loading?: boolean;
    selectedDataProductId?: string;
    selectedExplorationId?: string;
    dataProductTypeChoice: DataProductChoiceOptions | null;
    warnings: Record<string, string>;
};

export const CartOverview = ({
    cartOutputPorts,
    loading,
    selectedDataProductId,
    selectedExplorationId,
    dataProductTypeChoice,
    warnings,
}: CartOverviewProps) => {
    const { t } = useTranslation();
    const dispatch = useAppDispatch();
    const removeFromCart = (datasetId: string) => {
        dispatch(removeOutputPortFromCart({ outputPortId: datasetId }));
    };
    const { overlappingOutputPortIds } = useCartOverlapCheck({ selectedDataProductId, selectedExplorationId });

    return (
        <Card title={<Typography.Title level={3}>{t('Cart summary')}</Typography.Title>}>
            {loading ? (
                <Skeleton active />
            ) : (
                <Collapse
                    accordion
                    items={cartOutputPorts?.map((outputPort) => {
                        return {
                            label: (
                                <Flex vertical gap="small" align="flex-start">
                                    <Typography.Text>{outputPort.name}</Typography.Text>
                                    {dataProductTypeChoice && (
                                        <OutputPortAccessDuration
                                            outputPort={outputPort}
                                            dataProductTypeChoice={dataProductTypeChoice}
                                        />
                                    )}
                                </Flex>
                            ),
                            styles: { header: { alignItems: 'center' } },
                            children: <CartOverviewItem outputPort={outputPort} />,
                            extra: (
                                <Space size="small" align="center">
                                    <CartOverviewWarning
                                        outputPort={outputPort}
                                        overlapping={overlappingOutputPortIds?.includes(outputPort.id)}
                                        selectedDataProductId={selectedDataProductId}
                                        warning={warnings[outputPort.id]}
                                    />
                                    <Button
                                        type="text"
                                        icon={<DeleteOutlined />}
                                        danger
                                        size="small"
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            removeFromCart(outputPort.id);
                                        }}
                                    />
                                </Space>
                            ),
                        };
                    })}
                />
            )}
        </Card>
    );
};
