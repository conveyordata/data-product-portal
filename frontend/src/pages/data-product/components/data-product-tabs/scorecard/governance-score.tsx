import { Flex, Tag, Tooltip, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { TabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys';
import { useGetGovernanceQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import { createDataProductIdPath } from '@/types/navigation';

type Props = {
    dataProductId: string;
    prominent?: boolean;
};

export function GovernanceScore({ dataProductId, prominent = false }: Props) {
    const { t } = useTranslation();
    const query = useGetGovernanceQuery(dataProductId);
    const assessment = query.currentData?.assessment;
    const score = assessment?.score;
    const displayedScore = score == null ? null : Number(score.toFixed(1));
    const color =
        displayedScore == null
            ? undefined
            : displayedScore >= 80
              ? 'success'
              : displayedScore >= 50
                ? 'warning'
                : 'error';
    let value = t('Loading score');
    if (!query.currentData && !query.isFetching && !query.isUninitialized) value = t('Score unavailable');
    else if (query.currentData && !assessment) value = t('Not assessed');
    else if (assessment && score == null) value = t('Score unavailable');
    else if (score != null) value = `${score.toFixed(1)}%`;

    return (
        <Link
            to={createDataProductIdPath(dataProductId, TabKeys.Scorecard)}
            onClick={(event) => event.stopPropagation()}
        >
            <Flex vertical={prominent} gap="small" wrap="wrap">
                {prominent && <Typography.Text strong>{t('Governance score')}</Typography.Text>}
                {prominent ? (
                    <Typography.Title level={2} style={{ margin: 0 }}>
                        {value}
                    </Typography.Title>
                ) : displayedScore == null ? (
                    <Tag>{value}</Tag>
                ) : (
                    <Tooltip title={t('Score colours: green from 80%, amber from 50%, red below 50%.')}>
                        <Tag color={color}>{value}</Tag>
                    </Tooltip>
                )}
                {query.currentData?.stale && <Tag color="warning">{t('Out of date')}</Tag>}
                {query.isError && query.currentData && <Tag color="warning">{t('Could not refresh')}</Tag>}
            </Flex>
        </Link>
    );
}
