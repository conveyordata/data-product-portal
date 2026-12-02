import { CrownOutlined } from '@ant-design/icons';
import { usePostHog } from '@posthog/react';
import type { MenuProps } from 'antd';
import { useTranslation } from 'react-i18next';
import { PosthogEvents } from '@/constants/posthog.constants';
import {
    useBecomeAdminMutation,
    useCheckAccessQuery,
    useGetAdminElevationQuery,
    useRevokeAdminMutation,
} from '@/store/api/services/generated/authorizationApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';

const ELEVATION_MS = 10 * 60_000;

type MenuItem = Required<MenuProps>['items'][number];

export function useAdminMenuItem(): MenuItem {
    const { t } = useTranslation();
    const posthog = usePostHog();
    const [becomeAdmin, { isLoading: isBecomingAdmin }] = useBecomeAdminMutation();
    const [revokeAdmin, { isLoading: isRevokingAdmin }] = useRevokeAdminMutation();
    const { data: eligibility } = useCheckAccessQuery({ action: AuthorizationAction.GLOBAL__BECOME_ADMIN });
    const { data: admin } = useGetAdminElevationQuery();
    if (!admin || !eligibility) return null;
    const isTemporaryAdmin = admin.elevation === ElevationStatus.Temporary;

    if (admin.elevation === ElevationStatus.Permanent || !(isTemporaryAdmin || eligibility.allowed)) return null;

    const handleAdminAction = async () => {
        posthog.capture(
            isTemporaryAdmin ? PosthogEvents.ADMIN_PRIVILEGES_REVOKED : PosthogEvents.ADMIN_PRIVILEGES_GRANTED,
        );
        if (isTemporaryAdmin) {
            await revokeAdmin();
        } else {
            await becomeAdmin({ expiry: new Date(Date.now() + ELEVATION_MS).toISOString() });
        }
    };

    return {
        key: 'BecomeAdmin',
        icon: <CrownOutlined />,
        label: isTemporaryAdmin ? t('Remove admin privileges') : t('Gain temporary admin privileges'),
        disabled: isBecomingAdmin || isRevokingAdmin,
        onClick: handleAdminAction,
    };
}
