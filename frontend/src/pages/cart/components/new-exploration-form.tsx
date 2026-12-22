import { usePostHog } from '@posthog/react';
import { Button, Flex, Form, type FormProps, Input, Select } from 'antd';
import { t } from 'i18next';
import { useCallback, useEffect } from 'react';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import { useDebouncedCallback } from 'use-debounce';
import styles from '@/components/data-products/data-product-form/data-product-form.module.scss';
import { NoCreatableDomainAlert } from '@/components/domains/no-creatable-domain-alert.component.tsx';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { useAllowedDomainSelection, useDomainsAllowing } from '@/hooks/use-domains-allowing.ts';
import { useFormPersist } from '@/hooks/use-form-persist.tsx';
import { JustificationFormItem } from '@/pages/cart/components/form-item-justification.tsx';
import { useAppDispatch } from '@/store';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import type { DataProductCreate } from '@/store/api/services/generated/dataProductsApi.ts';
import { useCreateExplorationMutation } from '@/store/api/services/generated/explorationsApi.ts';
import {
    ResourceNameModel,
    ResourceNameValidityType,
    useLazySanitizeResourceNameQuery,
    useLazyValidateResourceNameQuery,
} from '@/store/api/services/generated/resourceNamesApi.ts';
import { clearCart, selectCartOutputPorts } from '@/store/features/cart/cart-slice.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';
import { createExplorationIdPath } from '@/types/navigation.ts';
import { dispatchMessage } from '@/utils/feedback.ts';
import { selectFilterOptionByLabelAndValue } from '@/utils/form.helper.ts';

type CreateExplorationRequestForm = {
    name: string;
    domain_id: string;
    justification: string;
};

type Props = {
    hasMissingAccessMode: boolean;
};

export const NewExplorationForm = ({ hasMissingAccessMode }: Props) => {
    const cartOutputPorts = useSelector(selectCartOutputPorts);
    const dispatch = useAppDispatch();
    const posthog = usePostHog();
    const navigate = useNavigate();
    const [form] = Form.useForm<CreateExplorationRequestForm>();
    const {
        domains: allowedDomains,
        isFetching: isFetchingDomains,
        blockedReason,
    } = useDomainsAllowing(AuthorizationAction.DOMAIN__CREATE_EXPLORATION);
    useAllowedDomainSelection(form, allowedDomains);
    const currentUser = useSelector(selectCurrentUser);

    const [createExploration, { isLoading: isCreatingExploration }] = useCreateExplorationMutation();
    const { onValuesChange, clearStorage } = useFormPersist<CreateExplorationRequestForm>(
        form,
        'cart-new-exploration-form',
    );
    const dataProductNameValue = Form.useWatch('name', form);
    const [
        sanitizeResourceName,
        { data: sanitizedResourceName, isSuccess: sanitizedResourceNameSuccess, isFetching: sanitizingResourceName },
    ] = useLazySanitizeResourceNameQuery();
    const fetchResourceNameDebounced = useDebouncedCallback((name: string) => sanitizeResourceName({ name }), 500);
    const isResourceNamePending = fetchResourceNameDebounced.isPending();
    useEffect(() => {
        fetchResourceNameDebounced(dataProductNameValue ?? '');
    }, [dataProductNameValue, fetchResourceNameDebounced]);

    const onFinish: FormProps<CreateExplorationRequestForm>['onFinish'] = useCallback(
        async (values: CreateExplorationRequestForm) => {
            try {
                if (cartOutputPorts === undefined || cartOutputPorts.length === 0) {
                    console.error('No items in cart');
                    return;
                }
                if (!sanitizedResourceNameSuccess || sanitizedResourceName === undefined) {
                    console.error('resource name should be fetched first');
                    return;
                }
                if (!sanitizedResourceName.resource_name) {
                    form.setFields([
                        {
                            name: 'name',
                            errors: [t('The name of the Exploration must contain a letter or a digit')],
                        },
                    ]);
                    return;
                }
                const { justification, ...request } = values;
                const response = await createExploration({
                    //For an Exploration we use the justification as description
                    //since the meaning should be the same for an exploration
                    description: justification,
                    namespace: sanitizedResourceName.resource_name,
                    input_ports: {
                        output_ports: cartOutputPorts?.map((dataset) => ({
                            output_port_id: dataset.outputPortId,
                            access_mode_id: dataset.accessModeId,
                        })),
                        justification,
                    },
                    ...request,
                }).unwrap();
                dispatch(clearCart());
                dispatchMessage({ content: t('Your Exploration has been created.'), type: 'success' });
                posthog.capture(PosthogEvents.CART_CHECKOUT_COMPLETED_NEW_EXPLORATION, {
                    cartSize: cartOutputPorts?.length,
                });
                clearStorage();
                navigate(createExplorationIdPath(response.id));
            } catch {
                dispatchMessage({ content: t('Failed to create Exploration. Please try again.'), type: 'error' });
            }
        },
        [
            posthog,
            createExploration,
            clearStorage,
            cartOutputPorts,
            dispatch,
            navigate,
            sanitizedResourceNameSuccess,
            sanitizedResourceName,
            form,
        ],
    );
    const initialValues = {
        owners: currentUser?.id ? [currentUser?.id] : [],
    };
    const [validateResourceName, { data: validationResult, isFetching: validatingResourceName }] =
        useLazyValidateResourceNameQuery();
    useEffect(() => {
        if (sanitizedResourceName?.resource_name) {
            validateResourceName({
                resourceName: sanitizedResourceName?.resource_name,
                model: ResourceNameModel.Exploration,
            });
        }
    }, [sanitizedResourceName, validateResourceName]);
    useEffect(() => {
        if (validationResult && validationResult.validity !== ResourceNameValidityType.Valid) {
            const errorMessages: Record<string, string> = {
                [ResourceNameValidityType.Duplicate]: t('An Exploration with this name already exists'),
                [ResourceNameValidityType.InvalidLength]: t('The name of the Exploration is too long'),
            };
            form.setFields([
                {
                    name: 'name',
                    errors: [errorMessages[validationResult.validity] ?? t('Invalid Exploration name')],
                },
            ]);
        } else if (validationResult?.validity === ResourceNameValidityType.Valid) {
            form.setFields([
                {
                    name: 'name',
                    errors: [],
                },
            ]);
        }
    }, [validationResult, form]);
    return (
        <Form<CreateExplorationRequestForm>
            form={form}
            onFinish={onFinish}
            layout="vertical"
            onValuesChange={onValuesChange}
            autoComplete="off"
            initialValues={initialValues}
            disabled={!!blockedReason}
        >
            <NoCreatableDomainAlert action={AuthorizationAction.DOMAIN__CREATE_EXPLORATION} />
            <Form.Item<DataProductCreate>
                name="name"
                label={t('Name')}
                tooltip={t('The name of your Exploration')}
                rules={[
                    {
                        required: true,
                        message: t('Please provide the name of the Exploration'),
                    },
                ]}
            >
                <Input />
            </Form.Item>
            <Form.Item<CreateExplorationRequestForm>
                name="domain_id"
                label={t('Domain')}
                rules={[
                    {
                        required: true,
                        message: t('Please select the domain of the Exploration'),
                    },
                ]}
            >
                <Select
                    placeholder={t('Search domains')}
                    loading={isFetchingDomains}
                    options={allowedDomains?.map((domain) => ({ label: domain.name, value: domain.id }))}
                    showSearch={{ filterOption: selectFilterOptionByLabelAndValue }}
                    allowClear={allowedDomains?.length !== 1}
                />
            </Form.Item>
            <JustificationFormItem />
            <Form.Item>
                <Flex justify="end">
                    <Button
                        className={styles.formButton}
                        type="primary"
                        htmlType="submit"
                        loading={isCreatingExploration}
                        disabled={
                            isFetchingDomains ||
                            !!blockedReason ||
                            sanitizingResourceName ||
                            validatingResourceName ||
                            isResourceNamePending ||
                            hasMissingAccessMode
                        }
                    >
                        {t('Create')}
                    </Button>
                </Flex>
            </Form.Item>
        </Form>
    );
};
