import { Badge, Button, Flex, Popconfirm, type TableColumnsType } from 'antd';
import type { TFunction } from 'i18next';
import AccessMode from '@/components/access-modes/access-mode.component.tsx';
import EllipsisParagraph from '@/components/ellipsis-paragraph/ellipsis-paragraph.component.tsx';
import { canRenewAccess, ExpiryDate, IsExpiringSoonTag, RenewalTag } from '@/components/input-port/access-status.tsx';
import { ConsumerColumn } from '@/components/input-port/consumer-column.tsx';
import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import {
    InputPortStatus,
    type OutputPortInputPort,
    RenewalStatus,
    type RevokeOutputPortAsInputPortRequest,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { getIdentityDisplayName } from '@/utils/identity.ts';
import { getInputPortStatusBadgeStatus, getInputPortStatusLabel } from '@/utils/status.helper.ts';
import { FilterSettings } from '@/utils/table-filter.helper';
import { Sorter } from '@/utils/table-sorter.helper';
import { consumerName, consumerType, revokeRequestFor } from '../../consumer.ts';

type Props = {
    t: TFunction;
    outputPortId: string;
    dataProductLinks: OutputPortInputPort[];
    showAccessMode: boolean;
    onRevokeInputPort: (name: string, request: RevokeOutputPortAsInputPortRequest) => void;
    onRenewInputPort: (name: string, consumingDataProductId: string) => void;
    isLoading?: boolean;
    expiringSoonThresholdDays: number;
    canApprove?: boolean;
    canRevoke?: boolean;
    setReviewingOutputPortInputPortId: (id: string) => void;
};

export const getConsumerColumns = ({
    t,
    dataProductLinks,
    showAccessMode,
    onRevokeInputPort,
    onRenewInputPort,
    canApprove,
    canRevoke,
    setReviewingOutputPortInputPortId,
    isLoading,
    expiringSoonThresholdDays,
}: Props): TableColumnsType<OutputPortInputPort> => {
    const sorter = new Sorter<OutputPortInputPort>();
    return [
        {
            title: t('Id'),
            dataIndex: 'id',
            hidden: true,
        },
        {
            title: t('Name'),
            dataIndex: 'name',
            width: '18%',
            render: (
                _,
                {
                    consuming_identity,
                    consuming_abstract_data_product,
                    consuming_abstract_data_product_id,
                    current_request,
                },
            ) => {
                if (consuming_identity) {
                    return <TableCellAvatar title={getIdentityDisplayName(consuming_identity)} />;
                }
                return (
                    consuming_abstract_data_product &&
                    consuming_abstract_data_product_id && (
                        <ConsumerColumn
                            requestedBy={current_request.requested_by}
                            consumingAbstractDataProductId={consuming_abstract_data_product_id}
                            consumingAbstractDataProduct={consuming_abstract_data_product}
                        />
                    )
                );
            },
            sorter: sorter.stringSorter(consumerName),
            defaultSortOrder: 'ascend',
        },
        {
            title: t('Type'),
            dataIndex: 'type',
            width: '10%',
            render: (_, inputPort) => consumerType(t, inputPort),
            ...new FilterSettings(dataProductLinks, (inputPort) => consumerType(t, inputPort)),
            sorter: sorter.stringSorter((inputPort) => consumerType(t, inputPort)),
        },
        {
            title: t('Status'),
            dataIndex: 'status',
            width: '12%',
            render: (_, { status, renewal_status, current_request }) => (
                <Flex vertical align="flex-start" gap="small">
                    <Badge status={getInputPortStatusBadgeStatus(status)} text={getInputPortStatusLabel(t, status)} />
                    <RenewalTag renewalStatus={renewal_status} />
                    <IsExpiringSoonTag
                        status={status}
                        validUntil={current_request.valid_until}
                        renewalStatus={renewal_status}
                    />
                </Flex>
            ),
            ...new FilterSettings(dataProductLinks, (dpl) => getInputPortStatusLabel(t, dpl.status)),
            sorter: sorter.stringSorter((dpl) => getInputPortStatusLabel(t, dpl.status)),
        },
        {
            title: t('Business justification'),
            dataIndex: ['current_request', 'justification'],
            width: '20%',
            render: (_, { current_request }) => <EllipsisParagraph text={current_request.justification} rows={2} />,
        },
        {
            title: t('Access mode'),
            dataIndex: ['current_request', 'access_mode'],
            width: '10%',
            hidden: !showAccessMode,
            render: (_, { current_request }) => <AccessMode accessMode={current_request.access_mode} />,
        },
        {
            title: t('Expiry date'),
            dataIndex: ['current_request', 'valid_until'],
            width: '13%',
            render: (_, { status, current_request }) => (
                <ExpiryDate status={status} validUntil={current_request.valid_until} />
            ),
        },
        {
            title: t('Decision note'),
            width: '21%',
            dataIndex: ['current_request', 'decision_note'],
            render: (_, { current_request }) => <EllipsisParagraph text={current_request.decision_note} rows={2} />,
        },
        {
            title: t('Actions'),
            key: 'action',
            hidden: !canApprove && !canRevoke,
            fixed: 'right',
            width: 1,
            render: (_, inputPort) => {
                const {
                    consuming_abstract_data_product_id: consuming_data_product_id,
                    status,
                    renewal_status,
                    current_request,
                    id,
                } = inputPort;
                const name = consumerName(inputPort);
                const showReview =
                    (status === InputPortStatus.Pending || renewal_status === RenewalStatus.Pending) &&
                    (canApprove || canRevoke);
                const showRevoke = status === InputPortStatus.Approved;
                const showRenew =
                    !!consuming_data_product_id &&
                    canRenewAccess(status, current_request.valid_until, renewal_status, expiringSoonThresholdDays);

                return (
                    <Flex gap="small" wrap>
                        {showReview && (
                            <Button type="link" onClick={() => setReviewingOutputPortInputPortId(id)}>
                                {t('Review Access Request')}
                            </Button>
                        )}
                        {showRenew && (
                            <Popconfirm
                                title={t('Renew Access')}
                                description={t('Are you sure you want to renew access for {{name}}?', { name })}
                                onConfirm={() =>
                                    consuming_data_product_id && onRenewInputPort(name, consuming_data_product_id)
                                }
                                placement="leftTop"
                                okText={t('Confirm')}
                                cancelText={t('Cancel')}
                                okButtonProps={{ loading: isLoading }}
                                autoAdjustOverflow={true}
                            >
                                <Button type="link" loading={isLoading} disabled={isLoading || !canApprove}>
                                    {t('Renew Access')}
                                </Button>
                            </Popconfirm>
                        )}
                        {showRevoke && (
                            <Popconfirm
                                title={t('Revoke Access')}
                                description={t('Are you sure you want to revoke access for {{name}}?', { name })}
                                onConfirm={() => onRevokeInputPort(name, revokeRequestFor(inputPort))}
                                placement="leftTop"
                                okText={t('Confirm')}
                                cancelText={t('Cancel')}
                                okButtonProps={{ loading: isLoading }}
                                autoAdjustOverflow={true}
                            >
                                <Button type="link" loading={isLoading} disabled={isLoading || !canRevoke}>
                                    {t('Revoke Access')}
                                </Button>
                            </Popconfirm>
                        )}
                    </Flex>
                );
            },
        },
    ];
};
