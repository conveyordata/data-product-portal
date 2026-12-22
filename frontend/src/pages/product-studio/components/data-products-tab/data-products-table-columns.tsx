import { TeamOutlined } from '@ant-design/icons';
import { Badge, Popover, type TableColumnsType, Tag, Tooltip } from 'antd';
import type { TFunction } from 'i18next';
import { DataProductVisibilityIcon } from '@/components/data-products/data-product-visibility-icon.tsx';
import { TableCellItem } from '@/components/list/table-cell-item/table-cell-item.component.tsx';
import { AppConfig } from '@/config/app-config.ts';
import { GovernanceScore } from '@/pages/data-product/components/data-product-tabs/scorecard/governance-score.tsx';
import type {
    AbstractDataProductStatus,
    DataProductLifeCycle,
    DataProductType,
    Domain,
    GetDataProductsResponseItem,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { getDataProductTypeIcon } from '@/utils/data-product-type-icon.helper.ts';
import { getBadgeStatus, getStatusLabel } from '@/utils/status.helper.ts';
import { FilterSettings } from '@/utils/table-filter.helper.ts';
import { Sorter } from '@/utils/table-sorter.helper.ts';
import styles from './data-products-table-columns.module.scss';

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
            title: t('Status'),
            dataIndex: 'lifecycle',
            render: (lifecycle: DataProductLifeCycle) => {
                if (lifecycle !== null) {
                    return (
                        <Tag color={lifecycle.color || 'default'} className={styles.tag}>
                            {lifecycle.name}
                        </Tag>
                    );
                }
                return;
            },
            ...new FilterSettings(data, (dp) => (dp.lifecycle !== null ? dp.lifecycle.name : '')),
            sorter: sorter.stringSorter((dp) => (dp.lifecycle !== null ? dp.lifecycle.name : '')),
            width: AppConfig.isGovernanceEnabled() ? '11.5%' : '10%',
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
            title: t('Type'),
            dataIndex: 'type',
            render: (type: DataProductType) => {
                const icon = getDataProductTypeIcon(type.icon_key);
                return <TableCellItem reactSVGComponent={icon} text={type.name} />;
            },
            ellipsis: true,
            ...new FilterSettings(data, (dp) => dp.type.name),
            sorter: sorter.stringSorter((dp) => dp.type.name),
        },
        {
            title: t('Team'),
            dataIndex: 'user_count',
            render: (userCount: number) => {
                return <TableCellItem icon={<TeamOutlined />} text={t('{{count}} members', { count: userCount })} />;
            },
            sorter: sorter.numberSorter((dp) => dp.user_count),
        },
        {
            title: t('Consumes'),
            dataIndex: 'input_port_count',
            render: (outputPortCount: number) => {
                return <TableCellItem text={t('{{count}} Output Ports', { count: outputPortCount })} />;
            },
            sorter: sorter.numberSorter((dp) => dp.input_port_count),
        },
        {
            title: t('Produces'),
            dataIndex: 'technical_asset_count',
            render: (technicalAssetCount: number) => {
                return <TableCellItem text={t('{{count}} Technical Assets', { count: technicalAssetCount })} />;
            },
        },
        ...(AppConfig.isGovernanceEnabled()
            ? [
                  {
                      title: <Tooltip title={t('Governance score')}>{t('Score')}</Tooltip>,
                      key: 'governance',
                      width: 85,
                      render: (_: unknown, dataProduct: GetDataProductsResponseItem) => (
                          <GovernanceScore dataProductId={dataProduct.id} />
                      ),
                  },
              ]
            : []),
    ];
};
