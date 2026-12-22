import { Button, Checkbox, Flex, Input, List, Modal, Typography } from 'antd';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
    EmptyState,
    emptyStateQueryProps,
    isAwaitingData,
    searchFilter,
} from '@/components/empty-state/empty-state.component.tsx';
import { TechnicalAssetOutlined } from '@/components/icons';
import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component';
import { AllowedConsumersLabel } from '@/components/technical-assets/allowed-consumers-label/allowed-consumers-label.component.tsx';
import { DATA_OUTPUTS_TABLE_PAGINATION } from '@/constants/table.constants';
import { useTablePagination } from '@/hooks/use-table-pagination';
import type { TechnicalAssetLink } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import {
    useApproveOutputPortTechnicalAssetLinkMutation,
    useGetDataProductTechnicalAssetsQuery,
    useLinkOutputPortToTechnicalAssetMutation,
} from '@/store/api/services/generated/dataProductsTechnicalAssetsApi.ts';
import { useGetPluginsQuery } from '@/store/api/services/generated/pluginsApi';
import { getConsumersCutOffDetail, isTechnicalAssetAllowsNoConsumersError } from '@/store/common/api-errors.ts';
import { dispatchMessage } from '@/utils/feedback.ts';
import {
    getAllowedConsumers,
    getTechnicalAssetIcon,
    technicalAssetAllowsConsumers,
} from '@/utils/technical-asset-type.helper.ts';

type Props = {
    onClose: () => void;
    dataProductId: string;
    datasetId: string;
    datasetName: string;
    existingLinks: TechnicalAssetLink[];
};

export function TechnicalAssetLinkModal({ onClose, dataProductId, datasetId, datasetName, existingLinks }: Props) {
    const { t } = useTranslation();
    const [selectedOutputs, setSelectedOutputs] = useState<Set<string>>(new Set());

    const [searchTerm, setSearchTerm] = useState('');
    const { data: { plugins } = {} } = useGetPluginsQuery();
    const [isLinking, setIsLinking] = useState(false);
    const [linkDatasets] = useLinkOutputPortToTechnicalAssetMutation();
    const [approveLink] = useApproveOutputPortTechnicalAssetLinkMutation();

    const technicalAssetsQuery = useGetDataProductTechnicalAssetsQuery(dataProductId, { skip: !dataProductId });
    const { currentData: { technical_assets: technicalAssets = [] } = {} } = technicalAssetsQuery;

    const existingLinkIds = useMemo(() => {
        return new Set(existingLinks.map((link) => link.technical_asset_id));
    }, [existingLinks]);

    const availableDataOutputs = useMemo(() => {
        return technicalAssets.filter((output) => !existingLinkIds.has(output.id));
    }, [technicalAssets, existingLinkIds]);

    const filteredDataOutputs = useMemo(() => {
        if (!searchTerm) return availableDataOutputs;
        return availableDataOutputs.filter(
            (output) =>
                output.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
                output.namespace.toLowerCase().includes(searchTerm.toLowerCase()),
        );
    }, [availableDataOutputs, searchTerm]);

    const selectableDataOutputs = useMemo(
        () =>
            plugins
                ? filteredDataOutputs.filter((output) =>
                      technicalAssetAllowsConsumers(output.configuration.name, plugins),
                  )
                : [],
        [filteredDataOutputs, plugins],
    );

    const allSelected = selectableDataOutputs.length > 0 && selectedOutputs.size === selectableDataOutputs.length;

    const { pagination, handleCurrentPageChange } = useTablePagination(filteredDataOutputs, {
        initialPagination: DATA_OUTPUTS_TABLE_PAGINATION,
    });

    const handleOutputToggle = (outputId: string) => {
        setSelectedOutputs((prev) => {
            const newSet = new Set(prev);
            if (newSet.has(outputId)) {
                newSet.delete(outputId);
            } else {
                newSet.add(outputId);
            }
            return newSet;
        });
    };

    const handleSelectAll = () => {
        if (allSelected) {
            setSelectedOutputs(new Set());
        } else {
            setSelectedOutputs(new Set(selectableDataOutputs.map((output) => output.id)));
        }
    };

    const handleSubmit = async () => {
        const outputIds = Array.from(selectedOutputs);
        setIsLinking(true);
        const results = await Promise.allSettled(
            outputIds.map(async (outputId) => {
                await linkDatasets({
                    dataProductId,
                    outputPortId: datasetId,
                    linkTechnicalAssetToOutputPortRequest: {
                        technical_asset_id: outputId,
                    },
                }).unwrap();
                await approveLink({
                    dataProductId,
                    outputPortId: datasetId,
                    approveLinkBetweenTechnicalAssetAndOutputPortRequest: {
                        technical_asset_id: outputId,
                    },
                }).unwrap();
            }),
        );
        setIsLinking(false);
        const failedIds = outputIds.filter((_, index) => results[index].status === 'rejected');
        const linkedCount = outputIds.length - failedIds.length;

        if (linkedCount > 0) {
            dispatchMessage({
                content: t('{{count}} Technical Assets linked successfully', { count: linkedCount }),
                type: 'success',
            });
        }

        const errors = results.flatMap((result) => (result.status === 'rejected' ? [result.reason] : []));
        if (errors.length === 0) {
            setSelectedOutputs(new Set());
            onClose();
            return;
        }

        setSelectedOutputs(new Set(failedIds));
        dispatchMessage({
            content:
                errors.map(getConsumersCutOffDetail).find(Boolean) ??
                (errors.some(isTechnicalAssetAllowsNoConsumersError)
                    ? t(
                          "You can't link these Technical Assets to an Output Port because one of their types allows no consumers",
                      )
                    : t('Failed to link Technical Assets')),
            type: 'error',
        });
    };

    return (
        <Modal
            title={t('Link Technical Assets to {{name}}', { name: datasetName })}
            open
            onCancel={onClose}
            width={600}
            footer={[
                <Button key="cancel" onClick={onClose}>
                    {t('Cancel')}
                </Button>,
                <Button
                    key="submit"
                    type="primary"
                    onClick={handleSubmit}
                    loading={isLinking}
                    disabled={selectedOutputs.size === 0}
                >
                    {t('Link {{count}} assets', { count: selectedOutputs.size })}
                </Button>,
            ]}
        >
            <Input.Search
                placeholder={t('Search Technical Assets')}
                allowClear
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
            />

            {filteredDataOutputs.length > 0 && (
                <Flex justify="space-between" align="center">
                    <Typography.Text type="secondary">
                        {t('{{count}} linkable Technical Assets', { count: selectableDataOutputs.length })}
                    </Typography.Text>
                    <Button
                        type="link"
                        onClick={handleSelectAll}
                        disabled={isLinking || selectableDataOutputs.length === 0}
                    >
                        {allSelected ? t('Deselect All') : t('Select All')}
                    </Button>
                </Flex>
            )}
            <List
                style={{ width: '100%' }}
                dataSource={filteredDataOutputs}
                loading={isAwaitingData(technicalAssetsQuery)}
                pagination={{
                    ...pagination,
                    size: 'small',
                    position: 'bottom',
                    showTotal: (total: number, range: [number, number]) =>
                        t('Showing {{range0}}-{{range1}} of {{count}} Technical Assets', {
                            range0: range[0],
                            range1: range[1],
                            count: total,
                        }),
                    onChange: handleCurrentPageChange,
                }}
                locale={{
                    emptyText: (
                        <EmptyState
                            size="small"
                            icon={<TechnicalAssetOutlined />}
                            title={t('No Technical Assets to link')}
                            description={t(
                                'Every Technical Asset on this Data Product is already linked, or none exist yet.',
                            )}
                            subject={t('Technical Assets')}
                            filter={searchFilter(searchTerm, setSearchTerm)}
                            {...emptyStateQueryProps(technicalAssetsQuery)}
                        />
                    ),
                }}
                renderItem={(output) => {
                    const allowsConsumers = technicalAssetAllowsConsumers(output.configuration.name, plugins);
                    return (
                        <List.Item data-cy="technical-asset-link-item">
                            <Flex align="center" gap="medium" style={{ width: '100%' }}>
                                <Checkbox
                                    checked={selectedOutputs.has(output.id)}
                                    disabled={isLinking || !plugins || !allowsConsumers}
                                    onChange={() => handleOutputToggle(output.id)}
                                />
                                <CustomSvgIconLoader
                                    iconComponent={getTechnicalAssetIcon(output.configuration.name, plugins)}
                                />
                                <Flex vertical style={{ flex: 1 }}>
                                    <Typography.Text strong disabled={!allowsConsumers}>
                                        {output.result_string}
                                    </Typography.Text>
                                    <Typography.Text type="secondary">{output.name}</Typography.Text>
                                    <AllowedConsumersLabel
                                        allowedConsumers={getAllowedConsumers(output.configuration.name, plugins)}
                                    />
                                </Flex>
                            </Flex>
                        </List.Item>
                    );
                }}
            />
        </Modal>
    );
}
