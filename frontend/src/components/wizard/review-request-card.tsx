import { Button, Card, Flex, Typography } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { acceptRequest, rejectRequest } from '@/components/pending-access-requests-modal/request-handlers.ts';
import { ReviewRequestModal } from '@/components/pending-access-requests-modal/review-request-modal.tsx';
import type { AssistantAction } from '@/store/api/services/generated/assistantApi.ts';
import { useGetUserPendingActionsQuery } from '@/store/api/services/generated/usersApi.ts';
import type { Request } from '@/types/request-types/request-types.tsx';
import { usePendingActionHandlers } from '@/utils/pending-request.helper.ts';

export function ReviewRequestCard({ action }: { action: AssistantAction }) {
    const { t } = useTranslation();
    const [open, setOpen] = useState(false);
    const { data: { pending_actions: pending = [] } = {}, isFetching } = useGetUserPendingActionsQuery();
    const handlers = usePendingActionHandlers();
    const request = (pending as Request[]).find(({ id }) => id === action.request_id);

    return (
        <Card size="small" title={action.title}>
            {request ? (
                <Flex justify="space-between" align="center" gap="small">
                    <Typography.Text type="secondary">{t('Waiting for your decision')}</Typography.Text>
                    <Button type="primary" onClick={() => setOpen(true)}>
                        {t('Review')}
                    </Button>
                </Flex>
            ) : (
                <Typography.Text type="secondary">
                    {isFetching ? t('Loading...') : t('This request is no longer waiting for your decision.')}
                </Typography.Text>
            )}
            {open && request && (
                <ReviewRequestModal
                    action={request}
                    open
                    onClose={() => setOpen(false)}
                    onAccept={(item, note) => acceptRequest(item, handlers, note)}
                    onReject={(item, note) => rejectRequest(item, handlers, note)}
                />
            )}
        </Card>
    );
}
