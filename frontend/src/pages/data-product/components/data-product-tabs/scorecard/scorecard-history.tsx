import { Line, type LineConfig } from '@ant-design/charts';
import { HistoryOutlined } from '@ant-design/icons';
import { Alert, Flex, Select, Typography, theme } from 'antd';
import { format, parseISO, subMonths } from 'date-fns';
import type { TFunction } from 'i18next';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { EmptyState, hasFailed, isAwaitingData } from '@/components/empty-state/empty-state.component.tsx';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import {
    type CheckKey,
    type GovernanceAssessmentResponse,
    useGetGovernanceHistoryQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { formatDate } from '@/utils/date.helper';
import { getGovernanceCheckLabels } from '@/utils/governance-check.helper.ts';

export enum HistoryWindow {
    SixMonths = '6m',
    TwelveMonths = '12m',
    All = 'all',
}

const FIRST_POSSIBLE_DATE = '1970-01-01';
const MIN_HISTORY_POINTS = 3;
const CHART_HEIGHT = 240;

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
    const title = (assessment: GovernanceAssessmentResponse, key: CheckKey) =>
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

function ScoreLine(config: LineConfig) {
    const container = useRef<HTMLDivElement>(null);
    const [width, setWidth] = useState(0);
    useEffect(() => {
        const node = container.current;
        if (!node) return;
        const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
        observer.observe(node);
        return () => observer.disconnect();
    }, []);
    return (
        <div ref={container} style={{ minHeight: CHART_HEIGHT }}>
            {width > 0 && <Line {...config} autoFit={false} width={width} />}
        </div>
    );
}

export function ScoreHistoryChart({ dataProductId, period }: { dataProductId: string; period: HistoryWindow }) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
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
    if (chronological.length < MIN_HISTORY_POINTS) {
        return (
            <Typography.Text type="secondary">
                {t('The score history appears once there are three assessments in this period.')}
            </Typography.Text>
        );
    }

    const data = chronological.map((assessment) => ({
        date: parseISO(assessment.evaluated_at),
        score: assessment.score == null ? null : Math.round(assessment.score),
    }));
    const revisionChanges = chronological.flatMap((assessment, index) =>
        revisionChanged(chronological, index) ? [{ assessment, before: chronological[index - 1] }] : [],
    );
    const latest = data[data.length - 1];
    const config: LineConfig = {
        data,
        xField: 'date',
        yField: 'score',
        height: CHART_HEIGHT,
        scale: { y: { domainMin: 0, domainMax: 100 } },
        style: { stroke: token.colorTextTertiary, lineWidth: 2 },
        insetTop: token.paddingXL,
        axis: {
            x: { title: t('Date'), labelFontSize: 13, labelFormatter: (date: Date) => format(date, "MMM ''yy") },
            y: {
                title: t('Score'),
                labelFontSize: 13,
                tickCount: 3,
                labelFormatter: (score: number) => `${score}%`,
            },
        },
        tooltip: {
            title: (datum: { date: Date }) => formatDate(datum.date),
            items: [{ channel: 'y', name: t('Score'), valueFormatter: (score: number) => `${score}%` }],
        },
        annotations: revisionChanges.map(({ assessment }) => ({
            type: 'lineX',
            data: [parseISO(assessment.evaluated_at)],
            style: { stroke: token.orange6, strokeOpacity: 1, lineWidth: token.lineWidthBold, lineDash: [4, 4] },
            label: {
                text: t('Rev. {{revision}}', { revision: assessment.assessment_revision }),
                position: 'top',
                textAlign: 'center',
                dy: -token.paddingMD,
                fill: token.orange6,
                fillOpacity: 1,
            },
        })),
        animation: { appear: { animation: 'path-in', duration: 1000 } },
    };

    return (
        <Flex vertical gap="middle">
            <div
                role="img"
                aria-label={t('Score history from {{start}} to {{end}}, latest score {{score}}', {
                    start: formatDate(data[0].date),
                    end: formatDate(latest.date),
                    score: latest.score == null ? '—' : `${latest.score}%`,
                })}
            >
                <ScoreLine {...config} />
            </div>
            {revisionChanges.map(({ assessment, before }) => (
                <Alert
                    key={assessment.evaluated_at}
                    type="warning"
                    showIcon
                    message={[
                        t('Rules changed on {{date}} (revision {{revision}}).', {
                            date: formatDate(assessment.evaluated_at),
                            revision: assessment.assessment_revision,
                        }),
                        ...describeRevisionChange(t, before, assessment),
                        t('Part of the score change comes from the new rules.'),
                    ].join(' ')}
                />
            ))}
        </Flex>
    );
}
