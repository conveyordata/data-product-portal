import { InfoCircleOutlined } from '@ant-design/icons';
import { Button, Card, ConfigProvider, Empty, Flex, Table, Tooltip, Typography, theme } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import type { ReactNode } from 'react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { ScoreIndicator } from '@/components/governance/governance-score.component.tsx';
import { CheckDetails } from '@/pages/data-product/components/data-product-tabs/scorecard/check-details.component.tsx';
import {
    CheckResult,
    QualityStatus,
} from '@/pages/data-product/components/data-product-tabs/scorecard/check-result.component.tsx';
import {
    type CheckKey,
    CheckReason,
    DataQualityStatus,
    type GovernanceCheckResponse,
    type GovernanceQualityObservation,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { useGetDataProductOutputPortsQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { createOutputPortPath } from '@/types/navigation';
import type { GovernanceCheckLabels } from '@/utils/governance-check.helper.ts';

const VISIBLE_PORTS = 2;

export type AreaCheck = {
    key: CheckKey;
    labels: GovernanceCheckLabels;
    action: ReactNode;
    check: GovernanceCheckResponse;
};

export type Area = {
    key: string;
    title: string;
    description: string;
    checks: AreaCheck[];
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

type CheckRow = AreaCheck & { rows?: (EvidenceRow | MoreRow)[] };

type Row = CheckRow | EvidenceRow | MoreRow;

type Props = {
    area: Area;
    dataProductId: string;
};

function checkFraction(check: GovernanceCheckResponse) {
    return check.redacted || check.reason === CheckReason.Inapplicable ? null : (check.earned_fraction ?? null);
}

function failingObservations(check: GovernanceCheckResponse) {
    if (check.redacted) return [];
    return (check.quality_observations ?? []).filter(
        (observation) => observation.overall_status !== DataQualityStatus.Success,
    );
}

export function AreaCard({ area, dataProductId }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const [expandedChecks, setExpandedChecks] = useState<CheckKey[]>([]);
    const hasEvidence = area.checks.some(({ check }) => failingObservations(check).length > 0);
    const portsQuery = useGetDataProductOutputPortsQuery(dataProductId, { skip: !hasEvidence });

    const rows: CheckRow[] = area.checks.map((item) => {
        const failing = failingObservations(item.check);
        const visible = expandedChecks.includes(item.key) ? failing : failing.slice(0, VISIBLE_PORTS);
        const evidence: (EvidenceRow | MoreRow)[] = visible.map((observation) => ({
            key: `${item.key}-${observation.output_port_id}`,
            observation,
        }));
        if (visible.length < failing.length) {
            evidence.push({ key: `${item.key}-more`, checkKey: item.key, hidden: failing.length - visible.length });
        }
        return { ...item, rows: evidence.length ? evidence : undefined };
    });
    const fractions = area.checks.map(({ check }) => checkFraction(check)).filter((value) => value != null);
    const score =
        fractions.length === 0
            ? null
            : Math.round((100 * fractions.reduce((sum, value) => sum + value, 0)) / fractions.length);

    const last = rows[rows.length - 1];
    const lastKey = last?.rows?.length ? last.rows[last.rows.length - 1].key : last?.key;
    const cell = (wrap: boolean) => (record: Row) => ({
        style: {
            verticalAlign: 'top' as const,
            whiteSpace: wrap ? undefined : ('nowrap' as const),
            borderBottom: record.key === lastKey ? 'none' : undefined,
        },
    });
    const linkStyle = { padding: 0, height: 'auto' };
    const needsAttention = (check: GovernanceCheckResponse) => {
        const fraction = checkFraction(check);
        return fraction != null && fraction < 1;
    };
    const portName = (observation: GovernanceQualityObservation) => {
        const port = portsQuery.currentData?.output_ports.find((item) => item.id === observation.output_port_id);
        if (port) return <Link to={createOutputPortPath(dataProductId, port.id)}>{port.name}</Link>;
        return (
            <Typography.Text type="secondary">
                {portsQuery.isFetching ? t('Loading') : t('Output Port unavailable')}
            </Typography.Text>
        );
    };
    const columns: ColumnsType<Row> = [
        {
            title: t('Check'),
            key: 'check',
            width: '100%',
            onCell: cell(true),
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
                        labels={row.labels}
                        check={row.check}
                        action={needsAttention(row.check) ? row.action : undefined}
                    />
                ),
        },
        {
            title: t('Result'),
            key: 'result',
            onCell: cell(false),
            render: (_, row) =>
                'hidden' in row ? null : 'observation' in row ? (
                    <QualityStatus status={row.observation.overall_status} />
                ) : (
                    <CheckResult check={row.check} />
                ),
        },
    ];

    const title = (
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
    const extra =
        rows.length === 0 ? null : score == null ? (
            <Typography.Text type="secondary">—</Typography.Text>
        ) : (
            <ScoreIndicator
                score={score}
                tooltip={t('{{area}} score: {{score}}%. The share of its checks this Data Product passes.', {
                    area: area.title,
                    score,
                })}
            />
        );

    return (
        <Card
            title={title}
            extra={extra}
            style={{ flex: `1 1 calc(50% - ${token.padding}px)`, minWidth: 360, overflow: 'hidden' }}
            styles={{ body: { padding: 0, paddingTop: token.lineWidth } }}
        >
            {rows.length === 0 ? (
                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={t('No checks in this area yet.')} />
            ) : (
                <ConfigProvider theme={{ components: { Table: { cellPaddingInlineSM: token.paddingLG } } }}>
                    <Table<Row>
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
                </ConfigProvider>
            )}
        </Card>
    );
}
