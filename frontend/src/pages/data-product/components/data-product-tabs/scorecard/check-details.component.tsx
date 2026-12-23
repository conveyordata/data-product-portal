import { Flex, Typography } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { CheckReason, type GovernanceCheckResponse } from '@/store/api/services/generated/dataProductsApi.ts';
import type { GovernanceCheckLabels } from '@/utils/governance-check.helper.ts';

type Props = {
    labels: GovernanceCheckLabels;
    check: GovernanceCheckResponse;
    action?: ReactNode;
};

export function CheckDetails({ labels, check, action }: Props) {
    const { t } = useTranslation();
    return (
        <Flex vertical gap="small">
            <Flex vertical>
                <Typography.Text strong>{labels.title}</Typography.Text>
                <Typography.Text type="secondary">{labels.description}</Typography.Text>
            </Flex>
            {check.redacted && (
                <Typography.Text type="secondary">{t('Some check details are restricted.')}</Typography.Text>
            )}
            {check.reason === CheckReason.Inapplicable && labels.inapplicable && (
                <Typography.Text>{labels.inapplicable}</Typography.Text>
            )}
            {labels.progress &&
                !check.redacted &&
                check.earned_fraction != null &&
                check.observed_count != null &&
                check.eligible_count != null && (
                    <Typography.Text>{labels.progress(check.observed_count, check.eligible_count)}</Typography.Text>
                )}
            {action && <div>{action}</div>}
        </Flex>
    );
}
