import { UserOutlined } from '@ant-design/icons';
import { Avatar } from 'antd';
import type { User } from '@/store/api/services/generated/usersApi.ts';
import styles from './user-avatar.module.scss';

type Props = {
    user?: User;
    color?: string;
    size?: 'small' | 'default' | 'large';
};

export function UserAvatar({ user, color, size = 'default' }: Props) {
    const userInitials = user?.first_name?.charAt(0) + (user?.last_name ? user.last_name.charAt(0) : '');
    return (
        <Avatar
            size={size}
            className={styles.avatar}
            style={{ backgroundColor: color, opacity: user?.deactivated_at ? 0.4 : undefined }}
        >
            {userInitials || <UserOutlined />}
        </Avatar>
    );
}
