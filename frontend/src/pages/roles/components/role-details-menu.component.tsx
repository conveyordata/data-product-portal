import { DeleteOutlined, EditOutlined } from '@ant-design/icons';
import { Button, Flex, Tooltip } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { DeleteRoleModal } from '@/pages/roles/components/delete-role-modal.component';
import { ModifyRoleModal } from '@/pages/roles/components/modify-role-modal.component';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import type { Role } from '@/store/api/services/generated/authorizationRolesApi.ts';
import { Prototype } from '@/types/roles';
import { isElevated, isPrivilegedRole, privilegedLockReason } from '@/utils/admin.helper.ts';

type Props = {
    role: Role;
};
export function RoleDetailsMenu({ role }: Props) {
    const { t } = useTranslation();
    const [modifyModalOpen, setModifyModalOpen] = useState(false);
    const [deleteModalOpen, setDeleteModalOpen] = useState(false);

    const { data: admin } = useGetAdminElevationQuery();

    const lockedReason = privilegedLockReason(t, isElevated(admin), isPrivilegedRole(role));
    const locked = !!lockedReason;
    const mandatory = role.prototype !== Prototype.CUSTOM;

    return (
        <>
            <Flex vertical align="flex-start">
                <Tooltip title={lockedReason} placement="bottom">
                    <Button
                        type="text"
                        icon={<EditOutlined />}
                        onClick={() => setModifyModalOpen(true)}
                        disabled={locked}
                    >
                        {t('Modify')}
                    </Button>
                </Tooltip>
                <Tooltip
                    title={lockedReason ?? (mandatory ? t('This role is mandatory and cannot be deleted.') : undefined)}
                    placement="bottom"
                >
                    <Button
                        type="text"
                        icon={<DeleteOutlined />}
                        onClick={() => setDeleteModalOpen(true)}
                        disabled={locked || mandatory}
                        danger
                    >
                        {t('Delete')}
                    </Button>
                </Tooltip>
            </Flex>

            <ModifyRoleModal role={role} isOpen={modifyModalOpen} onClose={() => setModifyModalOpen(false)} />
            <DeleteRoleModal role={role} isOpen={deleteModalOpen} onClose={() => setDeleteModalOpen(false)} />
        </>
    );
}
