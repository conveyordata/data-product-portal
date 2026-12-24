import { Button, Flex, Popconfirm, type TableColumnsType } from 'antd';
import type { TFunction } from 'i18next';

import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component.tsx';
import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import { AllowedConsumersLabel } from '@/components/technical-assets/allowed-consumers-label/allowed-consumers-label.component.tsx';
import type { TechnicalAssetLink } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import type { UiElementMetadataResponse } from '@/store/api/services/generated/pluginsApi';
import { createDataOutputIdPath } from '@/types/navigation.ts';
import { getAllowedConsumers, getTechnicalAssetIcon } from '@/utils/technical-asset-type.helper.ts';

type Props = {
    t: TFunction;
    plugins?: UiElementMetadataResponse[];
    onRemoveDataOutputDatasetLink: (data_outputId: string, name: string) => void;
    isLoading?: boolean;
    canRevoke?: boolean;
};

export const getDatasetDataProductsColumns = ({
    t,
    plugins,
    onRemoveDataOutputDatasetLink,
    isLoading,
    canRevoke,
}: Props): TableColumnsType<TechnicalAssetLink> => {
    return [
        {
            title: t('Id'),
            dataIndex: 'id',
            hidden: true,
        },
        {
            title: t('Technical Asset name'),
            dataIndex: 'name',
            render: (_, { technical_asset }) => {
                return (
                    <Flex vertical>
                        <TableCellAvatar
                            popover={{ title: technical_asset.name, content: technical_asset.description }}
                            linkTo={createDataOutputIdPath(technical_asset.id, technical_asset.owner_id)}
                            icon={
                                <CustomSvgIconLoader
                                    iconComponent={getTechnicalAssetIcon(technical_asset.configuration.name, plugins)}
                                    size="default"
                                />
                            }
                            title={technical_asset.name}
                        />
                        <AllowedConsumersLabel
                            allowedConsumers={getAllowedConsumers(technical_asset.configuration.name, plugins)}
                        />
                    </Flex>
                );
            },
            width: '100%',
        },
        {
            title: t('Actions'),
            key: 'action',
            hidden: !canRevoke,
            render: (_, { technical_asset, technical_asset_id }) => (
                <Popconfirm
                    title={t('Revoke Technical Asset Access')}
                    description={t('Are you sure you want to revoke access from Technical Asset {{name}}?', {
                        name: technical_asset.name,
                    })}
                    onConfirm={() => onRemoveDataOutputDatasetLink(technical_asset_id, technical_asset.name)}
                    placement="leftTop"
                    okText={t('Confirm')}
                    cancelText={t('Cancel')}
                    okButtonProps={{ loading: isLoading }}
                    autoAdjustOverflow={true}
                >
                    <Button loading={isLoading} disabled={isLoading} type="link">
                        {t('Revoke Access')}
                    </Button>
                </Popconfirm>
            ),
        },
    ];
};
