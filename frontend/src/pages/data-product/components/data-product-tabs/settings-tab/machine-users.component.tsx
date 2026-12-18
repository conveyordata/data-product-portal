import {
    Alert,
    Button,
    Flex,
    Form,
    Input,
    Modal,
    Popconfirm,
    Space,
    Table,
    type TableColumnsType,
    Tag,
    Typography,
} from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useModal } from '@/hooks/use-modal.tsx';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import {
    type ScopedMachineUser,
    useCreateDataProductMachineUserMutation,
    useDeleteDataProductMachineUserMutation,
    useGetDataProductMachineUsersQuery,
    useRevokeDataProductMachineUserTokenMutation,
    useRotateDataProductMachineUserTokenMutation,
} from '@/store/api/services/generated/machineUsersApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions';
import { dispatchMessage } from '@/utils/feedback.ts';

type Props = {
    dataProductId: string;
};

type CreateForm = {
    display_name: string;
};

export function MachineUsers({ dataProductId }: Props) {
    const { t } = useTranslation();
    const [form] = Form.useForm<CreateForm>();
    const { isVisible, handleOpen, handleClose } = useModal();
    const [shownToken, setShownToken] = useState<string | null>(null);
    const { data: access } = useCheckAccessQuery({
        action: AuthorizationAction.DATA_PRODUCT__MANAGE_MACHINE_USERS,
        resource: dataProductId,
    });
    const canManage = access?.allowed === true;
    const { data, isFetching } = useGetDataProductMachineUsersQuery(dataProductId, { skip: !canManage });
    const [createMachineUser, { isLoading: isCreating }] = useCreateDataProductMachineUserMutation();
    const [rotateToken, { isLoading: isRotating }] = useRotateDataProductMachineUserTokenMutation();
    const [revokeToken, { isLoading: isRevoking }] = useRevokeDataProductMachineUserTokenMutation();
    const [deleteMachineUser, { isLoading: isDeleting }] = useDeleteDataProductMachineUserMutation();
    const isBusy = isRotating || isRevoking || isDeleting;

    if (!canManage) {
        return null;
    }

    const handleCreate = async ({ display_name }: CreateForm) => {
        try {
            const { token } = await createMachineUser({
                id: dataProductId,
                scopedMachineUserCreate: { display_name },
            }).unwrap();
            form.resetFields();
            handleClose();
            setShownToken(token);
        } catch {
            dispatchMessage({ content: t('Failed to create machine user'), type: 'error' });
        }
    };

    const handleRotate = async (machineUser: ScopedMachineUser) => {
        try {
            const { token } = await rotateToken({ id: dataProductId, machineUserId: machineUser.id }).unwrap();
            setShownToken(token);
        } catch {
            dispatchMessage({ content: t('Failed to rotate token'), type: 'error' });
        }
    };

    const handleRevoke = async (machineUser: ScopedMachineUser) => {
        try {
            await revokeToken({ id: dataProductId, machineUserId: machineUser.id }).unwrap();
            dispatchMessage({ content: t('Token has been revoked'), type: 'success' });
        } catch {
            dispatchMessage({ content: t('Failed to revoke token'), type: 'error' });
        }
    };

    const handleDelete = async (machineUser: ScopedMachineUser) => {
        try {
            await deleteMachineUser({ id: dataProductId, machineUserId: machineUser.id }).unwrap();
            dispatchMessage({ content: t('Machine user has been deleted'), type: 'success' });
        } catch {
            dispatchMessage({ content: t('Failed to delete machine user'), type: 'error' });
        }
    };

    const columns: TableColumnsType<ScopedMachineUser> = [
        { title: t('Name'), dataIndex: 'display_name', key: 'display_name' },
        { title: t('External ID'), dataIndex: 'external_id', key: 'external_id' },
        {
            title: t('Token'),
            key: 'has_token',
            render: (_, machineUser) =>
                machineUser.has_token ? <Tag color="success">{t('Active')}</Tag> : <Tag>{t('Revoked')}</Tag>,
        },
        {
            title: t('Actions'),
            key: 'actions',
            render: (_, machineUser) => (
                <Space>
                    <Popconfirm
                        title={t('Rotate the token? The current token stops working immediately.')}
                        onConfirm={() => handleRotate(machineUser)}
                    >
                        <Button size="small" disabled={isBusy}>
                            {t('Rotate token')}
                        </Button>
                    </Popconfirm>
                    <Popconfirm
                        title={t('Revoke the token? Requests using it are rejected.')}
                        onConfirm={() => handleRevoke(machineUser)}
                    >
                        <Button size="small" disabled={isBusy || !machineUser.has_token}>
                            {t('Revoke token')}
                        </Button>
                    </Popconfirm>
                    <Popconfirm title={t('Delete this machine user?')} onConfirm={() => handleDelete(machineUser)}>
                        <Button size="small" danger disabled={isBusy}>
                            {t('Delete')}
                        </Button>
                    </Popconfirm>
                </Space>
            ),
        },
    ];

    return (
        <Flex vertical gap="medium">
            <Flex justify="space-between" align="center">
                <Typography.Title level={4}>{t('Machine Users')}</Typography.Title>
                <Button type="primary" onClick={handleOpen}>
                    {t('Add machine user')}
                </Button>
            </Flex>
            <Typography.Text type="secondary">
                {t(
                    'A machine user with its own token that can only act on this Data Product and its Output Ports. Assign it a role in the Team tab to grant permissions.',
                )}
            </Typography.Text>
            <Table
                rowKey="id"
                size="small"
                loading={isFetching}
                columns={columns}
                dataSource={data?.machine_users ?? []}
                pagination={false}
            />
            <Modal
                open={isVisible}
                title={t('Add machine user')}
                okText={t('Create')}
                onOk={() => form.submit()}
                onCancel={handleClose}
                confirmLoading={isCreating}
                destroyOnHidden
            >
                <Form form={form} layout="vertical" onFinish={handleCreate}>
                    <Form.Item
                        name="display_name"
                        label={t('Name')}
                        rules={[{ required: true, whitespace: true, message: t('Please provide a name') }]}
                    >
                        <Input />
                    </Form.Item>
                </Form>
            </Modal>
            <Modal
                open={shownToken !== null}
                title={t('Machine user token')}
                footer={
                    <Button type="primary" onClick={() => setShownToken(null)}>
                        {t('Done')}
                    </Button>
                }
                onCancel={() => setShownToken(null)}
                maskClosable={false}
            >
                <Flex vertical gap="medium">
                    <Alert
                        type="warning"
                        showIcon
                        title={t('Copy this token now. It is shown only once and cannot be retrieved later.')}
                    />
                    <Typography.Text code copyable>
                        {shownToken}
                    </Typography.Text>
                    <Typography.Text type="secondary">
                        {t('Send it in the x-machine-key header of your requests.')}
                    </Typography.Text>
                </Flex>
            </Modal>
        </Flex>
    );
}
