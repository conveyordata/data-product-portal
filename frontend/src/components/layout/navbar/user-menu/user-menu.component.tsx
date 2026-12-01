import { LogoutOutlined, UserOutlined, UserSwitchOutlined } from '@ant-design/icons';
import { Badge, Dropdown, Flex, type MenuProps, Typography, theme } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from 'react-oidc-context';
import { useSelector } from 'react-redux';

import { AdminButton } from '@/components/buttons/admin-button.tsx';
import { CartButton } from '@/components/cart/cart-button.component.tsx';
import { Notifications } from '@/components/notifications/notifications';
import { UserAvatar } from '@/components/user-avatar/user-avatar.component';
import { AppConfig } from '@/config/app-config.ts';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import { useGetAdminElevationQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { parseUTCString } from '@/utils/date.helper.ts';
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

    const items = [
        userItem(),
        switchUserItem,
        AdminButton({ onAdminAction: () => window.location.reload() }),
        signOutItem,
    ].filter(Boolean) as MenuItem[];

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
                            count={
                                admin?.elevation === ElevationStatus.Permanent
                                    ? t('Permanent Admin')
                                    : admin?.elevation === ElevationStatus.Temporary && admin.expiry
                                      ? t('Admin powers until ') +
                                        parseUTCString(admin.expiry).toLocaleTimeString(undefined, {
                                            hour: '2-digit',
                                            minute: '2-digit',
                                        })
                                      : 0
                            }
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
