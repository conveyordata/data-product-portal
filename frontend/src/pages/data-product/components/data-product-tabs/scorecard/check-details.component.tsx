import { Flex, Typography } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { CheckReason, type GovernanceCheckResponse } from '@/store/api/services/generated/dataProductsApi.ts';

type Props = {
    title: string;
    description: string;
    check: GovernanceCheckResponse;
    partial: boolean;
    action?: ReactNode;
};

export function CheckDetails({ title, description, check, partial, action }: Props) {
    const { t } = useTranslation();
    return (
        <Flex vertical gap="small">
            <Flex vertical>
                <Typography.Text strong>{title}</Typography.Text>
                <Typography.Text type="secondary">{description}</Typography.Text>
            </Flex>
            {check.redacted && (
                <Typography.Text type="secondary">{t('Some check details are restricted.')}</Typography.Text>
            )}
            {check.reason === CheckReason.Inapplicable && (
                <Typography.Text>{t('There are no active Output Ports to assess.')}</Typography.Text>
            )}
            {partial &&
                !check.redacted &&
                check.earned_fraction != null &&
                check.observed_count != null &&
                check.eligible_count != null && (
                    <Typography.Text>
                        {t('{{observed}} of {{eligible}} Output Ports have passing reports.', {
                            observed: check.observed_count,
                            eligible: check.eligible_count,
                        })}
                    </Typography.Text>
                )}
            {action && <div>{action}</div>}
        </Flex>
    );
}
