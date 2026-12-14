import { usePostHog } from '@posthog/react';
import { Button, Tooltip } from 'antd';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { useDomainsAllowing } from '@/hooks/use-domains-allowing.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';
import { ApplicationPaths } from '@/types/navigation.ts';

export function CreateDataProductButton() {
    const { t } = useTranslation();
    const posthog = usePostHog();
    const navigate = useNavigate();
    const { canCreate, blockedReason } = useDomainsAllowing(AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT);

    const button = (
        <Button
            type="primary"
            disabled={!canCreate}
            onClick={() => {
                posthog.capture(PosthogEvents.CREATE_DATA_PRODUCT_STARTED);
                navigate(ApplicationPaths.DataProductNew);
            }}
        >
            {t('Create Data Product')}
        </Button>
    );
    if (canCreate) {
        return button;
    }
    return (
        <Tooltip title={blockedReason} trigger={['hover', 'focus']}>
            {/* biome-ignore lint/a11y/useSemanticElements: a disabled button can't take focus, so this wrapper stands in for it; a <button> can't nest one */}
            <span role="button" aria-disabled="true" aria-description={blockedReason} tabIndex={0}>
                {button}
            </span>
        </Tooltip>
    );
}
