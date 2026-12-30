import { usePostHog } from '@posthog/react';
import { Button, Form, type FormProps } from 'antd';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { useFormPersist } from '@/hooks/use-form-persist.tsx';
import { FormIssues } from '@/pages/cart/components/form-item-issues.tsx';
import { JustificationFormItem } from '@/pages/cart/components/form-item-justification.tsx';
import { TabKeys } from '@/pages/product-studio/product-studio-tabkeys.ts';
import { useAppDispatch } from '@/store';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import { useRequestInputPortsForUserMutation } from '@/store/api/services/generated/usersApi.ts';
import { type CartOutputPort, clearCart } from '@/store/features/cart/cart-slice.ts';
import { ApplicationPaths } from '@/types/navigation.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

type CartFormData = {
    justification?: string;
};

type Props = {
    cartOutputPorts: CartOutputPort[];
    alreadyRequestedCount: number;
    submitBlocked: boolean;
};

export const IdentityForm = ({ cartOutputPorts, alreadyRequestedCount, submitBlocked }: Props) => {
    const { t } = useTranslation();
    const dispatch = useAppDispatch();
    const posthog = usePostHog();
    const navigate = useNavigate();
    const currentUser = useSelector(selectCurrentUser);
    const [form] = Form.useForm<CartFormData>();
    const [requestInputPorts, { isSuccess, isLoading }] = useRequestInputPortsForUserMutation();
    const { onValuesChange, clearStorage } = useFormPersist<CartFormData>(form, 'cart-identity-form');
    const submitFormIssues =
        alreadyRequestedCount > 0
            ? [
                  {
                      key: 'alreadyRequested',
                      value: t(
                          'There are currently {{count}} Output Ports in the cart, for which you already have access, or have an access request. Please remove them from the cart before proceeding.',
                          { count: alreadyRequestedCount },
                      ),
                  },
              ]
            : [];

    useEffect(() => {
        if (isSuccess) {
            dispatch(clearCart());
            dispatchMessage({ content: t('Your requests have successfully been created.'), type: 'success' });
            navigate(`${ApplicationPaths.Studio}?tab=${TabKeys.MyRequests}`);
        }
    }, [isSuccess, dispatch, navigate, t]);

    const onFinish: FormProps<CartFormData>['onFinish'] = async ({ justification }) => {
        if (!justification || !currentUser) {
            return;
        }
        try {
            await requestInputPorts({
                id: currentUser.id,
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
            <FormIssues submitFormIssues={submitFormIssues} />
            <JustificationFormItem />
            <Form.Item label={null}>
                <Button
                    type="primary"
                    htmlType="submit"
                    block
                    loading={isLoading}
                    disabled={submitBlocked || submitFormIssues.length > 0}
                >
                    {t('Submit access requests')}
                </Button>
            </Form.Item>
        </Form>
    );
};
