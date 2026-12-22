import { TeamOutlined, UserOutlined } from '@ant-design/icons';
import { Avatar, theme } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import type { IdentityGet } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';

type Props = {
    identity: IdentityGet;
};

function IdentityIcon({ icon }: { icon: ReactNode }) {
    const { token } = theme.useToken();
    return (
        <Avatar
            size={40}
            icon={icon}
            style={{
                flexShrink: 0,
                background: 'transparent',
                color: token.colorPrimary,
                border: `2px solid ${token.colorPrimary}`,
            }}
        />
    );
}

export function IdentityConsumerColumn({ identity }: Props) {
    const { t } = useTranslation();
    if (identity.type === 'user') {
        return (
            <TableCellAvatar
                icon={<IdentityIcon icon={<UserOutlined />} />}
                title={`${identity.first_name} ${identity.last_name}`}
                subtitle={identity.email}
            />
        );
    }
    return (
        <TableCellAvatar
            icon={<IdentityIcon icon={<TeamOutlined />} />}
            title={identity.display_name}
            subtitle={t('Group')}
        />
    );
}
