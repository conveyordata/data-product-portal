import { DashboardOutlined, InfoCircleOutlined } from '@ant-design/icons';
import { Alert, Button, Card, Col, Flex, Row, Tooltip, Typography, theme } from 'antd';
import type { ReactNode } from 'react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { EmptyState, hasFailed, isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { ScoreIndicator } from '@/components/governance/governance-score.component.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import { TabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys.ts';
import {
    type Area,
    AreaCard,
} from '@/pages/data-product/components/data-product-tabs/scorecard/area-card.component.tsx';
import {
    HistoryPeriodSelect,
    HistoryWindow,
    ScoreHistoryChart,
    useScoreHistory,
} from '@/pages/data-product/components/data-product-tabs/scorecard/scorecard-history.tsx';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { CheckKey, useGetGovernanceQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { ApplicationPaths, DynamicPathParams } from '@/types/navigation';
import { formatDateToNowFromISOString } from '@/utils/date.helper';
import { getGovernanceCheckLabels, SUPPORTED_GOVERNANCE_REVISIONS } from '@/utils/governance-check.helper.ts';
import { getDynamicRoutePath } from '@/utils/routes.helper.ts';

type Props = {
    dataProductId: string;
    onNavigate: (tab: string) => void;
};

export function Scorecard({ dataProductId, onNavigate }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const [period, setPeriod] = useState(HistoryWindow.SixMonths);
    const historyQuery = useScoreHistory(dataProductId, period);
    const query = useGetGovernanceQuery(dataProductId, { skip: !dataProductId });
    const { data: editAccess } = useCheckAccessQuery(
        { resource: dataProductId, action: AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES },
        { skip: !dataProductId },
    );
    const canEdit = editAccess?.allowed ?? false;

    if (isAwaitingData(query)) return <LoadingSpinner />;
    if (hasFailed(query) || !query.currentData) {
        return <EmptyState icon={<DashboardOutlined />} title={t('Governance score')} error onRetry={query.refetch} />;
    }

    const { assessment, stale, interrupted, last_failure_at } = query.currentData;
    const linkStyle = { padding: 0, height: 'auto' };
    const editLink = canEdit ? (
        <Link
            to={getDynamicRoutePath(ApplicationPaths.DataProductEdit, DynamicPathParams.DataProductId, dataProductId)}
        >
            {t('Edit Data Product')}
        </Link>
    ) : null;
    const tabLink = (tab: string, label: string) => (
        <Button type="link" style={linkStyle} onClick={() => onNavigate(tab)}>
            {label}
        </Button>
    );
    const checkActions: Record<CheckKey, ReactNode> = {
        [CheckKey.Description]: editLink,
        [CheckKey.DataProductAbout]: tabLink(TabKeys.About, t('Go to About')),
        [CheckKey.PublishedOutputPort]: tabLink(TabKeys.OutputPorts, t('Go to Output Ports')),
        [CheckKey.ReportedQuality]: null,
    };
    const areaDefinitions = [
        {
            key: 'discoverability',
            title: t('Discoverability'),
            description: t('Can people understand how to use this Data Product?'),
            checks: [CheckKey.Description, CheckKey.DataProductAbout],
        },
        {
            key: 'interoperability',
            title: t('Interoperability'),
            description: t('Can consumers discover and use its Output Ports?'),
            checks: [CheckKey.PublishedOutputPort],
        },
        {
            key: 'reliability',
            title: t('Reliability'),
            description: t('What quality has been reported for its Output Ports?'),
            checks: [CheckKey.ReportedQuality],
        },
        {
            key: 'reuse',
            title: t('Reuse'),
            description: t('Do other Data Products build on it?'),
            checks: [] as CheckKey[],
        },
    ];
    const areas: Area[] = areaDefinitions.map(({ checks, ...area }) => ({
        ...area,
        checks: checks.flatMap((key) => {
            const check = assessment?.checks.find((item) => item.key === key);
            const labels = assessment && getGovernanceCheckLabels(t, assessment.assessment_revision, key);
            return check && labels ? [{ key, check, labels, action: checkActions[key] }] : [];
        }),
    }));

    return (
        <Flex vertical gap="large">
            {query.isError && <Alert type="warning" showIcon message={t('Could not refresh the governance score.')} />}
            {stale && (
                <Alert
                    type="warning"
                    showIcon
                    message={
                        interrupted ? t('The daily assessment was interrupted.') : t('The latest assessment failed.')
                    }
                    description={
                        assessment
                            ? t('The last completed assessment is shown and may be out of date.')
                            : t('No completed assessment is available yet.')
                    }
                />
            )}
            {interrupted && last_failure_at && (
                <Alert type="warning" showIcon message={t('The latest assessment failed.')} />
            )}
            {!assessment ? (
                <EmptyState
                    icon={<DashboardOutlined />}
                    title={t('No assessment yet')}
                    description={t('The first governance assessment will run as part of the daily assessment.')}
                />
            ) : (
                <Flex
                    vertical
                    gap="large"
                    style={{
                        background: token.colorBgLayout,
                        padding: token.paddingLG,
                        borderRadius: token.borderRadiusLG,
                    }}
                >
                    <Card
                        title={
                            <Flex align="center" gap="small">
                                <Typography.Title level={4} style={{ margin: 0 }}>
                                    {t('Governance score')}
                                </Typography.Title>
                                <Tooltip
                                    title={t(
                                        'The share of governance checks this Data Product passes, grouped by area. It is assessed daily.',
                                    )}
                                >
                                    <InfoCircleOutlined
                                        aria-label={t('About the governance score')}
                                        style={{ color: token.colorTextSecondary }}
                                    />
                                </Tooltip>
                            </Flex>
                        }
                        extra={
                            <HistoryPeriodSelect
                                value={period}
                                onChange={setPeriod}
                                disabled={historyQuery.isFetching}
                            />
                        }
                    >
                        <Row gutter={[token.paddingXL, token.paddingLG]} align="middle">
                            <Col xs={24} lg={10}>
                                <Flex vertical align="center" gap="middle" style={{ textAlign: 'center' }}>
                                    {assessment.score === null ? (
                                        <Typography.Text type="secondary">{t('Score unavailable')}</Typography.Text>
                                    ) : (
                                        <ScoreIndicator score={Math.round(assessment.score)} size="large" />
                                    )}
                                    <Flex vertical gap="small">
                                        <Typography.Text>
                                            {t('Assessed {{age}}', {
                                                age: formatDateToNowFromISOString(assessment.evaluated_at),
                                            })}
                                        </Typography.Text>
                                        <Typography.Text type="secondary">
                                            {t(
                                                'Assessments run daily. Changes appear after a later successful assessment.',
                                            )}
                                        </Typography.Text>
                                    </Flex>
                                </Flex>
                            </Col>
                            <Col xs={24} lg={14}>
                                <ScoreHistoryChart dataProductId={dataProductId} period={period} />
                            </Col>
                        </Row>
                    </Card>
                    {!SUPPORTED_GOVERNANCE_REVISIONS.includes(assessment.assessment_revision) ? (
                        <Alert
                            type="warning"
                            showIcon
                            message={t('Check details are unavailable for this assessment revision.')}
                        />
                    ) : (
                        <Flex vertical gap="middle">
                            <Flex wrap="wrap" gap="middle">
                                {areas.map((area) => (
                                    <AreaCard key={area.key} area={area} dataProductId={dataProductId} />
                                ))}
                            </Flex>
                        </Flex>
                    )}
                </Flex>
            )}
        </Flex>
    );
}
