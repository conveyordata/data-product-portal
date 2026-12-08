import { CheckOutlined, CloseOutlined } from '@ant-design/icons';
import {
    Avatar,
    Badge,
    Button,
    Card,
    Collapse,
    Descriptions,
    type DescriptionsProps,
    Flex,
    Form,
    Input,
    Modal,
    Tooltip,
    Typography,
    theme,
} from 'antd';
import type { GlobalToken } from 'antd/es/theme/interface';
import { addDays, isPast } from 'date-fns';
import type { TFunction } from 'i18next';
import { type CSSProperties, type ReactNode, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import AccessMode from '@/components/access-modes/access-mode.component.tsx';
import BlurredText from '@/components/blurred/blurred-text';
import EllipsisParagraph from '@/components/ellipsis-paragraph/ellipsis-paragraph.component';
import {
    AbstractProductIcon,
    DataProductOutlined,
    OutputPortOutlined,
    TechnicalAssetOutlined,
} from '@/components/icons';
import { IdentityIcon } from '@/components/identity-avatar/identity-avatar.component.tsx';
import { DeactivatedTag } from '@/components/user-avatar/deactivated-tag.component.tsx';
import { AccessDurationType } from '@/store/api/services/generated/configurationAccessDurationsApi.ts';
import { InputPortStatus } from '@/store/api/services/generated/dataProductsApi.ts';
import { RenewalStatus } from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import type { AbstractDataProductType, InputPortRequest } from '@/store/api/services/generated/usersApi.ts';
import {
    createDataOutputIdPath,
    createDataProductIdPath,
    createExplorationIdPath,
    createOutputPortPath,
} from '@/types/navigation.ts';
import {
    type Request,
    RequestType_DataProductRoleAssignment,
    RequestType_InputPort,
    RequestType_TechnicalAssetOutputPort,
} from '@/types/request-types/request-types.tsx';
import { formatDate } from '@/utils/date.helper.ts';
import { getIdentityDisplayName, getIdentitySecondaryLabel, getIdentityTypeLabel } from '@/utils/identity.ts';
import { getInputPortStatusBadgeStatus, getInputPortStatusLabel } from '@/utils/status.helper.ts';

type Props = {
    action?: Request | null;
    open: boolean;
    onClose: () => void;
    onAccept?: (action: Request, decisionNote?: string) => void;
    onReject?: (action: Request, decisionNote?: string) => void;
    readOnly?: boolean;
};

type RequestDetails = {
    requester?: { deactivated_at?: string | null } | null;
    requesterName: string;
    requesterEmail: string;
    source: {
        name: string | ReactNode;
        email: string;
        type: string;
        icon: React.ReactNode;
        badge?: string;
        linkTo?: string;
    };
    target: {
        name: string;
        type: string;
        icon: React.ReactNode;
        linkTo?: string;
    };
    accessType?: ReactNode;
    justification: string;
    hasJustification: boolean;
    requestedOn: string;
    title: string;
    accessDurationDays?: number | null;
    isPermanent?: boolean;
    renewalStatus?: string | null;
    currentAccessPeriod?: {
        label: string;
        wasRevoked: boolean;
        validUntil: string | null;
    } | null;
};

function formatAccessPeriodLabel(
    t: (key: string) => string,
    current: {
        valid_from?: string | null;
        valid_until: string | null;
        access_duration_type: 'permanent' | 'time_bound';
    },
): string {
    if (current.access_duration_type === AccessDurationType.Permanent) {
        return t('Permanent');
    }
    if (current.valid_from && current.valid_until) {
        return `${formatDate(current.valid_from)} - ${formatDate(current.valid_until)}`;
    }
    if (current.valid_until) {
        return `${t('Until')} ${formatDate(current.valid_until)}`;
    }
    return t('Unknown');
}

function getPreviousRequestStatus(period: { wasRevoked: boolean; validUntil: string | null }): InputPortStatus {
    if (period.wasRevoked) {
        return InputPortStatus.Revoked;
    }
    if (period.validUntil && isPast(new Date(period.validUntil))) {
        return InputPortStatus.Expired;
    }
    return InputPortStatus.Approved;
}

const abstractDataProductTypeName = (type: AbstractDataProductType) => {
    switch (type) {
        case 'data_products':
            return 'Data Product';
        case 'explorations':
            return 'Exploration';
        default:
            return '';
    }
};

const hiddenDataProductName = (name: string, t: TFunction, token: GlobalToken): ReactNode => (
    <Tooltip
        title={t(
            'This is a hidden Data Product, validate this requests based on its business justification. You can always contact the requester for details.',
        )}
    >
        <Flex vertical>
            <BlurredText strong>{name}</BlurredText>
            <Typography.Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
                {t('This is a hidden Data Product')}
            </Typography.Text>
        </Flex>
    </Tooltip>
);

function LinkableCard({ linkTo, style, children }: { linkTo?: string; style?: CSSProperties; children: ReactNode }) {
    if (!linkTo) {
        return (
            <Card size="small" variant="outlined" style={style}>
                {children}
            </Card>
        );
    }
    return (
        <Link to={linkTo} target="_blank" rel="noopener noreferrer" style={{ color: 'inherit', ...style }}>
            <Card size="small" variant="outlined" hoverable style={{ height: '100%' }}>
                {children}
            </Card>
        </Link>
    );
}

const isInputPortRequest = (action: Request): action is InputPortRequest =>
    action.request_type === RequestType_InputPort;

function getRequestDetails(action: Request, t: TFunction, token: GlobalToken): RequestDetails | undefined {
    if (isInputPortRequest(action)) {
        return {
            requester: action.requested_by,
            requesterName: `${action.requested_by.first_name} ${action.requested_by.last_name}`,
            requesterEmail: action.requested_by.email,
            source: {
                name: action.input_port.consuming_abstract_data_product.is_redacted
                    ? hiddenDataProductName(action.input_port.consuming_abstract_data_product.name, t, token)
                    : action.input_port.consuming_abstract_data_product.name,
                email: action.requested_by.email,
                type: t(
                    abstractDataProductTypeName(
                        action.input_port.consuming_abstract_data_product.abstract_data_product_type,
                    ),
                ),
                icon: (
                    <AbstractProductIcon
                        type={action.input_port.consuming_abstract_data_product.abstract_data_product_type}
                    />
                ),
                linkTo: action.input_port.consuming_abstract_data_product.is_redacted
                    ? undefined
                    : action.input_port.consuming_abstract_data_product.abstract_data_product_type === 'explorations'
                      ? createExplorationIdPath(action.input_port.consuming_abstract_data_product_id)
                      : createDataProductIdPath(action.input_port.consuming_abstract_data_product_id),
            },
            target: {
                name: action.input_port.output_port.name,
                type: t('Output Port'),
                icon: <OutputPortOutlined />,
                linkTo: createOutputPortPath(
                    action.input_port.output_port.data_product_id,
                    action.input_port.output_port_id,
                ),
            },
            accessType: action.access_mode && (
                <AccessMode
                    accessMode={action.access_mode}
                    tagProps={{ style: { fontSize: 16, fontWeight: 700, paddingInline: 10, paddingBlock: 2 } }}
                />
            ),
            justification: action.justification || t('No justification provided'),
            hasJustification: true,
            requestedOn: action.requested_on,
            title: t('Review Output Port Access Request'),
            accessDurationDays: action.requested_duration_days,
            isPermanent: action.access_duration_type === AccessDurationType.Permanent,
            renewalStatus: action.input_port.renewal_status,
            currentAccessPeriod:
                action.input_port.current_request.id !== action.id
                    ? {
                          label: formatAccessPeriodLabel(t, action.input_port.current_request),
                          wasRevoked: action.input_port.current_request.revoked_at != null,
                          validUntil: action.input_port.current_request.valid_until,
                      }
                    : null,
        };
    }

    if (action.request_type === RequestType_TechnicalAssetOutputPort) {
        return {
            requester: action.requested_by,
            requesterName: `${action.requested_by.first_name} ${action.requested_by.last_name}`,
            requesterEmail: action.requested_by.email,
            source: {
                name: action.technical_asset.name,
                email: action.requested_by.email,
                type: t('Technical Asset'),
                icon: <TechnicalAssetOutlined />,
                linkTo: createDataOutputIdPath(action.technical_asset_id, action.technical_asset.owner_id),
            },
            target: {
                name: action.output_port.name,
                type: t('Output Port'),
                icon: <OutputPortOutlined />,
                linkTo: createOutputPortPath(action.output_port.data_product_id, action.output_port_id),
            },
            justification: '',
            hasJustification: false,
            requestedOn: action.requested_on,
            title: t('Review Technical Asset Request'),
        };
    }

    if (action.request_type === RequestType_DataProductRoleAssignment) {
        const roleName = action.role?.name ?? t('a role');
        const identity = action.identity;

        return {
            requester: action.requested_by,
            requesterName: action.requested_by
                ? `${action.requested_by.first_name} ${action.requested_by.last_name}`
                : '',
            requesterEmail: action.requested_by?.email ?? '',
            source: {
                name: getIdentityDisplayName(identity),
                email: getIdentitySecondaryLabel(identity),
                type: getIdentityTypeLabel(identity, t),
                icon: <IdentityIcon type={identity.type} />,
            },
            target: {
                name: action.data_product.name,
                type: t('Data Product'),
                icon: <DataProductOutlined />,
                linkTo: createDataProductIdPath(action.data_product.id),
            },
            accessType: roleName,
            justification: '',
            hasJustification: false,
            requestedOn: action.requested_on ?? '',
            title: t('Review Role Assignment Request'),
        };
    }

    return undefined;
}

export function ReviewRequestModal({ action, open, onClose, onAccept, onReject, readOnly = false }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const tileLabelStyle = { fontSize: token.fontSizeSM, textTransform: 'uppercase' as const };
    const tileStyle = { flex: 3, minWidth: 0 };
    const [form] = Form.useForm<{ decisionNote: string }>();
    const [isAccepting, setIsAccepting] = useState(false);
    const [showPreviousRequest, setShowPreviousRequest] = useState(false);

    if (!action) {
        return null;
    }

    const details = getRequestDetails(action, t, token);

    const handleAccept = () => {
        const { decisionNote } = form.getFieldsValue();
        onAccept?.(action, decisionNote);
        onClose();
        form.resetFields();
    };

    const handleReject = () => {
        const { decisionNote } = form.getFieldsValue();
        if (isInputPortRequest(action) && !decisionNote?.trim()) {
            form.setFields([{ name: 'decisionNote', errors: [t('A decision note is required when declining')] }]);
            return;
        }
        setIsAccepting(true);
        onReject?.(action, decisionNote);
        onClose();
        form.resetFields();
        setIsAccepting(false);
    };

    if (!details) return null;

    const sourceLinkTo = details.source.linkTo;
    const targetLinkTo = details.target.linkTo;

    const previousRequestAction: Request | null =
        action.request_type === RequestType_InputPort && details.currentAccessPeriod
            ? {
                  ...action.input_port.current_request,
                  request_type: RequestType_InputPort,
                  input_port: { ...action.input_port, renewal_status: null },
              }
            : null;

    const previousRequestStatus = details.currentAccessPeriod
        ? getPreviousRequestStatus(details.currentAccessPeriod)
        : null;

    const previousDetails = previousRequestAction ? getRequestDetails(previousRequestAction, t, token) : undefined;

    const previousDetailItems: DescriptionsProps['items'] = previousDetails
        ? [
              {
                  key: 'requested-on',
                  label: t('Requested On'),
                  children: formatDate(previousDetails.requestedOn),
              },
              {
                  key: 'requested-by',
                  label: t('Requested By'),
                  children: <RequestedBy details={previousDetails} fontSize={token.fontSizeSM} />,
              },
              ...(previousDetails.isPermanent === true ||
              (previousDetails.isPermanent === false && previousDetails.accessDurationDays != null)
                  ? [
                        {
                            key: 'requested-duration',
                            label: t('Requested Duration'),
                            children: previousDetails.isPermanent
                                ? t('Permanent')
                                : `${previousDetails.accessDurationDays} ${t('days')}`,
                        },
                    ]
                  : []),
          ]
        : [];

    const detailItems: DescriptionsProps['items'] = [
        ...(details.hasJustification
            ? [
                  {
                      key: 'justification',
                      label: t('Business Justification'),
                      span: 2,
                      children: <EllipsisParagraph text={details.justification} />,
                  },
              ]
            : []),
        {
            key: 'requested-on',
            label: t('Requested On'),
            children: formatDate(details.requestedOn),
        },
        {
            key: 'requested-by',
            label: t('Requested By'),
            children: <RequestedBy details={details} fontSize={token.fontSizeSM} />,
        },
        ...(details.isPermanent === true || (details.isPermanent === false && details.accessDurationDays != null)
            ? [
                  {
                      key: 'requested-duration',
                      label: t('Requested Duration'),
                      children: details.isPermanent ? t('Permanent') : `${details.accessDurationDays} ${t('days')}`,
                  },
                  ...(!details.isPermanent && details.accessDurationDays != null
                      ? [
                            {
                                key: 'calculated-end-date',
                                label: t('Calculated End Date'),
                                children: formatDate(addDays(new Date(), details.accessDurationDays)),
                            },
                        ]
                      : []),
              ]
            : []),
    ];

    return (
        <>
            <Modal
                title={
                    <Flex vertical>
                        {details.renewalStatus === RenewalStatus.Pending && (
                            <Typography.Text
                                strong
                                style={{
                                    color: token.colorPrimary,
                                    fontSize: token.fontSizeSM,
                                    textTransform: 'uppercase',
                                }}
                            >
                                {t('Renewal')}
                            </Typography.Text>
                        )}
                        <span>{readOnly ? t('Previous Request') : details.title}</span>
                    </Flex>
                }
                open={open}
                onCancel={onClose}
                width={800}
                footer={
                    readOnly ? null : (
                        <Flex gap="small" justify="flex-end">
                            <Button danger icon={<CloseOutlined />} loading={isAccepting} onClick={handleReject}>
                                {t('Decline')}
                            </Button>
                            <Button type="primary" icon={<CheckOutlined />} onClick={handleAccept}>
                                {t('Accept')}
                            </Button>
                        </Flex>
                    )
                }
            >
                <Flex vertical gap="medium">
                    <Flex gap="small" align="stretch">
                        <LinkableCard linkTo={sourceLinkTo} style={tileStyle}>
                            <Flex vertical gap="small">
                                <Typography.Text type="secondary" style={tileLabelStyle}>
                                    {action.request_type === RequestType_DataProductRoleAssignment
                                        ? t('Identity')
                                        : t('Requesting Consumer')}
                                </Typography.Text>
                                <Flex align="center" gap="small">
                                    <Avatar
                                        icon={details.source.icon}
                                        style={{ color: token.colorPrimary, backgroundColor: token.colorPrimaryBg }}
                                    />
                                    <Flex vertical style={{ minWidth: 0 }}>
                                        {typeof details.source.name === 'string' ? (
                                            <Typography.Text strong>{details.source.name}</Typography.Text>
                                        ) : (
                                            details.source.name
                                        )}
                                        {action.request_type === RequestType_DataProductRoleAssignment && (
                                            <>
                                                <Typography.Text type="secondary">
                                                    {details.source.type}
                                                </Typography.Text>
                                                <Typography.Text
                                                    type="secondary"
                                                    ellipsis={{ tooltip: details.source.email }}
                                                >
                                                    {details.source.email}
                                                </Typography.Text>
                                            </>
                                        )}
                                    </Flex>
                                </Flex>
                            </Flex>
                        </LinkableCard>
                        {details.accessType && (
                            <Card size="small" variant="outlined" style={{ ...tileStyle, flex: 2 }}>
                                <Flex vertical gap="small">
                                    <Typography.Text type="secondary" style={tileLabelStyle}>
                                        {action.request_type === RequestType_DataProductRoleAssignment
                                            ? t('Requests Role')
                                            : t('Access Mode')}
                                    </Typography.Text>
                                    <Typography.Text strong>{details.accessType}</Typography.Text>
                                </Flex>
                            </Card>
                        )}
                        <LinkableCard linkTo={targetLinkTo} style={tileStyle}>
                            <Flex vertical gap="small">
                                <Typography.Text type="secondary" style={tileLabelStyle}>
                                    {t('Requested Resource')}
                                </Typography.Text>
                                <Flex align="center" gap="small">
                                    <Avatar
                                        icon={details.target.icon}
                                        style={{ color: token.colorPrimary, backgroundColor: token.colorPrimaryBg }}
                                    />
                                    <Flex vertical>
                                        <Typography.Text strong>{details.target.name}</Typography.Text>
                                        {details.target.type && (
                                            <Typography.Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
                                                {details.target.type}
                                            </Typography.Text>
                                        )}
                                    </Flex>
                                </Flex>
                            </Flex>
                        </LinkableCard>
                    </Flex>

                    <Card size="small" variant="outlined" title={t('Request Details')}>
                        <Descriptions
                            column={2}
                            //layout="vertical"
                            size="small"
                            items={detailItems}
                            styles={{ label: { color: token.colorTextSecondary } }}
                        />
                    </Card>

                    {details.currentAccessPeriod && (
                        <Collapse
                            size="small"
                            items={[
                                {
                                    key: 'previous-request',
                                    label: t('Previous Request'),
                                    extra: (
                                        <Flex gap="small">
                                            <Typography.Text type="secondary">
                                                {details.currentAccessPeriod.label}
                                            </Typography.Text>
                                            {previousRequestStatus && (
                                                <Badge
                                                    status={getInputPortStatusBadgeStatus(previousRequestStatus)}
                                                    text={getInputPortStatusLabel(t, previousRequestStatus)}
                                                />
                                            )}
                                        </Flex>
                                    ),
                                    children: (
                                        <Descriptions
                                            column={2}
                                            size="small"
                                            items={previousDetailItems}
                                            styles={{ label: { color: token.colorTextSecondary } }}
                                        />
                                    ),
                                },
                            ]}
                        />
                    )}

                    {!readOnly && action.request_type === RequestType_InputPort && (
                        <Form form={form} layout="vertical">
                            <Form.Item
                                name="decisionNote"
                                label={t('Decision note')}
                                extra={t('Required when declining, optional when accepting')}
                            >
                                <Input.TextArea
                                    rows={3}
                                    onChange={() => form.setFields([{ name: 'decisionNote', errors: [] }])}
                                />
                            </Form.Item>
                        </Form>
                    )}
                </Flex>
            </Modal>
            {previousRequestAction && (
                <ReviewRequestModal
                    action={previousRequestAction}
                    open={showPreviousRequest}
                    onClose={() => setShowPreviousRequest(false)}
                    readOnly
                />
            )}
        </>
    );
}

function RequestedBy({ details, fontSize }: { details: RequestDetails; fontSize: number }) {
    const name = <Typography.Text>{details.requesterName}</Typography.Text>;
    const email = (
        <Typography.Text type="secondary" style={{ fontSize }}>
            {details.requesterEmail}
        </Typography.Text>
    );
    if (details.requester?.deactivated_at) {
        return (
            <Flex vertical>
                <Flex align="baseline" gap="small">
                    {name}
                    <DeactivatedTag user={details.requester} />
                </Flex>
                {email}
            </Flex>
        );
    }
    return (
        <Flex align="baseline" gap="small" wrap>
            {name}
            {email}
        </Flex>
    );
}
