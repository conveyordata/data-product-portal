import { Badge, Popover, type TableColumnsType } from 'antd';
import type { TFunction } from 'i18next';
import { DataProductVisibilityIcon } from '@/components/data-products/data-product-visibility-icon.tsx';
import { TableCellItem } from '@/components/list/table-cell-item/table-cell-item.component.tsx';
import { AppConfig } from '@/config/app-config.ts';
import { GovernanceScore } from '@/pages/data-product/components/data-product-tabs/scorecard/governance-score.tsx';
import type {
    AbstractDataProductStatus,
    Domain,
    GetDataProductsResponseItem,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { getBadgeStatus, getStatusLabel } from '@/utils/status.helper.ts';
import { FilterSettings } from '@/utils/table-filter.helper.ts';
import { Sorter } from '@/utils/table-sorter.helper.ts';

const iconColumnWidth = 30;
export const getDataProductTableColumns = ({
    t,
    dataProducts: data,
}: {
    t: TFunction;
    dataProducts: GetDataProductsResponseItem[];
}): TableColumnsType<GetDataProductsResponseItem> => {
    const sorter = new Sorter<GetDataProductsResponseItem>();
    return [
        {
            title: t('Id'),
            dataIndex: 'id',
            hidden: true,
        },
        // This is an empty column to match to give a small indentation to the table and match the datasets table icon column
        {
            title: undefined,
            dataIndex: 'status',
            width: iconColumnWidth,
            render: (status: AbstractDataProductStatus) => {
                return (
                    <Popover content={getStatusLabel(t, status)} placement="top">
                        <TableCellItem icon={<Badge status={getBadgeStatus(status)} />} />
                    </Popover>
                );
            },
        },
        {
            title: t('Name'),
            dataIndex: 'name',
            ellipsis: {
                showTitle: false,
            },
            render: (name, { visibility }) => {
                return (
                    <TableCellItem text={name} tooltip={{ content: name }}>
                        <DataProductVisibilityIcon visibility={visibility} iconOnly />
                    </TableCellItem>
                );
            },
            sorter: sorter.stringSorter((dp) => dp.name),
            defaultSortOrder: 'ascend',
            width: AppConfig.isGovernanceEnabled() ? '19%' : '25%',
        },
        {
            title: t('Domain'),
            dataIndex: 'domain',
            render: (domain: Domain) => {
                return <TableCellItem text={domain.name} />;
            },
            ...new FilterSettings(data, (dp) => dp.domain.name),
            sorter: sorter.stringSorter((dp) => dp.domain.name),
        },
        {
            title: t('Consumes'),
            dataIndex: 'input_port_count',
            render: (outputPortCount: number) => {
                return <TableCellItem text={t('{{count}} Output Ports', { count: outputPortCount })} />;
            },
            sorter: sorter.numberSorter((dp) => dp.input_port_count),
        },
        ...(AppConfig.isGovernanceEnabled()
            ? [
                  {
                      title: t('Governance Score'),
                      key: 'governance',
                      width: 140,
                      render: (_: unknown, dataProduct: GetDataProductsResponseItem) => (
                          <GovernanceScore dataProductId={dataProduct.id} />
                      ),
                  },
              ]
            : []),
    ];
};
