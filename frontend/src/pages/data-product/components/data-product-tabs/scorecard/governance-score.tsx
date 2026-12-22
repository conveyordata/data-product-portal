import { Badge, Flex, Progress, Tag, Tooltip, Typography, theme } from 'antd';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { TabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys';
import {
    CompactScoreOption,
    OrangeOption,
    ScoreIndicatorOption,
    useDesignOptions,
} from '@/pages/data-product/components/data-product-tabs/scorecard/design-options.tsx';
import { useGetGovernanceQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import { createDataProductIdPath } from '@/types/navigation';

type Props = {
    dataProductId: string;
    prominent?: boolean;
};

export enum ScoreBracket {
    Low = 'low',
    Middle = 'middle',
    High = 'high',
}

export function getScoreBracket(score: number) {
    if (score < 33) return ScoreBracket.Low;
    if (score < 66) return ScoreBracket.Middle;
    return ScoreBracket.High;
}

export function useScoreColor() {
    const { token } = theme.useToken();
    const { orange } = useDesignOptions();
    const middle = {
        [OrangeOption.Orange]: { stroke: token.orange6, tag: 'orange' },
        [OrangeOption.Gold]: { stroke: token.gold6, tag: 'gold' },
        [OrangeOption.Volcano]: { stroke: token.volcano6, tag: 'volcano' },
    }[orange];
    const colors = {
        [ScoreBracket.Low]: { stroke: token.colorError, tag: 'error' },
        [ScoreBracket.Middle]: middle,
        [ScoreBracket.High]: { stroke: token.colorSuccess, tag: 'success' },
    };
    return (score: number) => colors[getScoreBracket(score)];
}

export function ScoreIndicator({
    score,
    large = false,
    tooltip,
}: {
    score: number;
    large?: boolean;
    tooltip?: string;
}) {
    const { t } = useTranslation();
    const { indicator, compact } = useDesignOptions();
    const color = useScoreColor()(score);
    const label = `${score}%`;

    let visual: ReactNode;
    if (large) {
        visual = (
            <Progress
                type={indicator === ScoreIndicatorOption.Gauge ? 'dashboard' : 'circle'}
                percent={score}
                size={88}
                strokeWidth={10}
                strokeColor={color.stroke}
                showInfo={indicator !== ScoreIndicatorOption.CircleEmpty}
                format={() => label}
            />
        );
    } else if (compact === CompactScoreOption.Tag) {
        visual = (
            <Tag color={color.tag} style={{ marginInlineEnd: 0 }}>
                {label}
            </Tag>
        );
    } else if (compact === CompactScoreOption.Text) {
        visual = (
            <Typography.Text strong style={{ color: color.stroke }}>
                {label}
            </Typography.Text>
        );
    } else if (compact === CompactScoreOption.Bar) {
        visual = (
            <Flex align="center" gap="small">
                <Progress
                    percent={score}
                    strokeColor={color.stroke}
                    showInfo={false}
                    style={{ width: 56, margin: 0 }}
                />
                <Typography.Text>{label}</Typography.Text>
            </Flex>
        );
    } else {
        visual = <Badge color={color.stroke} text={label} />;
    }

    return (
        <Tooltip
            title={
                tooltip ??
                t(
                    'Governance score: {{score}}%. The share of governance checks this Data Product passes. It is assessed daily.',
                    { score },
                )
            }
        >
            <span style={{ display: 'inline-flex' }}>{visual}</span>
        </Tooltip>
    );
}

export function GovernanceScore({ dataProductId, prominent = false }: Props) {
    const { t } = useTranslation();
    const query = useGetGovernanceQuery(dataProductId);
    const assessment = query.currentData?.assessment;
    const score = assessment?.score == null ? null : Math.round(assessment.score);
    let value = t('Loading score');
    if (!query.currentData && !query.isFetching && !query.isUninitialized) value = t('Score unavailable');
    else if (query.currentData && !assessment) value = t('Not assessed');
    else if (assessment && score == null) value = t('Score unavailable');

    return (
        <Link
            to={createDataProductIdPath(dataProductId, TabKeys.Scorecard)}
            onClick={(event) => event.stopPropagation()}
        >
            <Flex vertical={prominent} align={prominent ? 'center' : undefined} gap="small" wrap="wrap">
                {prominent && <Typography.Text strong>{t('Governance score')}</Typography.Text>}
                {score == null ? <Tag>{value}</Tag> : <ScoreIndicator score={score} large={prominent} />}
                {query.currentData?.stale && <Tag color="warning">{t('Out of date')}</Tag>}
                {query.isError && query.currentData && <Tag color="warning">{t('Could not refresh')}</Tag>}
            </Flex>
        </Link>
    );
}
