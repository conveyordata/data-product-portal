import { usePostHog } from '@posthog/react';
import { Button, Flex, Form, type FormProps, Select, Typography } from 'antd';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import { IdentityIcon } from '@/components/identity-avatar/identity-avatar.component.tsx';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { useFormPersist } from '@/hooks/use-form-persist.tsx';
import { FormIssues } from '@/pages/cart/components/form-item-issues.tsx';
import { JustificationFormItem } from '@/pages/cart/components/form-item-justification.tsx';
import { TabKeys } from '@/pages/product-studio/product-studio-tabkeys.ts';
import { useAppDispatch } from '@/store';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import { useGetGroupsQuery, useRequestInputPortsForGroupMutation } from '@/store/api/services/generated/groupsApi.ts';
import { useGetUsersQuery, useRequestInputPortsForUserMutation } from '@/store/api/services/generated/usersApi.ts';
import { type CartOutputPort, clearCart } from '@/store/features/cart/cart-slice.ts';
import { ApplicationPaths } from '@/types/navigation.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

type CartFormData = {
    identityId?: string;
    justification?: string;
};

type Props = {
    setSelectedIdentityId: (id?: string) => void;
    cartOutputPorts: CartOutputPort[];
    alreadyRequestedIds: string[];
    submitBlocked: boolean;
};

const identityOption = (type: 'user' | 'group', id: string, name: string, email = '') => ({
    value: id,
    name,
    search: `${name} ${email}`,
    label: (
        <Flex align="center" gap="small">
            <IdentityIcon type={type} />
            <Typography.Text style={{ flex: 1 }}>{name}</Typography.Text>
            <Typography.Text type="secondary" ellipsis style={{ maxWidth: '50%' }}>
                {email}
            </Typography.Text>
        </Flex>
    ),
});

export const IdentityForm = ({ setSelectedIdentityId, cartOutputPorts, alreadyRequestedIds, submitBlocked }: Props) => {
    const { t } = useTranslation();
    const dispatch = useAppDispatch();
    const posthog = usePostHog();
    const navigate = useNavigate();
    const currentUser = useSelector(selectCurrentUser);
    const [form] = Form.useForm<CartFormData>();
    const identityId = Form.useWatch('identityId', form);
    useEffect(() => {
        setSelectedIdentityId(identityId);
        return () => {
            setSelectedIdentityId(undefined);
        };
    }, [identityId, setSelectedIdentityId]);
    const { data: { users = currentUser ? [currentUser] : [] } = {}, isFetching: isFetchingUsers } =
        useGetUsersQuery(undefined);
    const { data: { groups = [] } = {}, isFetching: isFetchingGroups } = useGetGroupsQuery();
    const [requestForUser, userRequest] = useRequestInputPortsForUserMutation();
    const [requestForGroup, groupRequest] = useRequestInputPortsForGroupMutation();
    const isSuccess = userRequest.isSuccess || groupRequest.isSuccess;
    const isLoading = userRequest.isLoading || groupRequest.isLoading;
    const { onValuesChange, clearStorage } = useFormPersist<CartFormData>(
        form,
        `cart-identity-form-${currentUser?.id}`,
    );
    const submitFormIssues =
        alreadyRequestedIds.length > 0
            ? [
                  {
                      key: 'alreadyRequested',
                      outputPortIds: alreadyRequestedIds,
                      value: t(
                          'The selected user or group already has access to these Output Ports, or an open request for them:',
                          {
                              count: alreadyRequestedIds.length,
                          },
                      ),
                  },
              ]
            : [];

    useEffect(() => {
        if (isSuccess) {
            dispatch(clearCart());
            dispatchMessage({ content: t('Your requests have successfully been created.'), type: 'success' });
            navigate(`${ApplicationPaths.Studio}?tab=${TabKeys.MyRequests}&openRequestsOnly=false`);
        }
    }, [isSuccess, dispatch, navigate, t]);

    const onFinish: FormProps<CartFormData>['onFinish'] = async ({ identityId, justification }) => {
        if (!justification || !identityId) {
            return;
        }
        const requestInputPorts = groups.some(({ id }) => id === identityId) ? requestForGroup : requestForUser;
        try {
            await requestInputPorts({
                id: identityId,
                requestInputPortsForIdentityRequest: {
                    output_ports: cartOutputPorts.map(({ outputPortId, accessModeId }) => ({
                        output_port_id: outputPortId,
                        access_mode_id: accessModeId,
                    })),
                    justification,
                },
            }).unwrap();
        } catch {
            return;
        }
        posthog.capture(PosthogEvents.CART_CHECKOUT_COMPLETED_IDENTITY, { cartSize: cartOutputPorts.length });
        clearStorage();
    };

    return (
        <Form<CartFormData> layout="vertical" form={form} onFinish={onFinish} onValuesChange={onValuesChange}>
            <Form.Item<CartFormData>
                name="identityId"
                label={t('Who needs access?')}
                initialValue={currentUser?.id}
                rules={[{ required: true, message: t('Please select who needs access') }]}
            >
                <Select
                    disabled={isLoading}
                    placeholder={t('Search People and Groups')}
                    loading={isFetchingUsers || isFetchingGroups}
                    showSearch={{ optionFilterProp: 'search' }}
                    optionLabelProp="name"
                    options={[
                        {
                            label: t('People'),
                            title: t('People'),
                            options: users.map(({ id, first_name, last_name, email }) =>
                                identityOption('user', id, `${first_name} ${last_name}`, email),
                            ),
                        },
                        {
                            label: t('Groups'),
                            title: t('Groups'),
                            options: groups.map(({ id, display_name }) => identityOption('group', id, display_name)),
                        },
                    ].filter(({ options }) => options.length > 0)}
                />
            </Form.Item>
            <FormIssues submitFormIssues={submitFormIssues} />
            <JustificationFormItem />
            <Form.Item label={null}>
                <Button
                    type="primary"
                    htmlType="submit"
                    block
                    loading={isLoading}
                    disabled={submitBlocked || isFetchingGroups || submitFormIssues.length > 0}
                >
                    {t('Submit access requests')}
                </Button>
            </Form.Item>
        </Form>
    );
};
