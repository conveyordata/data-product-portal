import { Badge, Flex, type TableColumnsType } from 'antd';
import type { TFunction } from 'i18next';

import outputPortOutlineIcon from '@/assets/icons/outline-icons/output-port-outline-icon.svg?react';
import { InputPortActionButton } from '@/components/abstract-data-products/input-port-tab/components/input-port-table/input-port-action-button.component.tsx';
import AccessMode from '@/components/access-modes/access-mode.component.tsx';
import { NewAnnouncementsTag } from '@/components/announcements/new-announcements-tag.tsx';
import EllipsisParagraph from '@/components/ellipsis-paragraph/ellipsis-paragraph.component.tsx';
import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component.tsx';
import { ExpiryDate, IsExpiringSoonTag, RenewalTag } from '@/components/input-port/access-status.tsx';
import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import { OutputPortPopoverTitle } from '@/components/output-ports/output-port-popover-title/output-port-popover-title.tsx';
import { OutputPortTitle } from '@/components/output-ports/output-port-title/output-port-title.tsx';
import {
    type AbstractDataProductInputPort as InputPort,
    InputPortStatus,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { createMarketplaceOutputPortPath } from '@/types/navigation.ts';
import { getInputPortStatusBadgeStatus, getInputPortStatusLabel } from '@/utils/status.helper.ts';
import { FilterSettings } from '@/utils/table-filter.helper.ts';
import { Sorter } from '@/utils/table-sorter.helper.ts';

type Props = {
    t: TFunction;
    canRemoveAccess: boolean;
    canRequestAccess: boolean;
    handleCancel: (outputPortId: string) => Promise<void>;
    handleRevoke: (outputPortId: string) => Promise<void>;
    handleRenew: (outputPortId: string) => Promise<void>;
    inputPorts: InputPort[];
    showAccessMode: boolean;
};
export const getDataProductDatasetsColumns = ({
    t,
    canRemoveAccess,
    canRequestAccess,
    handleCancel,
    handleRevoke,
    handleRenew,
    inputPorts,
    showAccessMode,
}: Props): TableColumnsType<InputPort> => {
    const sorter = new Sorter<InputPort>();
    return [
        {
            title: t('Id'),
            dataIndex: 'id',
            hidden: true,
        },
        {
            title: t('Name'),
            dataIndex: 'name',
            width: '22%',
            render: (_, { output_port, status }) => {
                const isDatasetRequestApproved = status === InputPortStatus.Approved;
                const popoverTitle = (
                    <OutputPortPopoverTitle
                        name={output_port.name}
                        accessType={output_port.access_type}
                        isApproved={isDatasetRequestApproved}
                    />
                );
                return (
                    <Flex vertical align="flex-start" gap="small">
                        <TableCellAvatar
                            popover={{ title: popoverTitle, content: output_port.description }}
                            linkTo={createMarketplaceOutputPortPath(output_port.id, output_port.data_product_id)}
                            icon={<CustomSvgIconLoader iconComponent={outputPortOutlineIcon} />}
                            title={<OutputPortTitle name={output_port.name} accessType={output_port.access_type} />}
                        />
                        {isDatasetRequestApproved && (
                            <NewAnnouncementsTag
                                outputPortId={output_port.id}
                                dataProductId={output_port.data_product_id}
                            />
                        )}
                    </Flex>
                );
            },
            sorter: sorter.stringSorter((input_port) => input_port.output_port.name),
            defaultSortOrder: 'ascend',
        },
        {
            title: t('Status'),
            dataIndex: 'status',
            width: '18%',
            render: (_, { status, renewal_status, current_request }) => (
                <Flex vertical align="flex-start" gap="small">
                    <Badge status={getInputPortStatusBadgeStatus(status)} text={getInputPortStatusLabel(t, status)} />
                    <RenewalTag renewalStatus={renewal_status} />
                    <IsExpiringSoonTag
                        status={status}
                        validUntil={current_request.valid_until}
                        renewalStatus={renewal_status}
                    />
                </Flex>
            ),
            ...new FilterSettings(inputPorts, (input_port) => getInputPortStatusLabel(t, input_port.status)),
            sorter: sorter.stringSorter((input_port) => getInputPortStatusLabel(t, input_port.status)),
        },
        {
            title: t('Business justification'),
            dataIndex: ['current_request', 'justification'],
            width: '25%',
            render: (_, { current_request }) => <EllipsisParagraph text={current_request.justification} />,
        },
        {
            title: t('Access mode'),
            dataIndex: ['current_request', 'access_mode'],
            width: '10%',
            hidden: !showAccessMode,
            render: (_, { current_request }) => <AccessMode accessMode={current_request.access_mode} />,
        },
        {
            title: t('Expiry date'),
            dataIndex: ['current_request', 'valid_until'],
            width: '12%',
            render: (_, { status, current_request }) => (
                <ExpiryDate status={status} validUntil={current_request.valid_until} />
            ),
        },
        {
            title: t('Decision note'),
            dataIndex: ['current_request', 'decision_note'],
            render: (_, { current_request }) => <EllipsisParagraph text={current_request.decision_note} />,
        },
        {
            title: t('Actions'),
            key: 'action',
            render: (_, { output_port, status, current_request, renewal_status }) => {
                return (
                    <InputPortActionButton
                        output_port={output_port}
                        canRemoveAccess={canRemoveAccess}
                        canRequestAccess={canRequestAccess}
                        handleCancel={handleCancel}
                        handleRevoke={handleRevoke}
                        handleRenew={handleRenew}
                        status={status}
                        validUntil={current_request.valid_until}
                        renewalStatus={renewal_status}
                    />
                );
            },
            fixed: 'right',
            width: 1,
        },
    ];
};
