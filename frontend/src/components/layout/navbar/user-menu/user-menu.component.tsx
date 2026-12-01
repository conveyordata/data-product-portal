import { LogoutOutlined, UserOutlined, UserSwitchOutlined } from '@ant-design/icons';
import { Badge, Dropdown, Flex, type MenuProps, Typography, theme } from 'antd';
import type { TFunction } from 'i18next';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from 'react-oidc-context';
import { useSelector } from 'react-redux';

import { CartButton } from '@/components/cart/cart-button.component.tsx';
import { Notifications } from '@/components/notifications/notifications';
import { UserAvatar } from '@/components/user-avatar/user-avatar.component';
import { AppConfig } from '@/config/app-config.ts';
import { useAdminMenuItem } from '@/hooks/use-admin-menu-item.tsx';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import {
    type AdminElevationResponse,
    useGetAdminElevationQuery,
} from '@/store/api/services/generated/authorizationApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { temporaryExpiry } from '@/utils/admin.helper.ts';
import { DownloadCLIButton } from '../cli-download/cli-download-button.component';
import { SwitchUserModal } from './switch-user-modal.component';
import { useReloadWhenAdminEnds } from './use-reload-when-admin-ends';

const { Text } = Typography;
const cognitoLogoutParams = AppConfig.getOidcCognitoLogoutParams();
const isAuthDisabled = !AppConfig.isOidcEnabled();

type MenuItem = Required<MenuProps>['items'][number];

export function UserMenu() {
    const { t } = useTranslation();
    const { signoutRedirect } = useAuth();
    const user = useSelector(selectCurrentUser);
    const {
        token: { colorErrorBorder, colorPrimary },
    } = theme.useToken();
    const { data: admin } = useGetAdminElevationQuery();
    useReloadWhenAdminEnds();
    const adminItem = useAdminMenuItem({ onAdminAction: () => window.location.reload() });
    const [isSwitchUserOpen, setIsSwitchUserOpen] = useState(false);

    const handleLogout = async () => {
        if (isAuthDisabled) {
            return;
        }

        try {
            await signoutRedirect({
                extraQueryParams: {
                    ...cognitoLogoutParams,
                },
            });
        } catch (e) {
            console.error('Failed to logout', e);
        }
    };

    const userItem = (): MenuItem => ({
        key: 'UserInfo',
        icon: <UserOutlined style={{ cursor: 'default' }} />,
        style: { cursor: 'default' },
        label: (
            <Text
                style={{ maxWidth: '20em' }}
                ellipsis={{
                    tooltip: {
                        title: `${user?.first_name} ${user?.last_name}`,
                        styles: { root: { maxWidth: 'fit-content' } },
                    },
                }}
            >
                {user?.first_name} {user?.last_name}
            </Text>
        ),
    });

    const switchUserItem: MenuItem | undefined = isAuthDisabled
        ? {
              key: 'SwitchUser',
              icon: <UserSwitchOutlined />,
              label: t('Switch user'),
              onClick: () => setIsSwitchUserOpen(true),
          }
        : undefined;

    const signOutItem: MenuItem = {
        key: 'SignOut',
        icon: <LogoutOutlined />,
        label: t('Sign out'),
        onClick: handleLogout,
    };

    const items = [userItem(), switchUserItem, adminItem, signOutItem].filter(Boolean) as MenuItem[];

    return (
        <Flex gap="medium" align="center">
            <Notifications />
            <CartButton />
            <DownloadCLIButton />
            <Flex align="center" gap="small">
                <Dropdown
                    menu={{ items }}
                    placement="bottomRight"
                    arrow={{ pointAtCenter: true }}
                    mouseLeaveDelay={0.3}
                >
                    {
                        <Badge
                            count={adminBadge(t, admin)}
                            showZero={false}
                            color={colorPrimary}
                            style={{ fontSize: 10 }}
                            size="small"
                            offset={[-50, 0]}
                        >
                            <UserAvatar user={user} color={colorErrorBorder} />
                        </Badge>
                    }
                </Dropdown>
            </Flex>
            <SwitchUserModal
                isOpen={isSwitchUserOpen}
                onClose={() => setIsSwitchUserOpen(false)}
                onSelect={() => setIsSwitchUserOpen(false)}
            />
        </Flex>
    );
}

function adminBadge(t: TFunction, admin: AdminElevationResponse | undefined): string | undefined {
    if (admin?.elevation === ElevationStatus.Permanent) {
        return t('Permanent Admin');
    }
    const expiry = temporaryExpiry(admin);
    if (!expiry) {
        return undefined;
    }
    return t('Admin powers until {{time}}', {
        time: expiry.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' }),
    });
}
