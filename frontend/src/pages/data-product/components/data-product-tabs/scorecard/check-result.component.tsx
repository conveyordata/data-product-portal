import { CheckCircleFilled, CloseCircleFilled, ExclamationCircleFilled, MinusCircleOutlined } from '@ant-design/icons';
import { Flex, Tag, Typography, theme } from 'antd';
import { useTranslation } from 'react-i18next';
import { useScoreColor } from '@/hooks/use-score-color.ts';
import {
    CheckReason,
    type GovernanceCheckResponse,
    type DataQualityStatus as GovernanceQualityStatus,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { DataQualityStatus } from '@/store/api/services/generated/dataProductsOutputPortsDataQualityApi.ts';
import { formatQualityStatus, getQualityStatusColor, getQualityStatusIcon } from '@/utils/quality-status.helper.tsx';

function isDataQualityStatus(value: string): value is DataQualityStatus {
    return Object.values<string>(DataQualityStatus).includes(value);
}

export function CheckResult({ check }: { check: GovernanceCheckResponse }) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const scoreColor = useScoreColor();
    if (check.redacted) return <Tag>{t('Restricted')}</Tag>;
    if (check.reason === CheckReason.Inapplicable) return <Tag>{t('Not applicable')}</Tag>;
    if (check.earned_fraction == null) return <Tag>{t('Unavailable')}</Tag>;
    if (check.earned_fraction === 1) {
        return (
            <Flex gap="small">
                <CheckCircleFilled style={{ color: token.colorSuccess }} />
                <Typography.Text>{t('Passed')}</Typography.Text>
            </Flex>
        );
    }
    if (check.earned_fraction === 0) {
        return (
            <Flex gap="small">
                <CloseCircleFilled style={{ color: token.colorError }} />
                <Typography.Text>{t('Failed')}</Typography.Text>
            </Flex>
        );
    }
    const percent = Math.round(check.earned_fraction * 100);
    return (
        <Flex gap="small">
            <ExclamationCircleFilled style={{ color: scoreColor(percent).text }} />
            <Typography.Text>{t('{{percent}}% passed', { percent })}</Typography.Text>
        </Flex>
    );
}

export function QualityStatus({ status }: { status: GovernanceQualityStatus | null }) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const colors: Record<string, string> = {
        success: token.colorSuccess,
        error: token.colorError,
        warning: token.colorWarning,
        default: token.colorTextTertiary,
    };
    if (status === null) {
        return (
            <Flex gap="small">
                <MinusCircleOutlined style={{ color: token.colorTextTertiary }} />
                <Typography.Text type="secondary">{t('No data')}</Typography.Text>
            </Flex>
        );
    }
    const known = isDataQualityStatus(status) ? status : DataQualityStatus.Unknown;
    return (
        <Flex gap="small">
            <span style={{ color: colors[getQualityStatusColor(known)] }}>{getQualityStatusIcon(known)}</span>
            <Typography.Text>{formatQualityStatus(known, t)}</Typography.Text>
        </Flex>
    );
}
