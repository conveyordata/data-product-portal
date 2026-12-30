import { TeamOutlined, UserOutlined } from '@ant-design/icons';
import { Flex, Form, Input, Modal, Select, Typography } from 'antd';
import { type ReactNode, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AccessModeSelector } from '@/components/data-products/technical-asset-form/access-mode-selector.component.tsx';
import { DataProductOutlined, ExplorationOutlined } from '@/components/icons';
import {
    AssignmentFilter,
    AbstractDataProductStatus as DataProductStatus,
    useGetDataProductsQuery,
} from '@/store/api/services/generated/dataProductsApi.ts';
import {
    AllowedConsumers,
    OutputPortAccessFunction,
    useGetOutputPortQuery,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import {
    type GrantOutputPortAccessRequest,
    useGrantOutputPortAccessMutation,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import {
    AbstractDataProductStatus as ExplorationStatus,
    useGetExplorationsQuery,
} from '@/store/api/services/generated/explorationsApi.ts';
import { useGetGroupsQuery } from '@/store/api/services/generated/groupsApi.ts';
import { useGetUsersQuery } from '@/store/api/services/generated/usersApi.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

type ConsumerKind = 'data_product' | 'exploration' | 'group' | 'user';

type Consumer = { kind: ConsumerKind; id: string };

type FormValues = {
    consumers: Consumer[];
    justification: string;
    accessModeIds?: string[];
};

type Props = {
    dataProductId: string;
    outputPortId: string;
    existingConsumerIds: string[];
    onClose: () => void;
};

type Candidate = { id: string; name: string; description?: string; email?: string };

function consumerFor({
    kind,
    id,
}: Consumer): Pick<GrantOutputPortAccessRequest, 'consuming_abstract_data_product_id' | 'consuming_identity_id'> {
    return kind === 'group' || kind === 'user'
        ? { consuming_identity_id: id }
        : { consuming_abstract_data_product_id: id };
}

export function GrantOutputPortAccessModal({ dataProductId, outputPortId, existingConsumerIds, onClose }: Props) {
    const { t } = useTranslation();
    const [form] = Form.useForm<FormValues>();
    const { data: { data_products: dataProducts = [] } = {}, isFetching: isFetchingDataProducts } =
        useGetDataProductsQuery(AssignmentFilter.All);
    const { data: { explorations = [] } = {}, isFetching: isFetchingExplorations } = useGetExplorationsQuery(undefined);
    const { data: { groups = [] } = {}, isFetching: isFetchingGroups } = useGetGroupsQuery();
    const { data: { users = [] } = {}, isFetching: isFetchingUsers } = useGetUsersQuery(undefined);
    const { data: outputPort } = useGetOutputPortQuery({ dataProductId, id: outputPortId });
    const [grantOutputPortAccess] = useGrantOutputPortAccessMutation();
    const [isGranting, setIsGranting] = useState(false);

    const allowed = outputPort?.allowed_consumers;
    const allowsDataProducts =
        allowed === AllowedConsumers.All || allowed === AllowedConsumers.DataProductsAndExplorations;
    const allowsIdentities = allowed === AllowedConsumers.All || allowed === AllowedConsumers.Identities;
    const isInviteOnly = outputPort?.access_type.access_function === OutputPortAccessFunction.Private;

    const options = useMemo(() => {
        const notYet = ({ id }: Candidate) => id !== dataProductId && !existingConsumerIds.includes(id);
        const group = (
            kind: ConsumerKind,
            label: string,
            icon: ReactNode,
            candidates: Candidate[],
            disabledReason?: string,
        ) => ({
            label: disabledReason ? `${label} (${disabledReason})` : label,
            title: label,
            options: candidates.filter(notYet).map((candidate) => ({
                value: candidate.id,
                kind,
                name: candidate.name,
                search: [candidate.name, candidate.email].filter(Boolean).join(' '),
                disabled: !!disabledReason,
                label: (
                    <Flex align="center" gap="small">
                        {icon}
                        <Typography.Text style={{ flex: 1 }}>{candidate.name}</Typography.Text>
                        {candidate.description && (
                            <Typography.Text type="secondary" ellipsis style={{ maxWidth: '50%' }}>
                                {candidate.description}
                            </Typography.Text>
                        )}
                    </Flex>
                ),
            })),
        });
        const notAllowed = t("this Output Port doesn't allow them");
        const notForDataProducts = allowsDataProducts ? undefined : notAllowed;
        const notForIdentities = allowsIdentities ? undefined : notAllowed;
        return [
            group(
                'data_product',
                t('Data Products'),
                <DataProductOutlined />,
                dataProducts.filter(({ status }) => status !== DataProductStatus.Deleting),
                notForDataProducts,
            ),
            group(
                'exploration',
                t('Explorations'),
                <ExplorationOutlined />,
                explorations.filter(({ status }) => status !== ExplorationStatus.Deleting),
                notForDataProducts ?? (isInviteOnly ? t("they can't consume Invite only Output Ports") : undefined),
            ),
            group(
                'group',
                t('Groups'),
                <TeamOutlined />,
                groups.map(({ id, display_name }) => ({ id, name: display_name })),
                notForIdentities,
            ),
            group(
                'user',
                t('People'),
                <UserOutlined />,
                users.map(({ id, first_name, last_name, email }) => ({
                    id,
                    name: `${first_name} ${last_name}`,
                    description: email,
                    email,
                })),
                notForIdentities,
            ),
        ].filter(({ options }) => options.length > 0);
    }, [
        dataProducts,
        explorations,
        groups,
        users,
        dataProductId,
        existingConsumerIds,
        allowsDataProducts,
        allowsIdentities,
        isInviteOnly,
        t,
    ]);

    const onFinish = async (values: FormValues) => {
        setIsGranting(true);
        const results = await Promise.allSettled(
            values.consumers.map((consumer) =>
                grantOutputPortAccess({
                    dataProductId,
                    outputPortId,
                    grantOutputPortAccessRequest: {
                        ...consumerFor(consumer),
                        justification: values.justification,
                        access_mode_id: values.accessModeIds?.[0],
                    },
                }).unwrap(),
            ),
        );
        setIsGranting(false);
        const failedConsumers = values.consumers.filter((_, index) => results[index].status === 'rejected');
        const failed = failedConsumers.length;
        if (failed === 0) {
            dispatchMessage({ content: t('Consumer access has been granted'), type: 'success' });
            onClose();
        } else {
            form.setFieldValue('consumers', failedConsumers);
            dispatchMessage({
                content: t('Failed to grant access to {{failed}} of {{total}} consumers', {
                    failed,
                    total: results.length,
                }),
                type: 'error',
            });
        }
    };

    return (
        <Modal
            title={t('Add consumer')}
            open
            centered
            onCancel={onClose}
            onOk={() => form.submit()}
            confirmLoading={isGranting}
            okText={t('Grant Access')}
            okButtonProps={{ disabled: isGranting || !outputPort }}
            cancelButtonProps={{ disabled: isGranting }}
        >
            <Form<FormValues>
                form={form}
                layout="vertical"
                onFinish={onFinish}
                onFinishFailed={() =>
                    dispatchMessage({ content: t('Please check for invalid form fields'), type: 'info' })
                }
                disabled={isGranting}
            >
                <Form.Item<FormValues>
                    name="consumers"
                    label={t('Consumers')}
                    extra={t(
                        'Pick one or more. Each consumer gets its own access; group members get access through the group.',
                    )}
                    rules={[{ required: true, message: t('Please select a consumer') }]}
                    getValueProps={(consumers: Consumer[] = []) => ({ value: consumers.map(({ id }) => id) })}
                    getValueFromEvent={(_, selected: { kind: ConsumerKind; value: string }[]) =>
                        selected.map(({ kind, value }) => ({ kind, id: value }))
                    }
                >
                    <Select
                        mode="multiple"
                        placeholder={t('Search Data Products, Explorations, People and Groups')}
                        loading={
                            isFetchingDataProducts || isFetchingExplorations || isFetchingGroups || isFetchingUsers
                        }
                        disabled={isGranting || !outputPort}
                        showSearch={{ optionFilterProp: 'search' }}
                        optionLabelProp="name"
                        options={options}
                    />
                </Form.Item>
                <Form.Item<FormValues>
                    name="justification"
                    label={t('Business justification')}
                    rules={[{ required: true, message: t('Please provide a business justification') }]}
                >
                    <Input.TextArea autoSize={{ minRows: 3, maxRows: 8 }} />
                </Form.Item>
                {outputPort && outputPort.access_modes.length > 0 && (
                    <Form.Item<FormValues>
                        name="accessModeIds"
                        label={t('Access mode')}
                        rules={[{ required: true, message: t('Please select an access mode') }]}
                    >
                        <AccessModeSelector selectionMode="single" accessModes={outputPort.access_modes} />
                    </Form.Item>
                )}
            </Form>
        </Modal>
    );
}
