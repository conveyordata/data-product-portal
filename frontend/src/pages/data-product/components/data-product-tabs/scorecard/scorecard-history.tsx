import { HistoryOutlined } from '@ant-design/icons';
import { Alert, Card, Empty, Flex, Select, Table, Tag, Tooltip, Typography, theme } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { format, parseISO, subMonths } from 'date-fns';
import type { TFunction } from 'i18next';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { EmptyState, hasFailed, isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import {
    ScoreIndicator,
    useScoreColor,
} from '@/pages/data-product/components/data-product-tabs/scorecard/governance-score.tsx';
import {
    type GovernanceAssessmentResponse,
    useGetGovernanceHistoryQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { DateFormat, formatDate } from '@/utils/date.helper';
import { getGovernanceCheckLabels, getGovernanceRevisionChange } from '@/utils/governance-check.helper.ts';

export enum HistoryWindow {
    SixMonths = '6m',
    TwelveMonths = '12m',
    All = 'all',
}

const CHART_HEIGHT = 200;
const FIRST_POSSIBLE_DATE = '1970-01-01';

type MonthBar = {
    key: string;
    label: string;
    score: number | null;
    revisionChange?: number;
};

function sinceDate(period: HistoryWindow) {
    if (period === HistoryWindow.All) return FIRST_POSSIBLE_DATE;
    return format(subMonths(new Date(), period === HistoryWindow.SixMonths ? 6 : 12), 'yyyy-MM-dd');
}

function revisionChanged(chronological: GovernanceAssessmentResponse[], index: number) {
    return index > 0 && chronological[index - 1].assessment_revision !== chronological[index].assessment_revision;
}

function monthBars(chronological: GovernanceAssessmentResponse[]): MonthBar[] {
    const months = new Map<string, MonthBar>();
    chronological.forEach((assessment, index) => {
        const date = parseISO(assessment.evaluated_at);
        const key = format(date, 'yyyy-MM');
        const bar = months.get(key) ?? { key, label: format(date, 'MMM yyyy'), score: null };
        bar.score = assessment.score == null ? null : Math.round(assessment.score);
        if (revisionChanged(chronological, index)) bar.revisionChange = assessment.assessment_revision;
        months.set(key, bar);
    });
    return [...months.values()];
}

function formatFraction(t: TFunction, fraction: number | null | undefined) {
    if (fraction == null) return t('Not applicable');
    if (fraction === 1) return t('Passed');
    if (fraction === 0) return t('Failed');
    return `${Math.round(fraction * 100)}%`;
}

function describeChanges(t: TFunction, assessment: GovernanceAssessmentResponse, older?: GovernanceAssessmentResponse) {
    if (!older) return [t('First assessment in this period')];
    if (older.assessment_revision !== assessment.assessment_revision) {
        return [t('Assessment rules updated to revision {{revision}}', { revision: assessment.assessment_revision })];
    }
    const changes = assessment.checks.flatMap((check) => {
        const previous = older.checks.find((item) => item.key === check.key);
        if (!previous || check.redacted || previous.redacted) return [];
        if (previous.earned_fraction === check.earned_fraction) return [];
        const title = getGovernanceCheckLabels(t, assessment.assessment_revision, check.key)?.title;
        if (!title) return [];
        return [
            t('{{check}}: {{before}} → {{after}}', {
                check: title,
                before: formatFraction(t, previous.earned_fraction),
                after: formatFraction(t, check.earned_fraction),
            }),
        ];
    });
    return changes.length > 0 ? changes : [t('No change')];
}

export function ScorecardHistory({ dataProductId }: { dataProductId: string }) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const scoreColor = useScoreColor();
    const [period, setPeriod] = useState(HistoryWindow.SixMonths);
    const query = useGetGovernanceHistoryQuery({ id: dataProductId, since: sinceDate(period) });

    const windowSelect = (
        <Select
            aria-label={t('History period')}
            value={period}
            onChange={setPeriod}
            disabled={query.isFetching}
            style={{ width: 220 }}
            options={[
                { value: HistoryWindow.SixMonths, label: t('Last 6 months') },
                { value: HistoryWindow.TwelveMonths, label: t('Last 12 months') },
                { value: HistoryWindow.All, label: t('Since first assessment') },
            ]}
        />
    );

    if (isAwaitingData(query)) return <LoadingSpinner />;
    if (hasFailed(query) || !query.currentData) {
        return <EmptyState icon={<HistoryOutlined />} title={t('Score history')} error onRetry={query.refetch} />;
    }

    const assessments = query.currentData.assessments;
    const chronological = [...assessments].reverse();
    const bars = monthBars(chronological);
    const changes = new Map(
        assessments.map((assessment, index) => [
            assessment.evaluated_at,
            describeChanges(t, assessment, assessments[index + 1]),
        ]),
    );
    const revisionChanges = chronological.flatMap((assessment, index) =>
        revisionChanged(chronological, index) ? [assessment] : [],
    );

    const columns: ColumnsType<GovernanceAssessmentResponse> = [
        {
            title: t('Evaluated'),
            key: 'evaluated',
            render: (_, assessment) => formatDate(assessment.evaluated_at, DateFormat.DD_MMM_YYYY_HH_MM),
        },
        {
            title: t('Score'),
            key: 'score',
            width: 100,
            render: (_, assessment) =>
                assessment.score == null ? (
                    <Typography.Text type="secondary">—</Typography.Text>
                ) : (
                    <ScoreIndicator score={Math.round(assessment.score)} />
                ),
        },
        {
            title: t('What changed'),
            key: 'changes',
            render: (_, assessment) => (
                <Flex vertical>
                    {(changes.get(assessment.evaluated_at) ?? []).map((change) => (
                        <Typography.Text key={change}>{change}</Typography.Text>
                    ))}
                </Flex>
            ),
        },
        {
            title: t('Revision'),
            key: 'revision',
            width: 100,
            render: (_, assessment) => assessment.assessment_revision,
        },
    ];

    return (
        <Flex vertical gap="large">
            <Flex justify="end">{windowSelect}</Flex>
            {assessments.length === 0 ? (
                <Card>
                    <Empty
                        image={Empty.PRESENTED_IMAGE_SIMPLE}
                        description={t('No assessments in this period. Assessments run daily.')}
                    />
                </Card>
            ) : (
                <>
                    <Card
                        title={t('Score')}
                        extra={
                            <Typography.Text type="secondary">
                                {t('Last completed assessment of each month')}
                            </Typography.Text>
                        }
                    >
                        {bars.length < 2 ? (
                            <Empty
                                image={Empty.PRESENTED_IMAGE_SIMPLE}
                                description={t('The chart appears once there are assessments from two months.')}
                            />
                        ) : (
                            <Flex
                                role="img"
                                aria-label={t('Score per month: {{months}}', {
                                    months: bars
                                        .map((bar) => `${bar.label} ${bar.score == null ? '—' : `${bar.score}%`}`)
                                        .join(', '),
                                })}
                                gap="large"
                                align="end"
                            >
                                {bars.map((bar) => (
                                    <Flex
                                        key={bar.key}
                                        vertical
                                        align="center"
                                        gap="small"
                                        style={{ flex: '1 1 0', minWidth: 0 }}
                                    >
                                        {bar.revisionChange && (
                                            <Tooltip
                                                title={t('Assessment rules changed (revision {{revision}})', {
                                                    revision: bar.revisionChange,
                                                })}
                                            >
                                                <Tag color="orange" style={{ marginInlineEnd: 0 }}>
                                                    {t('Rev. {{revision}}', { revision: bar.revisionChange })}
                                                </Tag>
                                            </Tooltip>
                                        )}
                                        <Typography.Text strong>
                                            {bar.score == null ? '—' : `${bar.score}%`}
                                        </Typography.Text>
                                        <div
                                            style={{
                                                width: '100%',
                                                maxWidth: 64,
                                                height: ((bar.score ?? 0) / 100) * CHART_HEIGHT,
                                                background:
                                                    bar.score == null ? undefined : scoreColor(bar.score).stroke,
                                                borderRadius: `${token.borderRadiusSM}px ${token.borderRadiusSM}px 0 0`,
                                            }}
                                        />
                                        <Typography.Text type="secondary" style={{ textAlign: 'center' }}>
                                            {bar.label}
                                        </Typography.Text>
                                    </Flex>
                                ))}
                            </Flex>
                        )}
                    </Card>
                    {revisionChanges.map((assessment) => (
                        <Alert
                            key={assessment.evaluated_at}
                            type="warning"
                            showIcon
                            message={t('Assessment rules changed on {{date}} (revision {{revision}})', {
                                date: formatDate(assessment.evaluated_at),
                                revision: assessment.assessment_revision,
                            })}
                            description={[
                                getGovernanceRevisionChange(t, assessment.assessment_revision),
                                t(
                                    'Scores before and after this date were calculated with different checks, so part of the change is not caused by this Data Product.',
                                ),
                            ]
                                .filter(Boolean)
                                .join(' ')}
                        />
                    ))}
                    <Card title={t('Assessments')} styles={{ body: { padding: 0 } }}>
                        <Table<GovernanceAssessmentResponse>
                            size="small"
                            columns={columns}
                            dataSource={assessments}
                            rowKey="evaluated_at"
                            pagination={{ pageSize: 10, hideOnSinglePage: true }}
                        />
                    </Card>
                </>
            )}
        </Flex>
    );
}
