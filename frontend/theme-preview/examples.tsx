import { DeleteOutlined, PlusOutlined, TeamOutlined, WarningOutlined } from '@ant-design/icons';
import {
    Alert,
    Badge,
    Button,
    type ButtonProps,
    Card,
    Descriptions,
    Flex,
    Form,
    Input,
    Progress,
    Select,
    Table,
    Tabs,
    Tag,
    Typography,
    theme,
} from 'antd';
import type { ReactNode } from 'react';
import { EmptyState } from '@/components/empty-state/empty-state.component.tsx';
import { QualityBadge } from '@/components/quality-badge/quality-badge.component.tsx';
import { UserAvatar } from '@/components/user-avatar/user-avatar.component.tsx';
import { useScoreColor } from '@/hooks/use-score-color.ts';
import { DataQualityStatus } from '@/store/api/services/generated/dataProductsOutputPortsDataQualityApi.ts';
import { HOVERED } from './contrast.ts';

const { Link, Text } = Typography;

const STATUSES = ['warning', 'error', 'success', 'processing', 'default'] as const;
const VARIANTS = ['solid', 'outlined', 'filled', 'text', 'link'] as const;

function Row({ children }: { children: ReactNode }) {
    return (
        <Flex wrap gap="small" align="center">
            {children}
        </Flex>
    );
}

function Tags({ variant }: { variant?: 'outlined' }) {
    return (
        <Row>
            {STATUSES.map((status) => (
                <Tag key={status} color={status} variant={variant}>
                    {status}
                </Tag>
            ))}
        </Row>
    );
}

function Buttons({ color, className }: Pick<ButtonProps, 'color' | 'className'>) {
    return (
        <Row>
            {VARIANTS.map((variant) => (
                <Button key={variant} color={color} variant={variant} className={className}>
                    {variant}
                </Button>
            ))}
        </Row>
    );
}

function Score({ score }: { score: number }) {
    const { stroke, tag } = useScoreColor()(score);
    return (
        <Row>
            <Progress type="circle" size={72} strokeWidth={10} percent={score} strokeColor={stroke} format={String} />
            <Tag color={tag}>{score}%</Tag>
        </Row>
    );
}

function Person() {
    const { token } = theme.useToken();
    return (
        <Row>
            <UserAvatar
                user={{ id: '', email: '', external_id: '', first_name: 'Jane', last_name: 'Doe', has_seen_tour: true }}
                color={token.colorPrimary}
            />
            <Flex vertical>
                <Text>Jane Doe</Text>
                <Text type="secondary">jane.doe@example.com</Text>
            </Flex>
        </Row>
    );
}

function TableRow({ className }: { className?: string }) {
    return (
        <Table
            size="small"
            pagination={false}
            rowKey="name"
            dataSource={[{ name: 'Orders' }]}
            columns={[
                {
                    title: 'Sorted',
                    dataIndex: 'name',
                    sorter: true,
                    sortOrder: 'ascend',
                    onCell: () => ({ className }),
                },
                {
                    title: 'Text',
                    onCell: () => ({ className }),
                    render: () => (
                        <Row>
                            <Text type="secondary">Secondary</Text>
                            <Text type="warning">Warning</Text>
                            <Text type="danger">Error</Text>
                            <Text type="success">Success</Text>
                            <Link>Link</Link>
                        </Row>
                    ),
                },
            ]}
        />
    );
}

function Field({ status, help }: { status?: 'warning' | 'error'; help: string }) {
    return (
        <Form layout="vertical">
            <Form.Item label="Name" validateStatus={status} hasFeedback={!!status} help={help}>
                <Input defaultValue="Customer orders" />
            </Form.Item>
        </Form>
    );
}

export const EXAMPLES: Record<string, Record<string, ReactNode>> = {
    Text: {
        Default: <Text>Daily orders per customer</Text>,
        Secondary: <Text type="secondary">Updated 2 days ago</Text>,
        Warning: <Text type="warning">Expiring soon</Text>,
        Error: <Text type="danger">Bucket is required</Text>,
        Success: <Text type="success">Access approved</Text>,
        Link: <Link>View all requests</Link>,
        'Link, hovered': <Link className={HOVERED}>View all requests</Link>,
        Disabled: <Text disabled>Not available</Text>,
    },
    Button: {
        Primary: <Buttons color="primary" />,
        'Primary, hovered': <Buttons color="primary" className={HOVERED} />,
        Danger: <Buttons color="danger" />,
        'Danger, hovered': <Buttons color="danger" className={HOVERED} />,
        Green: <Buttons color="green" />,
        'Green, hovered': <Buttons color="green" className={HOVERED} />,
        Default: <Button icon={<PlusOutlined />}>Add member</Button>,
        'Default, hovered': (
            <Button icon={<PlusOutlined />} className={HOVERED}>
                Add member
            </Button>
        ),
        'Danger link': (
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>
                Delete
            </Button>
        ),
    },
    Tag: {
        Default: <Tags />,
        Outlined: <Tags variant="outlined" />,
        'With icon': (
            <Tag color="warning" icon={<WarningOutlined />}>
                Restart needed
            </Tag>
        ),
        Lifecycle: <Tag color="green">Ready</Tag>,
    },
    Alert: {
        Warning: <Alert type="warning" showIcon title="Could not refresh the scorecard." />,
        Error: <Alert type="error" showIcon title="The Output Port could not be deleted." />,
        Success: <Alert type="success" showIcon title="The Output Port has been created." />,
        Info: <Alert type="info" showIcon title="Governance checks run once a day." />,
    },
    Badge: {
        Status: (
            <Row>
                {STATUSES.map((status) => (
                    <Badge key={status} status={status} text={status} />
                ))}
            </Row>
        ),
        Count: (
            <Badge count={3}>
                <Button>Notifications</Button>
            </Badge>
        ),
        Quality: (
            <Row>
                {[DataQualityStatus.Warning, DataQualityStatus.Failure, DataQualityStatus.Success].map((status) => (
                    <QualityBadge key={status} status={status} createdAt={new Date().toISOString()} detailsUrl="#" />
                ))}
                <QualityBadge />
            </Row>
        ),
    },
    Table: { Row: <TableRow />, 'Row, hovered': <TableRow className="ant-table-cell-row-hover" /> },
    'Governance score': { Low: <Score score={28} />, Middle: <Score score={50} />, High: <Score score={92} /> },
    Form: {
        'Help text': <Field help="Used in the names of Technical Assets" />,
        Warning: <Field status="warning" help="This name is already used in another Domain" />,
        Error: <Field status="error" help="Please provide a name" />,
        Placeholder: <Input.Search placeholder="Search Output Ports" />,
        Select: <Select open={false} placeholder="Select a Domain" options={[]} />,
        Disabled: <Input disabled defaultValue="Read only" />,
    },
    Layout: {
        Tabs: (
            <Tabs
                items={[
                    { key: 'about', label: 'About' },
                    { key: 'team', label: 'Team' },
                ]}
            />
        ),
        Descriptions: (
            <Descriptions
                layout="vertical"
                size="small"
                items={[
                    { key: 'domain', label: 'Domain', children: 'Sales' },
                    { key: 'usage', label: 'Usage', children: '4 consumers' },
                ]}
            />
        ),
        Card: (
            <Card size="small" title="Customer orders">
                <Text type="secondary">4 Output Ports</Text>
            </Card>
        ),
        Person: <Person />,
    },
    'Empty state': {
        'Nothing yet': (
            <EmptyState icon={<TeamOutlined />} title="No consumers yet" description="Consumers appear here." />
        ),
        'Failed load': (
            <EmptyState icon={<TeamOutlined />} title="" subject="consumers" error onRetry={() => undefined} />
        ),
    },
};
