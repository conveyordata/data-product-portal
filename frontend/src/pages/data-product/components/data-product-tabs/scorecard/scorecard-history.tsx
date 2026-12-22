import { HistoryOutlined } from '@ant-design/icons';
import { Alert, Card, Empty, Flex, Select, Table, Typography, theme } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { eachMonthOfInterval, format, parseISO, subMonths } from 'date-fns';
import type { TFunction } from 'i18next';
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
import { getGovernanceCheckLabels } from '@/utils/governance-check.helper.ts';

export enum HistoryWindow {
    SixMonths = '6m',
    TwelveMonths = '12m',
    All = 'all',
}

const FIRST_POSSIBLE_DATE = '1970-01-01';
const CHART = { width: 400, height: 160, left: 36, right: 12, top: 24, bottom: 26 };
const PLOT_WIDTH = CHART.width - CHART.left - CHART.right;
const PLOT_HEIGHT = CHART.height - CHART.top - CHART.bottom;
const MAX_MONTH_LABELS = 4;

function sinceDate(period: HistoryWindow) {
    if (period === HistoryWindow.All) return FIRST_POSSIBLE_DATE;
    return format(subMonths(new Date(), period === HistoryWindow.SixMonths ? 6 : 12), 'yyyy-MM-dd');
}

function revisionChanged(chronological: GovernanceAssessmentResponse[], index: number) {
    return index > 0 && chronological[index - 1].assessment_revision !== chronological[index].assessment_revision;
}

function describeRevisionChange(
    t: TFunction,
    before: GovernanceAssessmentResponse,
    after: GovernanceAssessmentResponse,
) {
    const keysBefore = before.checks.map((check) => check.key);
    const keysAfter = after.checks.map((check) => check.key);
    const title = (assessment: GovernanceAssessmentResponse, key: string) =>
        getGovernanceCheckLabels(t, assessment.assessment_revision, key)?.title;
    const added = keysAfter.flatMap((key) => {
        const check = keysBefore.includes(key) ? undefined : title(after, key);
        return check ? [t('The {{check}} check was added.', { check })] : [];
    });
    const removed = keysBefore.flatMap((key) => {
        const check = keysAfter.includes(key) ? undefined : title(before, key);
        return check ? [t('The {{check}} check was removed.', { check })] : [];
    });
    return [...added, ...removed];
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

export function useScoreHistory(dataProductId: string, period: HistoryWindow) {
    return useGetGovernanceHistoryQuery({ id: dataProductId, since: sinceDate(period) });
}

export function HistoryPeriodSelect({
    value,
    onChange,
    disabled,
}: {
    value: HistoryWindow;
    onChange: (period: HistoryWindow) => void;
    disabled: boolean;
}) {
    const { t } = useTranslation();
    return (
        <Select
            aria-label={t('History period')}
            value={value}
            onChange={onChange}
            disabled={disabled}
            style={{ width: 200 }}
            options={[
                { value: HistoryWindow.SixMonths, label: t('Last 6 months') },
                { value: HistoryWindow.TwelveMonths, label: t('Last 12 months') },
                { value: HistoryWindow.All, label: t('Since first assessment') },
            ]}
        />
    );
}

export function ScoreHistoryChart({ dataProductId, period }: { dataProductId: string; period: HistoryWindow }) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const scoreColor = useScoreColor();
    const query = useScoreHistory(dataProductId, period);

    if (isAwaitingData(query)) return <LoadingSpinner />;
    if (hasFailed(query) || !query.currentData) {
        return (
            <EmptyState
                icon={<HistoryOutlined />}
                title={t('Score history')}
                error
                onRetry={query.refetch}
                size="small"
            />
        );
    }

    const chronological = [...query.currentData.assessments].reverse();
    if (chronological.length === 0) {
        return (
            <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={t('No assessments in this period. Assessments run daily.')}
            />
        );
    }

    const times = chronological.map((assessment) => parseISO(assessment.evaluated_at).getTime());
    const start = times[0];
    const end = times[times.length - 1];
    const x = (time: number) =>
        CHART.left + (end === start ? PLOT_WIDTH / 2 : ((time - start) / (end - start)) * PLOT_WIDTH);
    const y = (score: number) => CHART.top + (1 - score / 100) * PLOT_HEIGHT;
    const points = chronological.map((assessment, index) => ({
        assessment,
        x: x(times[index]),
        score: assessment.score == null ? null : Math.round(assessment.score),
    }));
    const segments: string[] = [];
    let segment: string[] = [];
    for (const point of points) {
        if (point.score == null) {
            if (segment.length > 1) segments.push(segment.join(' '));
            segment = [];
        } else {
            segment.push(`${segment.length === 0 ? 'M' : 'L'}${point.x},${y(point.score)}`);
        }
    }
    if (segment.length > 1) segments.push(segment.join(' '));
    const revisionChanges = points.flatMap((point, index) =>
        revisionChanged(chronological, index) ? [{ ...point, before: chronological[index - 1] }] : [],
    );
    const months = eachMonthOfInterval({ start, end })
        .filter((month) => month.getTime() >= start)
        .map((month) => month.getTime());
    const monthStep = Math.ceil(months.length / MAX_MONTH_LABELS);
    const xLabels =
        months.length === 0
            ? [{ time: start, label: formatDate(start) }]
            : months
                  .filter((_, index) => index % monthStep === 0)
                  .map((time) => ({ time, label: format(time, "MMM ''yy") }));
    const latest = points[points.length - 1];

    return (
        <Flex vertical gap="middle">
            <svg
                role="img"
                aria-label={t('Score history from {{start}} to {{end}}, latest score {{score}}', {
                    start: formatDate(start),
                    end: formatDate(end),
                    score: latest.score == null ? '—' : `${latest.score}%`,
                })}
                viewBox={`0 0 ${CHART.width} ${CHART.height}`}
                style={{ width: '100%', height: 'auto', overflow: 'visible' }}
            >
                {[0, 50, 100].map((score) => (
                    <g key={score}>
                        <line
                            x1={CHART.left}
                            x2={CHART.width - CHART.right}
                            y1={y(score)}
                            y2={y(score)}
                            stroke={token.colorBorderSecondary}
                        />
                        <text
                            x={CHART.left - 8}
                            y={y(score)}
                            textAnchor="end"
                            dominantBaseline="middle"
                            fontSize={token.fontSizeSM}
                            fill={token.colorTextSecondary}
                        >
                            {score}%
                        </text>
                    </g>
                ))}
                {xLabels.map((label) => (
                    <text
                        key={label.time}
                        x={x(label.time)}
                        y={CHART.height - 6}
                        textAnchor="middle"
                        fontSize={token.fontSizeSM}
                        fill={token.colorTextSecondary}
                    >
                        {label.label}
                    </text>
                ))}
                {revisionChanges.map((point) => (
                    <g key={point.assessment.evaluated_at}>
                        <line
                            x1={point.x}
                            x2={point.x}
                            y1={CHART.top - 8}
                            y2={CHART.top + PLOT_HEIGHT}
                            stroke={token.orange6}
                            strokeDasharray="4 3"
                        />
                        <text
                            x={point.x}
                            y={CHART.top - 12}
                            textAnchor="middle"
                            fontSize={token.fontSizeSM}
                            fill={token.orange6}
                        >
                            {t('Rev. {{revision}}', { revision: point.assessment.assessment_revision })}
                        </text>
                    </g>
                ))}
                {segments.map((path) => (
                    <path key={path} d={path} fill="none" stroke={token.colorPrimary} strokeWidth={2} />
                ))}
                {points.map(
                    (point) =>
                        point.score != null && (
                            <circle
                                key={point.assessment.evaluated_at}
                                cx={point.x}
                                cy={y(point.score)}
                                r={3.5}
                                fill={scoreColor(point.score).stroke}
                                stroke={token.colorBgContainer}
                                strokeWidth={1}
                            >
                                <title>
                                    {`${formatDate(point.assessment.evaluated_at, DateFormat.DD_MMM_YYYY_HH_MM)}: ${point.score}%`}
                                </title>
                            </circle>
                        ),
                )}
            </svg>
            {revisionChanges.map((point) => (
                <Alert
                    key={point.assessment.evaluated_at}
                    type="warning"
                    showIcon
                    message={[
                        t('Rules changed on {{date}} (revision {{revision}}).', {
                            date: formatDate(point.assessment.evaluated_at),
                            revision: point.assessment.assessment_revision,
                        }),
                        ...describeRevisionChange(t, point.before, point.assessment),
                        t('Part of the score change comes from the new rules.'),
                    ].join(' ')}
                />
            ))}
        </Flex>
    );
}

export function AssessmentHistory({ dataProductId, period }: { dataProductId: string; period: HistoryWindow }) {
    const { t } = useTranslation();
    const query = useScoreHistory(dataProductId, period);
    const assessments = query.currentData?.assessments ?? [];
    if (assessments.length === 0) return null;

    const changes = new Map(
        assessments.map((assessment, index) => [
            assessment.evaluated_at,
            describeChanges(t, assessment, assessments[index + 1]),
        ]),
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
        <Card title={t('Assessments')} styles={{ body: { padding: 0 } }}>
            <Table<GovernanceAssessmentResponse>
                size="small"
                columns={columns}
                dataSource={assessments}
                rowKey="evaluated_at"
                pagination={{ pageSize: 10, hideOnSinglePage: true }}
            />
        </Card>
    );
}
