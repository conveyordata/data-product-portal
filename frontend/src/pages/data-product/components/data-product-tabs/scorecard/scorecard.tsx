import {
    ApiOutlined,
    CheckCircleFilled,
    CheckCircleOutlined,
    CloseCircleFilled,
    FileSearchOutlined,
    SafetyCertificateOutlined,
} from '@ant-design/icons';
import { Alert, Button, Card, Collapse, Flex, Progress, Rate, Segmented, Tag, Tooltip, Typography, theme } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { EmptyState, hasFailed, isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import { TabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys.ts';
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

type Props = {
    dataProductId: string;
    onNavigate: (tab: string) => void;
};

export function Scorecard({ dataProductId, onNavigate }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const [filter, setFilter] = useState<'all' | 'attention'>('all');
    const query = useGetGovernanceQuery(dataProductId, { skip: !dataProductId });
    const { data: editAccess } = useCheckAccessQuery(
        { resource: dataProductId, action: AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES },
        { skip: !dataProductId },
    );
    const canEdit = editAccess?.allowed ?? false;

    if (isAwaitingData(query)) return <LoadingSpinner />;
    if (hasFailed(query) || !query.currentData) {
        return (
            <EmptyState icon={<CheckCircleOutlined />} title={t('Governance score')} error onRetry={query.refetch} />
        );
    }

    const { assessment, stale, interrupted, last_failure_at } = query.currentData;
    const definitions = [
        {
            key: 'description',
            area: t('Discoverability'),
            areaDescription: t('Can people understand how to use this Data Product?'),
            icon: <FileSearchOutlined />,
            title: t('Description'),
            description: t('The Data Product has a non-empty description.'),
            destination: ApplicationPaths.DataProductEdit,
        },
        {
            key: 'published_output_port',
            area: t('Interoperability'),
            areaDescription: t('Can consumers discover and use its Output Ports?'),
            icon: <ApiOutlined />,
            title: t('Published Output Port'),
            description: t('The Data Product has at least one active Output Port.'),
            destination: TabKeys.OutputPorts,
        },
        {
            key: 'reported_quality',
            area: t('Reliability'),
            areaDescription: t('What quality has been reported for its Output Ports?'),
            icon: <SafetyCertificateOutlined />,
            title: t('Reported quality'),
            description: t('Active Output Ports pass when their latest reported quality status is success.'),
            destination: TabKeys.OutputPorts,
        },
    ];
    const visibleDefinitions = definitions.flatMap((definition) => {
        const check = assessment?.checks.find((item) => item.key === definition.key);
        if (
            !check ||
            (filter === 'attention' &&
                (check.redacted ||
                    check.reason === 'inapplicable' ||
                    check.earned_fraction == null ||
                    check.earned_fraction >= 1))
        ) {
            return [];
        }
        return [{ definition, check }];
    });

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
                <>
                    <Card
                        title={
                            <Typography.Title level={4} style={{ margin: 0 }}>
                                {t('Governance score')}
                            </Typography.Title>
                        }
                        styles={{ body: { background: token.colorBgLayout } }}
                    >
                        <Card variant="borderless">
                            <Flex vertical align="center" gap="small">
                                <Typography.Title level={2} style={{ margin: 0 }}>
                                    {assessment.score === null ? '—' : `${assessment.score.toFixed(1)}%`}
                                </Typography.Title>
                                {assessment.score === null ? (
                                    <Typography.Text type="secondary">{t('Score unavailable')}</Typography.Text>
                                ) : (
                                    <Tooltip title={t('Stars show the score rounded to the nearest half star.')}>
                                        <span aria-hidden="true">
                                            <Rate disabled allowHalf value={Math.round(assessment.score / 10) / 2} />
                                        </span>
                                    </Tooltip>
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
                        </Card>
                    </Card>
                    {assessment.assessment_revision !== 1 ? (
                        <Alert
                            type="warning"
                            showIcon
                            message={t('Check details are unavailable for this assessment revision.')}
                        />
                    ) : (
                        <Card
                            title={
                                <Typography.Title level={4} style={{ margin: 0 }}>
                                    {t('Score by area')}
                                </Typography.Title>
                            }
                            extra={
                                <Segmented
                                    aria-label={t('Filter checks')}
                                    value={filter}
                                    onChange={setFilter}
                                    options={[
                                        { label: t('All checks'), value: 'all' },
                                        { label: t('Not passing'), value: 'attention' },
                                    ]}
                                />
                            }
                            styles={{ body: { background: token.colorBgLayout } }}
                        >
                            <Flex vertical gap="small">
                                <Typography.Text type="secondary">
                                    {t('Explore the checks behind your score.')}
                                </Typography.Text>
                                {filter === 'attention' && assessment.checks.some((check) => check.redacted) && (
                                    <Typography.Text type="secondary">
                                        {t('Restricted checks are not included in this filter.')}
                                    </Typography.Text>
                                )}
                                {filter === 'attention' && visibleDefinitions.length === 0 && (
                                    <Typography.Text>{t('No visible checks need attention.')}</Typography.Text>
                                )}
                                {visibleDefinitions.map(({ definition, check }) => {
                                    const fraction =
                                        check.redacted || check.reason === 'inapplicable'
                                            ? null
                                            : check.earned_fraction;
                                    const isPartialCheck = definition.key === 'reported_quality';
                                    return (
                                        <Card
                                            key={definition.key}
                                            size="small"
                                            variant="borderless"
                                            styles={{ body: { padding: 0 } }}
                                        >
                                            <Collapse
                                                ghost
                                                items={[
                                                    {
                                                        key: definition.area,
                                                        label: (
                                                            <Flex vertical gap="small">
                                                                <Flex
                                                                    justify="space-between"
                                                                    gap="small"
                                                                    align="center"
                                                                >
                                                                    <Flex align="center" gap="small">
                                                                        {definition.icon}
                                                                        <Typography.Title
                                                                            level={5}
                                                                            style={{ margin: 0 }}
                                                                        >
                                                                            {definition.area}
                                                                        </Typography.Title>
                                                                    </Flex>
                                                                    {isPartialCheck ? (
                                                                        <Typography.Text strong>
                                                                            {fraction == null
                                                                                ? '—'
                                                                                : `${Math.round(fraction * 100)}%`}
                                                                        </Typography.Text>
                                                                    ) : (
                                                                        <CheckStatus check={check} binary />
                                                                    )}
                                                                </Flex>
                                                                <Typography.Text type="secondary">
                                                                    {definition.areaDescription}
                                                                </Typography.Text>
                                                                {fraction == null ? (
                                                                    <Typography.Text type="secondary">
                                                                        {check.redacted
                                                                            ? t('Some check details are restricted.')
                                                                            : t('Area score unavailable')}
                                                                    </Typography.Text>
                                                                ) : isPartialCheck ? (
                                                                    <Progress
                                                                        percent={Math.round(fraction * 100)}
                                                                        showInfo={false}
                                                                        size="small"
                                                                        strokeColor={
                                                                            fraction === 1
                                                                                ? token.colorSuccess
                                                                                : fraction === 0
                                                                                  ? token.colorError
                                                                                  : token.colorWarning
                                                                        }
                                                                    />
                                                                ) : null}
                                                            </Flex>
                                                        ),
                                                        children: check.redacted ? (
                                                            <Flex justify="space-between" gap="small">
                                                                <Typography.Text strong>
                                                                    {definition.title}
                                                                </Typography.Text>
                                                                <CheckStatus check={check} binary={!isPartialCheck} />
                                                            </Flex>
                                                        ) : (
                                                            <Collapse
                                                                ghost
                                                                size="small"
                                                                items={[
                                                                    {
                                                                        key: check.key,
                                                                        label: (
                                                                            <Flex vertical gap="small">
                                                                                <Flex
                                                                                    justify="space-between"
                                                                                    gap="small"
                                                                                    wrap="wrap"
                                                                                >
                                                                                    <Typography.Text strong>
                                                                                        {definition.title}
                                                                                    </Typography.Text>
                                                                                    <CheckStatus
                                                                                        check={check}
                                                                                        binary={!isPartialCheck}
                                                                                    />
                                                                                </Flex>
                                                                                <Typography.Text type="secondary">
                                                                                    {definition.description}
                                                                                </Typography.Text>
                                                                                {check.key === 'reported_quality' &&
                                                                                    fraction != null && (
                                                                                        <Progress
                                                                                            percent={Number(
                                                                                                (
                                                                                                    fraction * 100
                                                                                                ).toFixed(1),
                                                                                            )}
                                                                                            size="small"
                                                                                            strokeColor={
                                                                                                fraction === 1
                                                                                                    ? token.colorSuccess
                                                                                                    : fraction === 0
                                                                                                      ? token.colorError
                                                                                                      : token.colorWarning
                                                                                            }
                                                                                        />
                                                                                    )}
                                                                            </Flex>
                                                                        ),
                                                                        children: (
                                                                            <Flex vertical gap="small">
                                                                                {check.reason === 'inapplicable' && (
                                                                                    <Typography.Text>
                                                                                        {t(
                                                                                            'There are no active Output Ports to assess.',
                                                                                        )}
                                                                                    </Typography.Text>
                                                                                )}
                                                                                {check.key === 'reported_quality' &&
                                                                                    check.earned_fraction != null &&
                                                                                    check.observed_count != null &&
                                                                                    check.eligible_count != null && (
                                                                                        <Typography.Text>
                                                                                            {t(
                                                                                                '{{observed}} of {{eligible}} Output Ports have passing reports.',
                                                                                                {
                                                                                                    observed:
                                                                                                        check.observed_count,
                                                                                                    eligible:
                                                                                                        check.eligible_count,
                                                                                                },
                                                                                            )}
                                                                                        </Typography.Text>
                                                                                    )}
                                                                                {check.key === 'reported_quality' &&
                                                                                    check.quality_observations &&
                                                                                    check.quality_observations.length >
                                                                                        0 && (
                                                                                        <QualityEvidence
                                                                                            dataProductId={
                                                                                                dataProductId
                                                                                            }
                                                                                            observations={
                                                                                                check.quality_observations
                                                                                            }
                                                                                        />
                                                                                    )}
                                                                                {definition.destination ===
                                                                                ApplicationPaths.DataProductEdit ? (
                                                                                    canEdit && (
                                                                                        <div>
                                                                                            <Link
                                                                                                to={getDynamicRoutePath(
                                                                                                    definition.destination,
                                                                                                    DynamicPathParams.DataProductId,
                                                                                                    dataProductId,
                                                                                                )}
                                                                                            >
                                                                                                {t('Edit Data Product')}
                                                                                            </Link>
                                                                                        </div>
                                                                                    )
                                                                                ) : (
                                                                                    <div>
                                                                                        <Button
                                                                                            type="link"
                                                                                            onClick={() =>
                                                                                                onNavigate(
                                                                                                    definition.destination,
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {t('Go to Output Ports')}
                                                                                        </Button>
                                                                                    </div>
                                                                                )}
                                                                            </Flex>
                                                                        ),
                                                                    },
                                                                ]}
                                                            />
                                                        ),
                                                    },
                                                ]}
                                            />
                                        </Card>
                                    );
                                })}
                            </Flex>
                        </Card>
                    )}
                </>
            )}
        </Flex>
    );
}

function CheckStatus({ check, binary = false }: { check: GovernanceCheckResponse; binary?: boolean }) {
    const { t } = useTranslation();
    if (check.redacted) return <Tag>{t('Restricted')}</Tag>;
    if (check.reason === 'inapplicable') return <Tag>{t('Not applicable')}</Tag>;
    if (check.earned_fraction == null) return <Tag>{t('Unavailable')}</Tag>;
    const color = check.earned_fraction === 1 ? 'success' : check.earned_fraction === 0 ? 'error' : 'warning';
    const label = check.earned_fraction === 1 ? t('Passed') : check.earned_fraction === 0 ? t('Failed') : t('Partial');
    const icon = binary ? check.earned_fraction === 1 ? <CheckCircleFilled /> : <CloseCircleFilled /> : undefined;
    return (
        <Tag color={color} icon={icon}>
            {binary ? label : `${label} · ${Number((check.earned_fraction * 100).toFixed(1))}%`}
        </Tag>
    );
}

function QualityEvidence({
    dataProductId,
    observations,
}: {
    dataProductId: string;
    observations: GovernanceQualityObservation[];
}) {
    const { t } = useTranslation();
    const query = useGetDataProductOutputPortsQuery(dataProductId);
    if (isAwaitingData(query)) return <LoadingSpinner />;
    if (hasFailed(query) || !query.currentData) {
        return (
            <EmptyState
                icon={<CheckCircleOutlined />}
                title={t('Output Ports')}
                error
                onRetry={query.refetch}
                size="small"
            />
        );
    }

    const ports = query.currentData.output_ports;
    return (
        <Flex vertical gap="small">
            <Typography.Text strong>{t('Latest reports by Output Port')}</Typography.Text>
            {observations.map((observation) => {
                const port = ports.find((item) => item.id === observation.output_port_id);
                let status = t('No report');
                if (observation.overall_status === DataQualityStatus.Success) status = t('Success');
                else if (observation.overall_status === DataQualityStatus.Failure) status = t('Failure');
                else if (observation.overall_status === DataQualityStatus.Warning) status = t('Warning');
                else if (observation.overall_status === DataQualityStatus.Error) status = t('Error');
                else if (observation.overall_status !== null) status = t('Unknown');
                const color =
                    observation.overall_status === DataQualityStatus.Success
                        ? 'success'
                        : observation.overall_status === DataQualityStatus.Failure ||
                            observation.overall_status === DataQualityStatus.Error
                          ? 'error'
                          : observation.overall_status === DataQualityStatus.Warning
                            ? 'warning'
                            : 'default';
                return (
                    <Flex key={observation.output_port_id} gap="small" justify="space-between">
                        {port ? (
                            <Link to={createOutputPortPath(dataProductId, port.id)}>{port.name}</Link>
                        ) : (
                            <Typography.Text>{t('Output Port unavailable')}</Typography.Text>
                        )}
                        <Tag color={color}>{status}</Tag>
                    </Flex>
                );
            })}
        </Flex>
    );
}
