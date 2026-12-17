import { InboxOutlined } from '@ant-design/icons';
import { Flex, Input } from 'antd';
import { parseAsString, useQueryState } from 'nuqs';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { searchFilter } from '@/components/empty-state/empty-state.component.tsx';
import { ListTable } from '@/components/list-table/list-table.component.tsx';
import { acceptRequest, rejectRequest } from '@/components/pending-access-requests-modal/request-handlers.ts';
import { ReviewRequestModal } from '@/components/pending-access-requests-modal/review-request-modal.tsx';
import { useAssistantAction } from '@/components/wizard/use-assistant-action.ts';
import { useTablePagination } from '@/hooks/use-table-pagination.tsx';
import { useTableColumns } from '@/pages/product-studio/components/pending-access-requests-tab/use-table-columns.tsx';
import { type TableRow, transformToTableRow } from '@/pages/product-studio/components/requests/request-utils.ts';
import { filterBySearch } from '@/pages/product-studio/components/requests/requests-search.ts';
import { Kind } from '@/store/api/services/generated/assistantApi.ts';
import { useGetUserPendingActionsQuery } from '@/store/api/services/generated/usersApi.ts';
import type { Request } from '@/types/request-types/request-types.tsx';
import { usePendingActionHandlers } from '@/utils/pending-request.helper.ts';

export function PendingAccessRequestsTab() {
    const { t } = useTranslation();
    const [searchTerm, setSearchTerm] = useQueryState('search', parseAsString.withDefault(''));

    const pendingRequestsQuery = useGetUserPendingActionsQuery();
    const { data: { pending_actions: pendingRequests = [] } = {} } = pendingRequestsQuery;
    const [reviewingAction, setReviewingAction] = useState<Request | null>(null);
    const { pagination, handlePaginationChange } = useTablePagination([]);
    const handlers = usePendingActionHandlers();
    const [assistant, assistantDone] = useAssistantAction(Kind.ReviewRequest);

    useEffect(() => {
        const request = (pendingRequests as Request[]).find(({ id }) => id === assistant?.request_id);
        if (!request) return;
        setReviewingAction(request);
        assistantDone();
    }, [assistant, assistantDone, pendingRequests]);

    const tableData: TableRow[] = useMemo(() => {
        return filterBySearch(pendingRequests, searchTerm).map(transformToTableRow);
    }, [pendingRequests, searchTerm]);

    const handleAccept = (action: Request, decisionNote?: string) => acceptRequest(action, handlers, decisionNote);
    const handleReject = (action: Request, decisionNote?: string) => rejectRequest(action, handlers, decisionNote);
    const handleReview = (action: Request) => setReviewingAction(action);

    const columns = useTableColumns({ onReview: handleReview });

    return (
        <Flex vertical gap="small">
            {/* Toolbar with segmented controls and search */}
            <Input.Search
                placeholder={t('Search requests...')}
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                style={{ maxWidth: 400 }}
                allowClear
            />
            <ListTable
                query={pendingRequestsQuery}
                dataSource={tableData}
                columns={columns}
                subject={t('pending requests')}
                emptyState={{
                    icon: <InboxOutlined />,
                    title: t('Nothing to review'),
                    description: t(
                        'When someone requests access to a Data Product or Output Port you own, it appears here for you to approve or deny.',
                    ),
                }}
                filter={searchFilter(searchTerm, setSearchTerm)}
                size="small"
                onRow={() => ({ 'data-cy': 'pending-request-row' }) as React.HTMLAttributes<HTMLElement>}
                pagination={{
                    ...pagination,
                    onChange: (page, pageSize) => {
                        handlePaginationChange({ current: page, pageSize });
                    },
                }}
            />
            <ReviewRequestModal
                action={reviewingAction}
                open={reviewingAction !== null}
                onClose={() => setReviewingAction(null)}
                onAccept={handleAccept}
                onReject={handleReject}
            />
        </Flex>
    );
}
