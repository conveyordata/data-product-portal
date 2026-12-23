import { Flex, Progress, Tag, Tooltip, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { useScoreColor } from '@/hooks/use-score-color.ts';
import { TabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys';
import { useGetGovernanceQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import { createDataProductIdPath } from '@/types/navigation';

type ScoreSize = 'small' | 'large';

type Props = {
    dataProductId: string;
    size?: ScoreSize;
};

export function ScoreIndicator({
    score,
    size = 'small',
    tooltip,
}: {
    score: number;
    size?: ScoreSize;
    tooltip?: string;
}) {
    const { t } = useTranslation();
    const color = useScoreColor()(score);
    const label = `${score}%`;
    const large = size === 'large';
    const visual = large ? (
        <Progress
            type="circle"
            percent={score}
            size={88}
            strokeWidth={10}
            strokeColor={color.stroke}
            format={() => label}
        />
    ) : (
        <Tag color={color.tag} style={{ marginInlineEnd: 0 }}>
            {label}
        </Tag>
    );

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

export function GovernanceScore({ dataProductId, size = 'small' }: Props) {
    const large = size === 'large';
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
            <Flex vertical={large} align={large ? 'center' : undefined} gap="small" wrap="wrap">
                {score == null ? <Tag>{value}</Tag> : <ScoreIndicator score={score} size={size} />}
                {large && <Typography.Text strong>{t('Governance score')}</Typography.Text>}
                {query.currentData?.stale && <Tag color="warning">{t('Out of date')}</Tag>}
                {query.isError && query.currentData && <Tag color="warning">{t('Could not refresh')}</Tag>}
            </Flex>
        </Link>
    );
}
