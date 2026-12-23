import { DashboardOutlined, InfoCircleOutlined } from '@ant-design/icons';
import { Alert, Button, Card, Col, ConfigProvider, Empty, Flex, Row, Table, Tooltip, Typography, theme } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import type { ReactNode } from 'react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { EmptyState, hasFailed, isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { ScoreIndicator } from '@/components/governance/governance-score.component.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import { TabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys.ts';
import { CheckDetails } from '@/pages/data-product/components/data-product-tabs/scorecard/check-details.component.tsx';
import {
    CheckResult,
    QualityStatus,
} from '@/pages/data-product/components/data-product-tabs/scorecard/check-result.component.tsx';
import {
    HistoryPeriodSelect,
    HistoryWindow,
    ScoreHistoryChart,
    useScoreHistory,
} from '@/pages/data-product/components/data-product-tabs/scorecard/scorecard-history.tsx';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import {
    CheckKey,
    CheckReason,
    DataQualityStatus,
    type GovernanceCheckResponse,
    type GovernanceQualityObservation,
    useGetGovernanceQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { useGetDataProductOutputPortsQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { ApplicationPaths, createOutputPortPath, DynamicPathParams } from '@/types/navigation';
import { formatDateToNowFromISOString } from '@/utils/date.helper';
import { getGovernanceCheckLabels, SUPPORTED_GOVERNANCE_REVISIONS } from '@/utils/governance-check.helper.ts';
import { getDynamicRoutePath } from '@/utils/routes.helper.ts';

const PARTIAL_CHECKS = [CheckKey.ReportedQuality];
const VISIBLE_PORTS = 2;

type Props = {
    dataProductId: string;
    onNavigate: (tab: string) => void;
};

type EvidenceRow = {
    key: string;
    observation: GovernanceQualityObservation;
};

type MoreRow = {
    key: string;
    checkKey: CheckKey;
    hidden: number;
};

type CheckRow = {
    key: CheckKey;
    title: string;
    description: string;
    action: ReactNode;
    check: GovernanceCheckResponse;
    rows?: (EvidenceRow | MoreRow)[];
};

type Area = {
    key: string;
    title: string;
    description: string;
    rows: CheckRow[];
    score: number | null;
};

function checkFraction(check: GovernanceCheckResponse) {
    return check.redacted || check.reason === CheckReason.Inapplicable ? null : (check.earned_fraction ?? null);
}

export function Scorecard({ dataProductId, onNavigate }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const [period, setPeriod] = useState(HistoryWindow.SixMonths);
    const historyQuery = useScoreHistory(dataProductId, period);
    const query = useGetGovernanceQuery(dataProductId, { skip: !dataProductId });
    const [expandedChecks, setExpandedChecks] = useState<CheckKey[]>([]);
    const { data: editAccess } = useCheckAccessQuery(
        { resource: dataProductId, action: AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES },
        { skip: !dataProductId },
    );
    const canEdit = editAccess?.allowed ?? false;
    const hasEvidence = !!query.currentData?.assessment?.checks.some(
        (check) =>
            !check.redacted &&
            check.quality_observations?.some((observation) => observation.overall_status !== DataQualityStatus.Success),
    );
    const portsQuery = useGetDataProductOutputPortsQuery(dataProductId, { skip: !hasEvidence });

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
        [CheckKey.About]: tabLink(TabKeys.About, t('Go to About')),
        [CheckKey.PublishedOutputPort]: tabLink(TabKeys.OutputPorts, t('Go to Output Ports')),
        [CheckKey.ReportedQuality]: null,
    };
    const areaDefinitions = [
        {
            key: 'discoverability',
            title: t('Discoverability'),
            description: t('Can people understand how to use this Data Product?'),
            checks: [CheckKey.Description, CheckKey.About],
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
    const needsAttention = (check: GovernanceCheckResponse) => {
        const fraction = checkFraction(check);
        return fraction != null && fraction < 1;
    };
    const areas: Area[] = areaDefinitions.flatMap(({ checks, ...area }) => {
        const all = checks.flatMap((key) => {
            const check = assessment?.checks.find((item) => item.key === key);
            const labels = assessment && getGovernanceCheckLabels(t, assessment.assessment_revision, key);
            if (!check || !labels) return [];
            const failing = check.redacted
                ? []
                : (check.quality_observations ?? []).filter(
                      (observation) => observation.overall_status !== DataQualityStatus.Success,
                  );
            const visible = expandedChecks.includes(key) ? failing : failing.slice(0, VISIBLE_PORTS);
            const evidence: (EvidenceRow | MoreRow)[] = visible.map((observation) => ({
                key: `${key}-${observation.output_port_id}`,
                observation,
            }));
            if (visible.length < failing.length) {
                evidence.push({ key: `${key}-more`, checkKey: key, hidden: failing.length - visible.length });
            }
            return [{ key, check, ...labels, action: checkActions[key], rows: evidence.length ? evidence : undefined }];
        });
        const fractions = all.map(({ check }) => checkFraction(check)).filter((value) => value != null);
        return [
            {
                ...area,
                rows: all,
                score:
                    fractions.length === 0
                        ? null
                        : Math.round((100 * fractions.reduce((sum, value) => sum + value, 0)) / fractions.length),
            },
        ];
    });

    const panelStyle = {
        background: token.colorBgLayout,
        padding: token.paddingLG,
        borderRadius: token.borderRadiusLG,
    };
    const lastRowKey = (rows: CheckRow[]) => {
        const last = rows[rows.length - 1];
        return last?.rows?.length ? last.rows[last.rows.length - 1].key : last?.key;
    };
    const cell = (lastKey: string | undefined, wrap: boolean) => (record: CheckRow | EvidenceRow | MoreRow) => ({
        style: {
            verticalAlign: 'top' as const,
            whiteSpace: wrap ? undefined : ('nowrap' as const),
            borderBottom: record.key === lastKey ? 'none' : undefined,
        },
    });
    const portName = (observation: GovernanceQualityObservation) => {
        const port = portsQuery.currentData?.output_ports.find((item) => item.id === observation.output_port_id);
        if (port) return <Link to={createOutputPortPath(dataProductId, port.id)}>{port.name}</Link>;
        return (
            <Typography.Text type="secondary">
                {portsQuery.isFetching ? t('Loading') : t('Output Port unavailable')}
            </Typography.Text>
        );
    };
    const columns = (lastKey: string | undefined): ColumnsType<CheckRow | EvidenceRow | MoreRow> => [
        {
            title: t('Check'),
            key: 'check',
            width: '100%',
            onCell: cell(lastKey, true),
            render: (_, row) =>
                'hidden' in row ? (
                    <Button
                        type="link"
                        style={linkStyle}
                        onClick={() => setExpandedChecks((keys) => [...keys, row.checkKey])}
                    >
                        {t('+{{count}} more', { count: row.hidden })}
                    </Button>
                ) : 'observation' in row ? (
                    portName(row.observation)
                ) : (
                    <CheckDetails
                        title={row.title}
                        description={row.description}
                        check={row.check}
                        partial={PARTIAL_CHECKS.includes(row.key)}
                        action={needsAttention(row.check) ? row.action : undefined}
                    />
                ),
        },
        {
            title: t('Result'),
            key: 'result',
            onCell: cell(lastKey, false),
            render: (_, row) =>
                'hidden' in row ? null : 'observation' in row ? (
                    <QualityStatus status={row.observation.overall_status} />
                ) : (
                    <CheckResult check={row.check} />
                ),
        },
    ];
    const areaScore = (area: Area) =>
        area.score == null ? (
            <Typography.Text type="secondary">{area.rows.length === 0 ? t('No checks yet') : '—'}</Typography.Text>
        ) : (
            <ScoreIndicator
                score={area.score}
                tooltip={t('{{area}} score: {{score}}%. The share of its checks this Data Product passes.', {
                    area: area.title,
                    score: area.score,
                })}
            />
        );
    const areaTitle = (area: Area) => (
        <Flex align="center" gap="small">
            <Typography.Title level={4} style={{ margin: 0 }}>
                {area.title}
            </Typography.Title>
            <Tooltip title={area.description}>
                <InfoCircleOutlined
                    aria-label={t('About {{area}}', { area: area.title })}
                    style={{ color: token.colorTextSecondary }}
                />
            </Tooltip>
        </Flex>
    );
    const checksTable = (rows: CheckRow[]) => (
        <ConfigProvider theme={{ components: { Table: { cellPaddingInlineSM: token.paddingLG } } }}>
            <Table<CheckRow | EvidenceRow | MoreRow>
                size="small"
                pagination={false}
                columns={columns(lastRowKey(rows))}
                dataSource={rows}
                rowKey="key"
                showHeader={false}
                expandable={{
                    defaultExpandAllRows: true,
                    childrenColumnName: 'rows',
                    expandIcon: () => null,
                    indentSize: token.padding,
                }}
            />
        </ConfigProvider>
    );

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
                <Flex vertical gap="large" style={panelStyle}>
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
                                        <ScoreIndicator score={Math.round(assessment.score)} large />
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
                                    <Card
                                        key={area.key}
                                        title={areaTitle(area)}
                                        extra={area.rows.length === 0 ? null : areaScore(area)}
                                        style={{
                                            flex: `1 1 calc(50% - ${token.padding}px)`,
                                            minWidth: 360,
                                            overflow: 'hidden',
                                        }}
                                        styles={{ body: { padding: 0, paddingTop: token.lineWidth } }}
                                    >
                                        {area.rows.length === 0 ? (
                                            <Empty
                                                image={Empty.PRESENTED_IMAGE_SIMPLE}
                                                description={t('No checks in this area yet.')}
                                            />
                                        ) : (
                                            checksTable(area.rows)
                                        )}
                                    </Card>
                                ))}
                            </Flex>
                        </Flex>
                    )}
                </Flex>
            )}
        </Flex>
    );
}
