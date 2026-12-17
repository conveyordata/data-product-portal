import { usePostHog } from '@posthog/react';
import { Button, Form, type FormProps } from 'antd';
import { t } from 'i18next';
import { useEffect, useMemo } from 'react';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { useFormPersist } from '@/hooks/use-form-persist.tsx';
import { DataProductSelectFormItem } from '@/pages/cart/components/consumer-select-form-item.tsx';
import { FormIssues } from '@/pages/cart/components/form-item-issues.tsx';
import { JustificationFormItem } from '@/pages/cart/components/form-item-justification.tsx';
import { useCartOverlapCheck } from '@/pages/cart/hooks/use-cart-overlap-check.ts';
import { TabKeys as DataProductTabKeys } from '@/pages/data-product/components/data-product-tabs/data-product-tabkeys.ts';
import { useAppDispatch } from '@/store';
import { useRequestInputPortsForDataProductMutation } from '@/store/api/services/generated/dataProductsApi.ts';
import { clearCart, selectCartOutputPorts } from '@/store/features/cart/cart-slice.ts';
import { createDataProductIdPath } from '@/types/navigation.ts';
import { dispatchMessage } from '@/utils/feedback.ts';

type CartFormData = {
    dataProductId?: string;
    justification?: string;
};

type Props = {
    setSelectedDataProductId: (id?: string) => void;
};

export const ExistingDataProductForm = ({ setSelectedDataProductId }: Props) => {
    const cartOutputPorts = useSelector(selectCartOutputPorts);
    const dispatch = useAppDispatch();
    const posthog = usePostHog();
    const navigate = useNavigate();

    const [requestInputPortsForDataProduct, { isSuccess: requestingAccessSuccess, isLoading: isRequestingAccess }] =
        useRequestInputPortsForDataProductMutation();
    const [form] = Form.useForm<CartFormData>();
    const selectedDataProductId = Form.useWatch('dataProductId', form);
    useEffect(() => {
        setSelectedDataProductId(selectedDataProductId);
        return () => {
            setSelectedDataProductId(undefined);
        };
    }, [selectedDataProductId, setSelectedDataProductId]);
    const { onValuesChange, clearStorage, isRestored } = useFormPersist<CartFormData>(
        form,
        'cart-existing-data-product-form',
    );

    const { overlappingOutputPortIds, selectedProductOutputPortsInCartIds } = useCartOverlapCheck({
        selectedDataProductId,
    });

    useEffect(() => {
        if (requestingAccessSuccess && selectedDataProductId) {
            dispatch(clearCart());
            dispatchMessage({ content: t('Your requests have successfully been created.'), type: 'success' });

            navigate(createDataProductIdPath(selectedDataProductId, DataProductTabKeys.InputPorts));
        }
    }, [requestingAccessSuccess, selectedDataProductId, dispatch, navigate]);
    const submitFormIssues = useMemo(() => {
        const submitFormIssues = [];
        if (overlappingOutputPortIds.length > 0) {
            submitFormIssues.push({
                key: 'overlappingOutputPortId',
                value: t(
                    'There are currently {{count}} Output Ports in the cart, for which the selected Data Product already has access, or has an access request. Please remove them from the cart before proceeding.',
                    {
                        count: overlappingOutputPortIds.length,
                    },
                ),
            });
        }
        if (selectedProductOutputPortsInCartIds.length > 0) {
            submitFormIssues.push({
                key: 'selectedProductOutputPortsInCart',
                value: t(
                    'There are currently {{count}} Output Ports, that are part of your selected Data Product. Please remove them from the cart before proceeding.',
                    {
                        count: selectedProductOutputPortsInCartIds.length,
                    },
                ),
            });
        }

        return submitFormIssues;
    }, [overlappingOutputPortIds, selectedProductOutputPortsInCartIds]);
    const onFinish: FormProps<CartFormData>['onFinish'] = (values) => {
        if (
            !values.justification ||
            !values.dataProductId ||
            cartOutputPorts === undefined ||
            cartOutputPorts.length === 0
        ) {
            return;
        }
        posthog.capture(PosthogEvents.CART_CHECKOUT_COMPLETED_EXISTING_DATA_PRODUCT, {
            cartSize: cartOutputPorts?.length,
        });
        clearStorage();
        requestInputPortsForDataProduct({
            id: values.dataProductId,
            requestInputPortsForDataProductRequest: {
                output_ports: cartOutputPorts.map((cartOutputPort) => ({
                    output_port_id: cartOutputPort.outputPortId,
                    access_mode_id: cartOutputPort.accessModeId,
                })),
                justification: values.justification,
            },
        });
    };
    return (
        <Form<CartFormData> layout="vertical" form={form} onFinish={onFinish} onValuesChange={onValuesChange}>
            <DataProductSelectFormItem
                name="dataProductId"
                openOnMount={isRestored && selectedDataProductId === undefined}
            />
            <FormIssues submitFormIssues={submitFormIssues} />
            <JustificationFormItem />
            <Form.Item label={null}>
                <Button
                    type="primary"
                    htmlType="submit"
                    style={{ width: '100%' }}
                    loading={isRequestingAccess}
                    disabled={
                        submitFormIssues.length > 0 || cartOutputPorts === undefined || cartOutputPorts?.length === 0
                    }
                >
                    {t('Submit access requests')}
                </Button>
            </Form.Item>
        </Form>
    );
};
