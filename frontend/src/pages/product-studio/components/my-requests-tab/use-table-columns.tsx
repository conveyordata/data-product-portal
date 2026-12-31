import { Badge, Space, theme } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import EllipsisParagraph from '@/components/ellipsis-paragraph/ellipsis-paragraph.component.tsx';
import { UserAvatarWithEmail } from '@/components/user-avatar/user-avatar-with-email.component.tsx';
import { CancelMyRequest } from '@/pages/product-studio/components/my-requests-tab/cancel-my-request.tsx';
import type { TableRow } from '@/pages/product-studio/components/requests/request-utils.ts';
import { RequestType_InputPort } from '@/types/request-types/request-types.tsx';
import { InputPortRequestDecision } from '@/types/roles';
import { formatDate } from '@/utils/date.helper.ts';
import { getDecisionStatusBadgeStatus, getDecisionStatusLabel } from '@/utils/status.helper.ts';

export function useTableColumns(): ColumnsType<TableRow> {
    const { t } = useTranslation();
    const { useToken } = theme;
    const { token } = useToken();

    const secondaryColor = token.colorPrimary;

    return useMemo(
        () => [
            {
                title: t('Decision'),
                dataIndex: 'decision',
                key: 'decision',
                width: 130,
                render: (_, { decision, revokedAt }: TableRow) => (
                    <Badge
                        status={getDecisionStatusBadgeStatus(decision, revokedAt)}
                        text={getDecisionStatusLabel(t, decision, revokedAt)}
                    />
                ),
            },
            {
                title: t('Decided by'),
                dataIndex: 'decidedBy',
                key: 'decidedBy',
                sorter: (a, b) => a.decidedBy?.email.localeCompare(b.decidedBy?.email || '') || 0,
                render: (decidedBy) => {
                    if (decidedBy == null) {
                        return null;
                    }
                    return (
                        <Space size="small">
                            <UserAvatarWithEmail user={decidedBy} color={secondaryColor} />
                        </Space>
                    );
                },
            },
            {
                title: t('Decision note'),
                dataIndex: 'decisionNote',
                render: (_, { decisionNote }) => <EllipsisParagraph text={decisionNote} />,
            },
            {
                title: t('Access Requested'),
                dataIndex: 'description',
                key: 'description',
                sorter: (a, b) => a.description.localeCompare(b.description),
                render: (_: string, record: TableRow) => record.description,
            },
            {
                title: t('Date'),
                dataIndex: 'date',
                key: 'date',
                sorter: (a, b) => new Date(a.date).getTime() - new Date(b.date).getTime(),
                defaultSortOrder: 'descend',
                render: (date: string) => formatDate(date),
            },
            {
                title: t('Actions'),
                key: 'action',
                width: 1,
                render: (_, { pendingAction }: TableRow) =>
                    pendingAction.request_type === RequestType_InputPort &&
                    pendingAction.decision === InputPortRequestDecision.Pending && (
                        <CancelMyRequest inputPort={pendingAction.input_port} />
                    ),
            },
        ],
        [t, secondaryColor],
    );
}
