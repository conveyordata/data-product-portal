import {
    ApiOutlined,
    CheckCircleFilled,
    CheckCircleOutlined,
    CloseCircleFilled,
    ExclamationCircleFilled,
    FileSearchOutlined,
    InfoCircleOutlined,
    MinusCircleOutlined,
    QuestionCircleOutlined,
    SafetyCertificateOutlined,
    ShareAltOutlined,
} from '@ant-design/icons';
import { Alert, Button, Card, Col, Empty, Flex, Row, Segmented, Table, Tag, Tooltip, Typography, theme } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import type { ReactNode } from 'react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { EmptyState, hasFailed, isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import { TabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys.ts';
import {
    AreaLayoutOption,
    useDesignOptions,
} from '@/pages/data-product/components/data-product-tabs/scorecard/design-options.tsx';
import {
    ScoreIndicator,
    useScoreColor,
} from '@/pages/data-product/components/data-product-tabs/scorecard/governance-score.tsx';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import {
    type GovernanceCheckResponse,
    type GovernanceQualityObservation,
    useGetGovernanceQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import {
    DataQualityStatus,
    useGetDataProductOutputPortsQuery,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { ApplicationPaths, createOutputPortPath, DynamicPathParams } from '@/types/navigation';
import { formatDateToNowFromISOString } from '@/utils/date.helper';
import { getDynamicRoutePath } from '@/utils/routes.helper.ts';

const SUPPORTED_REVISIONS = [1, 2];
const PARTIAL_CHECKS = ['reported_quality'];

type Props = {
    dataProductId: string;
    onNavigate: (tab: string) => void;
};

type EvidenceRow = {
    key: string;
    observation: GovernanceQualityObservation;
};

type CheckRow = {
    key: string;
    title: string;
    description: string;
    action: ReactNode;
    check: GovernanceCheckResponse;
    rows?: EvidenceRow[];
};

type Area = {
    key: string;
    title: string;
    description: string;
    icon: ReactNode;
    rows: CheckRow[];
    score: number | null;
};

function checkFraction(check: GovernanceCheckResponse) {
    return check.redacted || check.reason === 'inapplicable' ? null : (check.earned_fraction ?? null);
}

export function Scorecard({ dataProductId, onNavigate }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const { layout } = useDesignOptions();
    const [filter, setFilter] = useState<'all' | 'attention'>('all');
    const query = useGetGovernanceQuery(dataProductId, { skip: !dataProductId });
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
        return (
            <EmptyState icon={<CheckCircleOutlined />} title={t('Governance score')} error onRetry={query.refetch} />
        );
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
    const checkDefinitions: Record<string, Omit<CheckRow, 'key' | 'check'>> = {
        description: {
            title: t('Description'),
            description: t('The Data Product has a non-empty description.'),
            action: editLink,
        },
        about: {
            title: t('About'),
            description: t('The About page of the Data Product has content.'),
            action: tabLink(TabKeys.About, t('Go to About')),
        },
        published_output_port: {
            title: t('Published Output Port'),
            description: t('The Data Product has at least one active Output Port.'),
            action: tabLink(TabKeys.OutputPorts, t('Go to Output Ports')),
        },
        reported_quality: {
            title: t('Reported quality'),
            description: t('Active Output Ports pass when their latest reported quality status is success.'),
            action: tabLink(TabKeys.OutputPorts, t('Go to Output Ports')),
        },
    };
    const areaDefinitions = [
        {
            key: 'discoverability',
            title: t('Discoverability'),
            description: t('Can people understand how to use this Data Product?'),
            icon: <FileSearchOutlined />,
            checks: ['description', 'about'],
        },
        {
            key: 'interoperability',
            title: t('Interoperability'),
            description: t('Can consumers discover and use its Output Ports?'),
            icon: <ApiOutlined />,
            checks: ['published_output_port'],
        },
        {
            key: 'reliability',
            title: t('Reliability'),
            description: t('What quality has been reported for its Output Ports?'),
            icon: <SafetyCertificateOutlined />,
            checks: ['reported_quality'],
        },
        {
            key: 'reuse',
            title: t('Reuse'),
            description: t('Do other Data Products build on it?'),
            icon: <ShareAltOutlined />,
            checks: [],
        },
    ];
    const needsAttention = (check: GovernanceCheckResponse) => {
        const fraction = checkFraction(check);
        return fraction != null && fraction < 1;
    };
    const areas: Area[] = areaDefinitions.flatMap(({ checks, ...area }) => {
        const all = checks.flatMap((key) => {
            const check = assessment?.checks.find((item) => item.key === key);
            if (!check) return [];
            const failing = check.redacted
                ? []
                : (check.quality_observations ?? []).filter(
                      (observation) => observation.overall_status !== DataQualityStatus.Success,
                  );
            const evidence =
                failing.length === 0
                    ? undefined
                    : failing.map((observation) => ({
                          key: `${key}-${observation.output_port_id}`,
                          observation,
                      }));
            return [{ key, check, ...checkDefinitions[key], rows: evidence }];
        });
        const fractions = all.map(({ check }) => checkFraction(check)).filter((value) => value != null);
        const rows = filter === 'attention' ? all.filter(({ check }) => needsAttention(check)) : all;
        if (filter === 'attention' && rows.length === 0) return [];
        return [
            {
                ...area,
                rows,
                score:
                    fractions.length === 0
                        ? null
                        : Math.round((100 * fractions.reduce((sum, value) => sum + value, 0)) / fractions.length),
            },
        ];
    });

    const topAligned = () => ({ style: { verticalAlign: 'top' as const } });
    const portName = (observation: GovernanceQualityObservation) => {
        const port = portsQuery.currentData?.output_ports.find((item) => item.id === observation.output_port_id);
        if (port) return <Link to={createOutputPortPath(dataProductId, port.id)}>{port.name}</Link>;
        return (
            <Typography.Text type="secondary">
                {portsQuery.isFetching ? t('Loading') : t('Output Port unavailable')}
            </Typography.Text>
        );
    };
    const columns: ColumnsType<CheckRow | EvidenceRow> = [
        {
            title: t('Check'),
            key: 'check',
            onCell: topAligned,
            render: (_, row) =>
                'observation' in row ? (
                    portName(row.observation)
                ) : (
                    <CheckDetails
                        row={row}
                        partial={PARTIAL_CHECKS.includes(row.key)}
                        showAction={needsAttention(row.check)}
                    />
                ),
        },
        {
            title: t('Result'),
            key: 'result',
            width: 120,
            onCell: topAligned,
            render: (_, row) =>
                'observation' in row ? (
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
        <Flex vertical>
            <Flex align="center" gap="small">
                {area.icon}
                <Typography.Text strong>{area.title}</Typography.Text>
            </Flex>
            <Typography.Text type="secondary" style={{ fontWeight: 'normal' }}>
                {area.description}
            </Typography.Text>
        </Flex>
    );
    const checksTable = (rows: CheckRow[]) => (
        <Table<CheckRow | EvidenceRow>
            size="small"
            pagination={false}
            columns={columns}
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
                    icon={<CheckCircleOutlined />}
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
                    >
                        <Flex align="center" gap="large" wrap="wrap">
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
                                    {t('Assessments run daily. Changes appear after a later successful assessment.')}
                                </Typography.Text>
                            </Flex>
                        </Flex>
                    </Card>
                    {!SUPPORTED_REVISIONS.includes(assessment.assessment_revision) ? (
                        <Alert
                            type="warning"
                            showIcon
                            message={t('Check details are unavailable for this assessment revision.')}
                        />
                    ) : (
                        <Flex vertical gap="middle">
                            <Flex justify="space-between" align="center" gap="middle" wrap="wrap">
                                <Flex vertical>
                                    <Typography.Title level={4} style={{ margin: 0 }}>
                                        {t('Score by area')}
                                    </Typography.Title>
                                    <Typography.Text type="secondary">
                                        {t('Explore the checks behind your score.')}
                                    </Typography.Text>
                                </Flex>
                                <Segmented
                                    aria-label={t('Filter checks')}
                                    value={filter}
                                    onChange={setFilter}
                                    options={[
                                        { label: t('All checks'), value: 'all' },
                                        { label: t('Not passing'), value: 'attention' },
                                    ]}
                                />
                            </Flex>
                            {filter === 'attention' && assessment.checks.some((check) => check.redacted) && (
                                <Typography.Text type="secondary">
                                    {t('Restricted checks are not included in this filter.')}
                                </Typography.Text>
                            )}
                            {filter === 'attention' && areas.length === 0 && (
                                <Typography.Text>{t('No visible checks need attention.')}</Typography.Text>
                            )}
                            {layout === AreaLayoutOption.Table ? (
                                areas.length > 0 && (
                                    <Table<Area | CheckRow | EvidenceRow>
                                        size="small"
                                        pagination={false}
                                        rowKey="key"
                                        expandable={{ defaultExpandAllRows: true, childrenColumnName: 'rows' }}
                                        dataSource={areas}
                                        onRow={(record) =>
                                            'icon' in record ? { style: { background: token.colorFillQuaternary } } : {}
                                        }
                                        columns={[
                                            {
                                                title: t('Check'),
                                                key: 'check',
                                                onCell: topAligned,
                                                render: (_, record) =>
                                                    'icon' in record ? (
                                                        areaTitle(record)
                                                    ) : 'observation' in record ? (
                                                        portName(record.observation)
                                                    ) : (
                                                        <CheckDetails
                                                            row={record}
                                                            partial={PARTIAL_CHECKS.includes(record.key)}
                                                        />
                                                    ),
                                            },
                                            {
                                                title: t('Result'),
                                                key: 'result',
                                                width: 140,
                                                onCell: topAligned,
                                                render: (_, record) =>
                                                    'icon' in record ? (
                                                        areaScore(record)
                                                    ) : 'observation' in record ? (
                                                        <QualityStatus status={record.observation.overall_status} />
                                                    ) : (
                                                        <CheckResult check={record.check} />
                                                    ),
                                            },
                                            {
                                                title: t('Action'),
                                                key: 'action',
                                                width: 160,
                                                onCell: topAligned,
                                                render: (_, record) =>
                                                    'check' in record && needsAttention(record.check)
                                                        ? record.action
                                                        : null,
                                            },
                                        ]}
                                    />
                                )
                            ) : (
                                <Row gutter={[16, 16]}>
                                    {areas.map((area) => (
                                        <Col key={area.key} xs={24} xl={layout === AreaLayoutOption.Grid ? 12 : 24}>
                                            <Card
                                                title={areaTitle(area)}
                                                extra={area.rows.length === 0 ? null : areaScore(area)}
                                                style={{ height: '100%' }}
                                                styles={{
                                                    header: { paddingBlock: token.paddingSM },
                                                    title: { whiteSpace: 'normal' },
                                                    body: {
                                                        padding: `0 ${token.padding}px ${token.paddingXS}px`,
                                                    },
                                                }}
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
                                        </Col>
                                    ))}
                                </Row>
                            )}
                        </Flex>
                    )}
                </Flex>
            )}
        </Flex>
    );
}

function CheckDetails({ row, partial, showAction = false }: { row: CheckRow; partial: boolean; showAction?: boolean }) {
    const { t } = useTranslation();
    const { check } = row;
    return (
        <Flex vertical gap="small">
            <Flex vertical>
                <Typography.Text strong>{row.title}</Typography.Text>
                <Typography.Text type="secondary">{row.description}</Typography.Text>
            </Flex>
            {check.redacted && (
                <Typography.Text type="secondary">{t('Some check details are restricted.')}</Typography.Text>
            )}
            {check.reason === 'inapplicable' && (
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
            {showAction && row.action && <div>{row.action}</div>}
        </Flex>
    );
}

function CheckResult({ check }: { check: GovernanceCheckResponse }) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const scoreColor = useScoreColor();
    if (check.redacted) return <Tag>{t('Restricted')}</Tag>;
    if (check.reason === 'inapplicable') return <Tag>{t('Not applicable')}</Tag>;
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
        <Typography.Text strong style={{ color: scoreColor(percent).stroke }}>
            {t('{{percent}}% passed', { percent })}
        </Typography.Text>
    );
}

function QualityStatus({ status }: { status: string | null }) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const middle = useScoreColor()(50).stroke;
    let icon = <MinusCircleOutlined style={{ color: token.colorTextTertiary }} />;
    let label = t('No report');
    if (status === DataQualityStatus.Failure || status === DataQualityStatus.Error) {
        icon = <CloseCircleFilled style={{ color: token.colorError }} />;
        label = status === DataQualityStatus.Failure ? t('Failure') : t('Error');
    } else if (status === DataQualityStatus.Warning) {
        icon = <ExclamationCircleFilled style={{ color: middle }} />;
        label = t('Warning');
    } else if (status !== null) {
        icon = <QuestionCircleOutlined style={{ color: token.colorTextTertiary }} />;
        label = t('Unknown');
    }
    return (
        <Flex gap="small">
            {icon}
            <Typography.Text type={status === null ? 'secondary' : undefined}>{label}</Typography.Text>
        </Flex>
    );
}
