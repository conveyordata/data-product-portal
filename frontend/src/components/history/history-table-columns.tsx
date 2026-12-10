import { Flex, type TableColumnsType } from 'antd';
import type { TFunction } from 'i18next';
import { DeactivatedTag } from '@/components/user-avatar/deactivated-tag.component.tsx';
import type { GetEventHistoryResponseItem } from '@/store/api/services/generated/dataProductsApi.ts';
import type { EventReferenceEntity } from '@/types/events/event-reference-entity';
import { DateFormat, formatDateFromISOString } from '@/utils/date.helper';
import { HistoryTableEventName } from './history-table-event-name';

export interface HistoryColumnsProps {
    t: TFunction;
    resourceId: string;
    type: EventReferenceEntity;
}

export const getHistoryColumns = ({
    t,
    resourceId,
    type,
}: HistoryColumnsProps): TableColumnsType<GetEventHistoryResponseItem> => [
    {
        title: t('Event description'),
        key: 'Detail',
        render: (record: GetEventHistoryResponseItem) => {
            return <HistoryTableEventName record={record} resourceId={resourceId} type={type} />;
        },
    },
    {
        title: t('Executed by'),
        dataIndex: 'actor',
        key: 'actor',
        width: '25%',
        render: (
            actor: { email: string; deactivated_at?: string | null } | null | undefined,
            record: GetEventHistoryResponseItem,
        ) =>
            actor ? (
                <Flex gap="small" align="center">
                    {actor.email}
                    <DeactivatedTag user={actor} />
                </Flex>
            ) : (
                (record.deleted_actor_identifier ?? '')
            ),
    },
    {
        title: t('Timestamp'),
        dataIndex: 'created_on',
        key: 'created_on',
        width: '20%',
        render: (created_on: string) => formatDateFromISOString(created_on, DateFormat.DD_MMM_YYYY_HH_MM),
    },
];
