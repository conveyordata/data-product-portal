import { Flex, Input, Radio, type RadioChangeEvent } from 'antd';
import { parseAsString, parseAsStringEnum, useQueryState } from 'nuqs';
import { useCallback, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import { hasFailed } from '@/components/empty-state/empty-state.component.tsx';
import { RoleFilter } from '@/components/filters/role-filter.component.tsx';
import { DataProductOutlined } from '@/components/icons';
import { ListTable } from '@/components/list-table/list-table.component.tsx';
import { CreateDataProductButton } from '@/pages/product-studio/components/create-data-product-button.component.tsx';
import { getDataProductTableColumns } from '@/pages/product-studio/components/data-products-tab/data-products-table-columns.tsx';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import {
    AssignmentFilter,
    type GetDataProductsResponseItem,
    useGetDataProductsQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { createDataProductIdPath } from '@/types/navigation.ts';
import styles from './data-products-tab.module.scss';

function filterDataProducts(dataProducts: GetDataProductsResponseItem[], searchTerm?: string) {
    if (!searchTerm) {
        return dataProducts;
    }
    return dataProducts.filter((dataProduct) => dataProduct.name.toLowerCase().includes(searchTerm.toLowerCase()));
}

function filterDataProductsByRoles(dataProducts: GetDataProductsResponseItem[], selectedProductIds: string[]) {
    if (!selectedProductIds.length) {
        return dataProducts;
    }

    return dataProducts.filter((dataProduct) => {
        return selectedProductIds.includes(dataProduct.id);
    });
}

export function DataProductsTab() {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const currentUser = useSelector(selectCurrentUser);

    const [searchTerm, setSearchTerm] = useQueryState('dp-search', parseAsString.withDefault(''));
    const [assignmentFilter, setAssignmentFilter] = useQueryState(
        'dp-assignmentFilter',
        parseAsStringEnum<AssignmentFilter>(Object.values(AssignmentFilter)).withDefault(AssignmentFilter.OnlyAssigned),
    );
    const [selectedRoles, setSelectedRoles] = useState<string[]>([]);
    const [selectedProductIds, setSelectedProductIds] = useState<string[]>([]);

    const dataProductsQuery = useGetDataProductsQuery(assignmentFilter, {
        skip: !currentUser,
    });
    const { data: { data_products: dataProducts = [] } = {} } = dataProductsQuery;

    const onSearch = useCallback(
        (e: React.ChangeEvent<HTMLInputElement>) => {
            setSearchTerm(e.target.value || null);
        },
        [setSearchTerm],
    );

    const filteredDataProducts = useMemo(() => {
        let filtered = filterDataProducts(dataProducts, searchTerm || undefined);
        filtered = filterDataProductsByRoles(filtered, selectedProductIds);
        return filtered;
    }, [dataProducts, searchTerm, selectedProductIds]);

    const columns = useMemo(
        () => getDataProductTableColumns({ t, dataProducts: filteredDataProducts }),
        [t, filteredDataProducts],
    );

    const navigateToDataProduct = (dataProductId: string) => {
        navigate(createDataProductIdPath(dataProductId));
    };

    const handleRoleChange = (selected: { productIds: string[]; roles: string[] }) => {
        setSelectedProductIds(selected.productIds);
        setSelectedRoles(selected.roles);
    };

    const handleShowAllChange = (e: RadioChangeEvent) => {
        setAssignmentFilter(e.target.value);
        // Reset role filter when switching between views
        setSelectedProductIds([]);
        setSelectedRoles([]);
    };

    const hasOtherFilters = selectedProductIds.length > 0;
    const isFiltered = Boolean(searchTerm) || hasOtherFilters;
    const clearFilters = () => {
        setSearchTerm(null);
        setSelectedProductIds([]);
        setSelectedRoles([]);
    };

    return (
        <Flex vertical gap="small">
            {/* Search and Actions */}
            <Flex justify="space-between" align="center">
                <Flex gap="medium" flex={1} align="center">
                    <Input.Search
                        placeholder={t('Search Data Products by name')}
                        value={searchTerm ?? ''}
                        onChange={onSearch}
                        allowClear
                        style={{ maxWidth: 400 }}
                    />
                    <Radio.Group value={assignmentFilter} onChange={handleShowAllChange} optionType="button">
                        <Radio.Button value={AssignmentFilter.OnlyAssigned}>{t('My Data Products')}</Radio.Button>
                        <Radio.Button value={AssignmentFilter.All}>{t('All Data Products')}</Radio.Button>
                    </Radio.Group>
                    {assignmentFilter === AssignmentFilter.OnlyAssigned && (
                        <RoleFilter
                            mode="data_products"
                            selectedRoles={selectedRoles}
                            onRoleChange={handleRoleChange}
                        />
                    )}
                </Flex>
                {(filteredDataProducts.length > 0 || isFiltered || hasFailed(dataProductsQuery)) && (
                    <CreateDataProductButton />
                )}
            </Flex>

            {/* Table */}
            <ListTable<GetDataProductsResponseItem>
                query={dataProductsQuery}
                dataSource={filteredDataProducts}
                columns={columns}
                subject={t('Data Products')}
                emptyState={{
                    icon: <DataProductOutlined />,
                    title: t('No Data Products yet'),
                    description: t(
                        'Create a Data Product to start publishing data your organisation can find and use.',
                    ),
                    action: <CreateDataProductButton />,
                }}
                filter={{ hasOtherFilters, searchTerm, onClear: clearFilters }}
                onRow={(record) => ({
                    onClick: () => navigateToDataProduct(record.id),
                })}
                rowClassName={styles.row}
                pagination={{
                    size: 'small',
                    showTotal: (total, range) =>
                        t('Showing {{range0}}-{{range1}} of {{count}} Data Products', {
                            range0: range[0],
                            range1: range[1],
                            count: total,
                        }),
                }}
                rowKey={(record) => record.id}
                rowHoverable
                size="small"
            />
        </Flex>
    );
}
