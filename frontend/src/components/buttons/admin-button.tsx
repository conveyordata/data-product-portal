import { CrownOutlined } from '@ant-design/icons';
import { usePostHog } from '@posthog/react';
import type { MenuProps } from 'antd';
import { useTranslation } from 'react-i18next';
import { PosthogEvents } from '@/constants/posthog.constants';
import { useCheckAccessQuery, useIsAdminQuery } from '@/store/api/services/generated/authorizationApi.ts';
import {
    useBecomeAdminMutation,
    useRevokeAdminMutation,
} from '@/store/api/services/generated/authorizationRoleAssignmentsApi.ts';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';

type Props = {
    onAdminAction?: () => void;
};

export function AdminButton({ onAdminAction }: Props): Required<MenuProps>['items'][number] {
    const { t } = useTranslation();
    const posthog = usePostHog();
    const [becomeAdmin] = useBecomeAdminMutation();
    const [revokeAdmin] = useRevokeAdminMutation();
    const { data: eligibility } = useCheckAccessQuery({ action: AuthorizationAction.GLOBAL__BECOME_ADMIN });
    const { data: admin } = useIsAdminQuery();
    const isTemporaryAdmin = admin?.elevation === ElevationStatus.Temporary;

    if (admin?.elevation === ElevationStatus.Permanent || !(isTemporaryAdmin || eligibility?.allowed)) return null;

    const handleAdminAction = async () => {
        if (isTemporaryAdmin) {
            posthog.capture(PosthogEvents.ADMIN_PRIVILEGES_REVOKED);
            // Revoke admin access
            await revokeAdmin().unwrap();

            onAdminAction?.();
            return;
        }
        posthog.capture(PosthogEvents.ADMIN_PRIVILEGES_GRANTED);
        const expiry = new Date();
        expiry.setMinutes(expiry.getMinutes() + 10); // expire 10 minutes from now
        await becomeAdmin({
            expiry: expiry.toISOString(),
        }).unwrap();
        onAdminAction?.();
    };

    return {
        key: 'BecomeAdmin',
        icon: <CrownOutlined />,
        label: isTemporaryAdmin ? t('Remove admin privileges') : t('Gain temporary admin privileges'),
        onClick: handleAdminAction,
    };
}
