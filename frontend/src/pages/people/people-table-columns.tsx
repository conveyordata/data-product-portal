import { Button, Checkbox, Flex, Popconfirm, Select, type TableColumnsType, Tooltip } from 'antd';
import type { TFunction } from 'i18next';
import { TableCellItem } from '@/components/list/table-cell-item/table-cell-item.component.tsx';
import { DeactivatedTag } from '@/components/user-avatar/deactivated-tag.component.tsx';
import type { GlobalRoleAssignmentResponse } from '@/store/api/services/generated/authorizationRoleAssignmentsApi.ts';
import type { Role } from '@/store/api/services/generated/authorizationRolesApi.ts';
import { DecisionStatus, type GlobalRoleAssignment, Prototype } from '@/types/roles';
import {
    getIdentityDisplayName,
    getIdentitySecondaryLabel,
    getIdentityTypeLabel,
    type Identity,
} from '@/utils/identity.ts';
import { FilterSettings } from '@/utils/table-filter.helper.ts';
import { Sorter } from '@/utils/table-sorter.helper.ts';
import styles from './people-table.module.scss';

type SelectorProps = {
    role: GlobalRoleAssignment | null;
    options: { label: string; value: string }[];
    onChange: (value: string) => void;
    disabled?: boolean;
    disabledReason?: string;
};
function RoleSelector({ role, options, onChange, disabled = false, disabledReason }: SelectorProps) {
    return (
        <Tooltip title={disabledReason}>
            <Select
                className={styles.select}
                value={role && role.decision !== DecisionStatus.Approved ? null : (role?.role.id ?? '')}
                labelRender={({ label }) => label ?? role?.role.name}
                placeholder={role?.role.name}
                options={options}
                onChange={(value: string) => onChange(value)}
                disabled={disabled || !!disabledReason}
            />
        </Tooltip>
    );
}

export const getPeopleTableColumns = ({
    t,
    identities: data,
    assignments,
    canAssignRole,
    canDeleteRole,
    allRoles,
    onChange,
    changeCheckbox,
    isSaving,
    currentUserId,
    canDeactivateUser,
    canReactivateUser,
    onDeactivate,
    onReactivate,
}: {
    t: TFunction;
    identities: Identity[];
    assignments: GlobalRoleAssignmentResponse[];
    canAssignRole: boolean;
    canDeleteRole: boolean;
    allRoles: Role[];
    onChange: (identity_id: string, value: string, original: GlobalRoleAssignment | null) => void;
    changeCheckbox: (user_id: string, can_become_admin: boolean) => void;
    isSaving: boolean;
    currentUserId?: string;
    canDeactivateUser: boolean;
    canReactivateUser: boolean;
    onDeactivate: (user_id: string) => void;
    onReactivate: (user_id: string) => void;
}): TableColumnsType<Identity> => {
    const sorter = new Sorter<Identity>();
    const assignmentsByIdentity = new Map(assignments.map((assignment) => [assignment.identity.id, assignment]));
    const roleFor = (identity: Identity) => assignmentsByIdentity.get(identity.id) ?? null;
    const everyone = allRoles.find((role) => role.prototype === Prototype.EVERYONE);
    const options = allRoles.map((role) => ({
        label: role.name,
        value: role.prototype === Prototype.EVERYONE ? '' : role.id,
    }));

    const columns: TableColumnsType<Identity> = [
        {
            title: t('Id'),
            dataIndex: 'id',
            hidden: true,
        },
        {
            title: t('Name'),
            dataIndex: 'name',
            ellipsis: { showTitle: false },
            render: (_, record) => {
                return (
                    <Flex gap="small" align="center">
                        <TableCellItem text={getIdentityDisplayName(record)} />
                        {record.type === 'user' && <DeactivatedTag user={record} />}
                    </Flex>
                );
            },
            sorter: { compare: sorter.stringSorter(getIdentityDisplayName), multiple: 1 },
            defaultSortOrder: 'ascend',
            sortDirections: ['ascend', 'descend', 'ascend'],
        },
        {
            title: t('Identifier'),
            key: 'email_or_external_id',
            ellipsis: { showTitle: false },
            render: (_, identity) => {
                const text = getIdentitySecondaryLabel(identity);
                return <TableCellItem text={text} tooltip={{ content: text }} />;
            },
            sorter: {
                compare: sorter.stringSorter(getIdentitySecondaryLabel),
                multiple: 3,
            },
        },
        {
            title: t('Type'),
            key: 'type',
            width: '15%',
            render: (_, identity) => <TableCellItem text={getIdentityTypeLabel(identity, t)} />,
            ...new FilterSettings(data, (identity) => getIdentityTypeLabel(identity, t)),
            sorter: { compare: sorter.stringSorter((identity) => getIdentityTypeLabel(identity, t)), multiple: 4 },
        },
        {
            title: t('Global Role'),
            dataIndex: 'global_role',
            ellipsis: { showTitle: false },
            width: '15%',
            render: (_, identity) => {
                const role = roleFor(identity);
                let name = role?.role.name;
                if (role?.role.prototype === Prototype.ADMIN) {
                    name = everyone?.name;
                }
                if (canAssignRole) {
                    return (
                        <TableCellItem>
                            <RoleSelector
                                role={role}
                                onChange={(value: string) => onChange(identity.id, value, role)}
                                options={options}
                                disabled={isSaving}
                                disabledReason={
                                    role?.decision === DecisionStatus.Denied && !canDeleteRole
                                        ? t(
                                              'This role was previously rejected. You don’t have enough permission to modify it.',
                                          )
                                        : undefined
                                }
                            />
                        </TableCellItem>
                    );
                }
                return <TableCellItem text={name || everyone?.name} />;
            },
        },
    ];

    if (canAssignRole) {
        columns.push({
            title: t('Can become admin'),
            dataIndex: 'can_become_admin',
            ellipsis: { showTitle: false },
            width: 160,
            render: (_, user) => {
                if (user.type !== 'user') return null;
                return (
                    <Flex justify="center">
                        <Checkbox
                            checked={user.can_become_admin}
                            disabled={isSaving || (!!user.deactivated_at && !user.can_become_admin)}
                            onChange={(e) => changeCheckbox(user.id, e.target.checked)}
                        />
                    </Flex>
                );
            },
        });
    }

    if (canDeactivateUser || canReactivateUser) {
        columns.push({
            title: t('Actions'),
            key: 'actions',
            width: 130,
            render: (_, identity) => {
                if (identity.type !== 'user' || identity.id === currentUserId) return null;
                const name = getIdentityDisplayName(identity);
                if (identity.deactivated_at) {
                    return canReactivateUser ? (
                        <Popconfirm
                            title={t('Reactivate {{name}}', { name })}
                            description={t('{{name}} can sign in again with the roles they had before.', { name })}
                            onConfirm={() => onReactivate(identity.id)}
                            okText={t('Reactivate user')}
                            cancelText={t('Cancel')}
                            placement="leftTop"
                        >
                            <Button type="link" disabled={isSaving}>
                                {t('Reactivate')}
                            </Button>
                        </Popconfirm>
                    ) : null;
                }
                return canDeactivateUser ? (
                    <Popconfirm
                        title={t('Deactivate {{name}}', { name })}
                        description={t(
                            '{{name}} can no longer sign in. Their roles and history are kept, and you can reactivate them later.',
                            { name },
                        )}
                        onConfirm={() => onDeactivate(identity.id)}
                        okText={t('Deactivate user')}
                        okButtonProps={{ danger: true }}
                        cancelText={t('Cancel')}
                        placement="leftTop"
                    >
                        <Button type="link" disabled={isSaving}>
                            {t('Deactivate')}
                        </Button>
                    </Popconfirm>
                ) : null;
            },
        });
    }

    return columns;
};
