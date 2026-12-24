import { usePostHog } from '@posthog/react';
import { Alert, Button, Form, type FormProps } from 'antd';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { useFormPersist } from '@/hooks/use-form-persist.tsx';
import { JustificationFormItem } from '@/pages/cart/components/form-item-justification.tsx';
import { TabKeys } from '@/pages/product-studio/product-studio-tabkeys.ts';
import { useAppDispatch } from '@/store';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import { useRequestInputPortsForIdentitiesMutation } from '@/store/api/services/generated/identitiesApi.ts';
import { type CartOutputPort, clearCart } from '@/store/features/cart/cart-slice.ts';
import { ApplicationPaths } from '@/types/navigation.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

type CartFormData = {
    justification?: string;
};

type Props = {
    cartOutputPorts: CartOutputPort[];
    skippedOutputPortNames: string[];
    submitBlocked: boolean;
};

export const IdentityForm = ({ cartOutputPorts, skippedOutputPortNames, submitBlocked }: Props) => {
    const { t } = useTranslation();
    const dispatch = useAppDispatch();
    const posthog = usePostHog();
    const navigate = useNavigate();
    const currentUser = useSelector(selectCurrentUser);
    const [form] = Form.useForm<CartFormData>();
    const [requestInputPorts, { isLoading }] = useRequestInputPortsForIdentitiesMutation();
    const { onValuesChange, clearStorage } = useFormPersist<CartFormData>(form, 'cart-identity-form');
    const nothingLeft = skippedOutputPortNames.length === cartOutputPorts.length;

    const onFinish: FormProps<CartFormData>['onFinish'] = async ({ justification }) => {
        if (!justification || !currentUser) {
            return;
        }
        try {
            await requestInputPorts({
                consuming_identity_ids: [currentUser.id],
                output_ports: cartOutputPorts.map(({ outputPortId, accessModeId }) => ({
                    output_port_id: outputPortId,
                    access_mode_id: accessModeId,
                })),
                justification,
            }).unwrap();
        } catch {
            return;
        }
        posthog.capture(PosthogEvents.CART_CHECKOUT_COMPLETED_IDENTITY, { cartSize: cartOutputPorts.length });
        clearStorage();
        dispatch(clearCart());
        dispatchMessage({ content: t('Your requests have successfully been created.'), type: 'success' });
        navigate(`${ApplicationPaths.Studio}?tab=${TabKeys.MyRequests}`);
    };

    return (
        <Form<CartFormData> layout="vertical" form={form} onFinish={onFinish} onValuesChange={onValuesChange}>
            {skippedOutputPortNames.length > 0 && (
                <Form.Item>
                    <Alert
                        type={nothingLeft ? 'warning' : 'info'}
                        showIcon
                        title={
                            nothingLeft
                                ? t('You already have access to, or an open request for, everything in your cart')
                                : t(
                                      'You already have access to, or an open request for, {{names}}. It will be skipped.',
                                      {
                                          names: skippedOutputPortNames.join(', '),
                                          interpolation: { escapeValue: false },
                                      },
                                  )
                        }
                    />
                </Form.Item>
            )}
            <JustificationFormItem />
            <Form.Item label={null}>
                <Button
                    type="primary"
                    htmlType="submit"
                    block
                    loading={isLoading}
                    disabled={submitBlocked || nothingLeft}
                >
                    {t('Submit access requests')}
                </Button>
            </Form.Item>
        </Form>
    );
};
