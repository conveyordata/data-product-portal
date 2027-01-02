import { Button, Flex, Input } from 'antd';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { InputPortTable } from '@/components/abstract-data-products/input-port-tab/components/input-port-table/input-port-table.component.tsx';
import { type EmptyStateQuery, searchFilter } from '@/components/empty-state/empty-state.component.tsx';
import type { AbstractDataProductInputPort as InputPort } from '@/store/api/services/generated/dataProductsApi.ts';
import { ApplicationPaths } from '@/types/navigation.ts';

type Props = {
    canRequestAccess: boolean;
    canRemoveAccess: boolean;
    query: EmptyStateQuery;
    handleCancel: (outputPortId: string) => Promise<void>;
    handleRevoke: (outputPortId: string) => Promise<void>;
    handleRenew: (outputPortId: string) => Promise<void>;
    onShopForNewData?: () => void;
    inputPorts: InputPort[];
};

function filterInputPorts(input_ports: InputPort[], searchTerm: string) {
    return (
        input_ports.filter(
            (input_port) =>
                input_port?.output_port?.name?.toLowerCase()?.includes(searchTerm?.toLowerCase()) ||
                input_port?.output_port?.description?.toLowerCase()?.includes(searchTerm?.toLowerCase()),
        ) ?? []
    );
}

export function InputPortTab({
    query,
    inputPorts,
    canRequestAccess,
    handleCancel,
    handleRevoke,
    handleRenew,
    onShopForNewData,
    canRemoveAccess,
}: Props) {
    const { t } = useTranslation();
    const [searchTerm, setSearchTerm] = useState<string>('');
    const filteredDatasets = useMemo(() => {
        return filterInputPorts(inputPorts, searchTerm);
    }, [inputPorts, searchTerm]);

    return (
        <Flex vertical gap="medium">
            <Flex gap="small">
                <Input.Search
                    placeholder={t('Filter by name')}
                    allowClear
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                />
                <Link
                    to={ApplicationPaths.Marketplace}
                    onClick={(event) => {
                        if (!canRequestAccess) {
                            event.preventDefault();
                            return;
                        }
                        onShopForNewData?.();
                    }}
                >
                    <Button disabled={!canRequestAccess} type="primary">
                        {t('Shop for new data')}
                    </Button>
                </Link>
            </Flex>
            <InputPortTable
                query={query}
                inputPorts={filteredDatasets}
                showAccessMode={inputPorts.some(({ current_request }) => current_request.access_mode)}
                handleCancel={handleCancel}
                handleRevoke={handleRevoke}
                handleRenew={handleRenew}
                canRemoveAccess={canRemoveAccess}
                canRequestAccess={canRequestAccess}
                filter={searchFilter(searchTerm, setSearchTerm)}
            />
        </Flex>
    );
}
