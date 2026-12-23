import { useTranslation } from 'react-i18next';
import GroupOutlinedIcon from '@/assets/icons/outline-icons/group-outline-icon.svg?react';
import UserOutlinedIcon from '@/assets/icons/outline-icons/user-outline-icon.svg?react';
import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component.tsx';
import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import type { IdentityGet } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';

type Props = {
    identity: IdentityGet;
};

export function IdentityConsumerColumn({ identity }: Props) {
    const { t } = useTranslation();
    if (identity.type === 'user') {
        return (
            <TableCellAvatar
                icon={<CustomSvgIconLoader iconComponent={UserOutlinedIcon} size="default" />}
                title={`${identity.first_name} ${identity.last_name}`}
                subtitle={identity.email}
            />
        );
    }
    return (
        <TableCellAvatar
            icon={<CustomSvgIconLoader iconComponent={GroupOutlinedIcon} size="default" />}
            title={identity.display_name}
            subtitle={t('Group')}
        />
    );
}
