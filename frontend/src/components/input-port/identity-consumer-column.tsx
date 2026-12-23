import { TeamOutlined, UserOutlined } from '@ant-design/icons';
import { theme } from 'antd';
import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import type { IdentityGet } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';

type Props = {
    identity: IdentityGet;
};

export function IdentityConsumerColumn({ identity }: Props) {
    const { token } = theme.useToken();
    const style = { color: token.colorLink };
    if (identity.type === 'user') {
        return (
            <TableCellAvatar
                icon={<UserOutlined style={style} />}
                title={`${identity.first_name} ${identity.last_name}`}
            />
        );
    }
    return <TableCellAvatar icon={<TeamOutlined style={style} />} title={identity.display_name} />;
}
