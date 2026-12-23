import type { TableColumnsType, TableProps } from 'antd';
import { useCallback, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { EmptyStateFilter, EmptyStateQuery } from '@/components/empty-state/empty-state.component.tsx';
import { DataProductOutlined } from '@/components/icons';
import { DEFAULT_EXPIRING_SOON_THRESHOLD_DAYS } from '@/components/input-port/access-status.tsx';
import { ListTable } from '@/components/list-table/list-table.component.tsx';
import { acceptRequest, rejectRequest } from '@/components/pending-access-requests-modal/request-handlers.ts';
import { ReviewRequestModal } from '@/components/pending-access-requests-modal/review-request-modal.tsx';
import { DEFAULT_TABLE_PAGINATION } from '@/constants/table.constants.ts';
import { useTablePagination } from '@/hooks/use-table-pagination.tsx';
import type { DataProductInputPort } from '@/pages/output-port/components/dataset-tabs/consumers-tab/consumers-tab.tsx';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { useGetExpiringSoonThresholdQuery } from '@/store/api/services/generated/configurationAccessDurationsApi.ts';
import {
    useRenewOutputPortAsInputPortMutation,
    useRevokeOutputPortAsInputPortMutation,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { useGetUserPendingActionsQuery } from '@/store/api/services/generated/usersApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';
import { dispatchMessage } from '@/utils/feedback.ts';
import { usePendingActionHandlers } from '@/utils/pending-request.helper.ts';
import styles from './consumers-table.module.scss';
import { getConsumerColumns } from './consumers-table-columns.tsx';

type Props = {
    dataProductId: string;
    outputPortId: string;
    dataProducts: DataProductInputPort[];
    showAccessMode: boolean;
    query: EmptyStateQuery;
    filter?: EmptyStateFilter;
};

export function ConsumersTable({ outputPortId, dataProductId, dataProducts, showAccessMode, query, filter }: Props) {
    const { t } = useTranslation();
    const [revokeOutputPortAsInputPort, { isLoading: isRevokingOutputPortAsInputPort }] =
        useRevokeOutputPortAsInputPortMutation();
    const [renewOutputPortAsInputPort, { isLoading: isRenewingOutputPortAsInputPort }] =
        useRenewOutputPortAsInputPortMutation();
    const { data: expiringSoonThreshold } = useGetExpiringSoonThresholdQuery();

    const [reviewingOutputPortInputPortId, setReviewingOutputPortInputPortId] = useState<string | null>(null);

    const { data: { pending_actions } = {} } = useGetUserPendingActionsQuery();
    const handlers = usePendingActionHandlers();

    const reviewingPendingAction = pending_actions?.find(
        (action) => 'input_port' in action && action.input_port.id === reviewingOutputPortInputPortId,
    );

    const { isApprovingDataProductLink, isRejectingDataProductLink: isRejectingDataProductLinkFromHandler } =
        usePendingActionHandlers();

    const { data: approve_access } = useCheckAccessQuery(
        {
            resource: outputPortId,
            action: AuthorizationAction.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
        },
        { skip: !outputPortId },
    );
    const { data: revoke_access } = useCheckAccessQuery(
        {
            resource: outputPortId,
            action: AuthorizationAction.OUTPUT_PORT__REVOKE_DATAPRODUCT_ACCESS,
        },
        { skip: !outputPortId },
    );
    const canApprove = approve_access?.allowed || false;
    const canRevoke = revoke_access?.allowed || false;

    const { pagination, handlePaginationChange } = useTablePagination(dataProducts, {
        initialPagination: DEFAULT_TABLE_PAGINATION,
    });

    const onChange: TableProps<DataProductInputPort>['onChange'] = (pagination) => {
        handlePaginationChange(pagination);
    };

    const handleRevokeInputPort = useCallback(
        async (consumingDataProductName: string, consumingDataProductId: string) => {
            try {
                await revokeOutputPortAsInputPort({
                    outputPortId: outputPortId,
                    dataProductId,
                    revokeOutputPortAsInputPortRequest: {
                        consuming_data_product_id: consumingDataProductId,
                    },
                }).unwrap();
                dispatchMessage({
                    content: t('Access to Output Port has been revoked for {{name}}', {
                        name: consumingDataProductName,
                    }),
                    type: 'success',
                });
            } catch (_error) {
                dispatchMessage({
                    content: t('Failed to revoke access to Output Port'),
                    type: 'error',
                });
            }
        },
        [outputPortId, dataProductId, revokeOutputPortAsInputPort, t],
    );

    const handleRenewInputPort = useCallback(
        async (consumingDataProductName: string, consumingDataProductId: string) => {
            try {
                await renewOutputPortAsInputPort({
                    outputPortId: outputPortId,
                    dataProductId,
                    renewOutputPortAsInputPortRequest: {
                        consuming_data_product_id: consumingDataProductId,
                    },
                }).unwrap();
                dispatchMessage({
                    content: t('Access to Output Port has been renewed for {{name}}', {
                        name: consumingDataProductName,
                    }),
                    type: 'success',
                });
            } catch (_error) {
                dispatchMessage({
                    content: t('Failed to renew access to Output Port'),
                    type: 'error',
                });
            }
        },
        [outputPortId, dataProductId, renewOutputPortAsInputPort, t],
    );

    const columns: TableColumnsType<DataProductInputPort> = useMemo(() => {
        return getConsumerColumns({
            t,
            outputPortId,
            dataProductLinks: dataProducts,
            showAccessMode,
            onRevokeInputPort: handleRevokeInputPort,
            onRenewInputPort: handleRenewInputPort,
            isLoading:
                isRevokingOutputPortAsInputPort ||
                isRenewingOutputPortAsInputPort ||
                isApprovingDataProductLink ||
                isRejectingDataProductLinkFromHandler,
            expiringSoonThresholdDays: expiringSoonThreshold?.days ?? DEFAULT_EXPIRING_SOON_THRESHOLD_DAYS,
            canApprove: canApprove,
            canRevoke: canRevoke,
            setReviewingOutputPortInputPortId,
        });
    }, [
        t,
        outputPortId,
        dataProducts,
        showAccessMode,
        handleRevokeInputPort,
        handleRenewInputPort,
        isApprovingDataProductLink,
        isRevokingOutputPortAsInputPort,
        isRenewingOutputPortAsInputPort,
        expiringSoonThreshold,
        canApprove,
        canRevoke,
        isRejectingDataProductLinkFromHandler,
    ]);

    return (
        <>
            <ListTable<DataProductInputPort>
                query={query}
                dataSource={dataProducts}
                columns={columns}
                subject={t('Consuming Data Products')}
                emptyState={{
                    icon: <DataProductOutlined />,
                    title: t('No Consuming Data Products yet'),
                    description: t('Data Products that are granted access to this Output Port appear here.'),
                }}
                onChange={onChange}
                filter={filter}
                rowKey={({ id }) => id}
                pagination={{
                    ...pagination,
                    placement: ['topEnd'],
                    size: 'small',
                    showTotal: (total, range) =>
                        t('Showing {{range0}}-{{range1}} of {{count}} Data Products', {
                            range0: range[0],
                            range1: range[1],
                            count: total,
                        }),
                    className: styles.pagination,
                }}
                size="small"
            />
            {
                <ReviewRequestModal
                    action={reviewingPendingAction}
                    open={reviewingPendingAction !== null}
                    onClose={() => setReviewingOutputPortInputPortId(null)}
                    onAccept={(action, decisionNote) => acceptRequest(action, handlers, decisionNote)}
                    onReject={(action, decisionNote) => rejectRequest(action, handlers, decisionNote)}
                />
            }
        </>
    );
}
