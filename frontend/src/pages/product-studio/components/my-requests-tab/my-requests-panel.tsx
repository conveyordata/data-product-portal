import { CarryOutOutlined } from '@ant-design/icons';
import { Button, Flex, Input, Radio } from 'antd';
import { parseAsBoolean, parseAsString, useQueryState } from 'nuqs';
import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import { searchFilter } from '@/components/empty-state/empty-state.component.tsx';
import { ListTable } from '@/components/list-table/list-table.component.tsx';
import { useTablePagination } from '@/hooks/use-table-pagination.tsx';
import { useTableColumns } from '@/pages/product-studio/components/my-requests-tab/use-table-columns.tsx';
import { type TableRow, transformToTableRow } from '@/pages/product-studio/components/requests/request-utils.ts';
import { filterBySearch } from '@/pages/product-studio/components/requests/requests-search.ts';
import { useGetUserRequestsQuery } from '@/store/api/services/generated/usersApi.ts';

export function MyRequestsTab() {
    const { t } = useTranslation();
    const [searchTerm, setSearchTerm] = useQueryState('search', parseAsString.withDefault(''));
    const [openRequestsOnly, setOpenRequestsOnly] = useQueryState('openRequestsOnly', parseAsBoolean.withDefault(true));
    const requestsQuery = useGetUserRequestsQuery(openRequestsOnly);
    const { data: { my_requests: myRequests = [] } = {} } = requestsQuery;
    const { pagination, handlePaginationChange } = useTablePagination([]);

    const tableData: TableRow[] = useMemo(() => {
        return filterBySearch(myRequests, searchTerm).map(transformToTableRow);
    }, [myRequests, searchTerm]);

    const columns = useTableColumns();

    return (
        <Flex vertical gap="small">
            <Flex gap="small" align="center">
                <Input.Search
                    placeholder={t('Search requests...')}
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    style={{ maxWidth: 400 }}
                    allowClear
                />
                <Radio.Group
                    value={openRequestsOnly}
                    onChange={(e) => setOpenRequestsOnly(e.target.value)}
                    optionType="button"
                >
                    <Radio.Button value={true}>{t('Open requests')}</Radio.Button>
                    <Radio.Button value={false}>{t('All requests')}</Radio.Button>
                </Radio.Group>
            </Flex>
            <ListTable
                query={requestsQuery}
                dataSource={tableData}
                columns={columns}
                subject={t('requests')}
                emptyState={
                    openRequestsOnly
                        ? {
                              icon: <CarryOutOutlined />,
                              title: t('No open requests'),
                              description: t('Access you request appears here until someone decides on it.'),
                              action: (
                                  <Button onClick={() => setOpenRequestsOnly(false)}>{t('Show all requests')}</Button>
                              ),
                          }
                        : {
                              icon: <CarryOutOutlined />,
                              title: t('No requests yet'),
                              description: t(
                                  'Access you request to Output Ports appears here, together with the decision on it.',
                              ),
                          }
                }
                filter={searchFilter(searchTerm, setSearchTerm)}
                size="small"
                pagination={{
                    ...pagination,
                    onChange: (page, pageSize) => {
                        handlePaginationChange({ current: page, pageSize });
                    },
                }}
            />
        </Flex>
    );
}
