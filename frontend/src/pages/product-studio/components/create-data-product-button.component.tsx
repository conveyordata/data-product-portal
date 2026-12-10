import { usePostHog } from '@posthog/react';
import { Button, Tooltip } from 'antd';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { useDomainsAllowing } from '@/hooks/use-domains-allowing.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';
import { ApplicationPaths } from '@/types/navigation.ts';

export function CreateDataProductButton() {
    const { t } = useTranslation();
    const posthog = usePostHog();
    const { canCreate, blockedReason } = useDomainsAllowing(AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT);

    if (!canCreate) {
        return (
            <Tooltip title={blockedReason}>
                <Button type="primary" disabled>
                    {t('Create Data Product')}
                </Button>
            </Tooltip>
        );
    }
    return (
        <Link
            to={ApplicationPaths.DataProductNew}
            onClick={() => posthog.capture(PosthogEvents.CREATE_DATA_PRODUCT_STARTED)}
        >
            <Button type="primary">{t('Create Data Product')}</Button>
        </Link>
    );
}
