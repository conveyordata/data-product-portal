import { ProductOutlined } from '@ant-design/icons';
import { usePostHog } from '@posthog/react';
import { Button, Col, Form, type FormProps, Popconfirm, Row, Skeleton, Space, Typography } from 'antd';
import { parseAsBoolean, useQueryState } from 'nuqs';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { useNavigate } from 'react-router';
import { DataProductFormItems } from '@/components/data-products/data-product-form/data-product-form-items.component.tsx';
import { HiddenWarningText } from '@/components/data-products/data-product-form/hidden-warning.tsx';
import { useBreadcrumbs } from '@/components/layout/navbar/breadcrumbs/breadcrumb.context.tsx';
import { FORM_GRID_WRAPPER_COLS } from '@/constants/form.constants.ts';
import { PosthogEvents } from '@/constants/posthog.constants';
import { useDomainsAllowing } from '@/hooks/use-domains-allowing.ts';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import {
    type DataProductCreate,
    type DataProductUpdate,
    DataProductVisibility,
    useCreateDataProductMutation,
    useGetDataProductQuery,
    useRemoveDataProductMutation,
    useUpdateDataProductDomainMutation,
    useUpdateDataProductMutation,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';
import { ApplicationPaths, createDataProductIdPath } from '@/types/navigation.ts';
import { useGetDataProductOwnerIds } from '@/utils/data-product-role.helper.ts';
import { dispatchMessage } from '@/utils/feedback.ts';
import styles from './data-product-form.module.scss';

type Props = {
    mode: 'create' | 'edit';
    dataProductId?: string;
};

export function DataProductForm({ mode, dataProductId }: Props) {
    const { t } = useTranslation();
    const posthog = usePostHog();
    const navigate = useNavigate();
    const currentUser = useSelector(selectCurrentUser);
    const [fromMarketplace] = useQueryState('fromMarketplace', parseAsBoolean.withDefault(false));

    const [deleteDataProduct, { isLoading: isDeleting, isSuccess: isDeleted }] = useRemoveDataProductMutation();
    const { data: currentDataProduct, isFetching: isFetchingInitialValues } = useGetDataProductQuery(
        dataProductId || '',
        { skip: mode === 'create' || !dataProductId || isDeleted || isDeleting },
    );
    const [areFormItemsLoading, setAreFormItemsLoading] = useState(true);
    const [createDataProduct, { isLoading: isCreating }] = useCreateDataProductMutation();
    const [updateDataProduct, { isLoading: isUpdating }] = useUpdateDataProductMutation();
    const [updateDataProductDomain, { isLoading: isUpdatingDomain }] = useUpdateDataProductDomainMutation();

    const [form] = Form.useForm<DataProductCreate>();
    const visibility = Form.useWatch('visibility', form);

    const { canCreate: mayCreateInADomain } = useDomainsAllowing(AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT);
    const { data: update_access } = useCheckAccessQuery(
        {
            resource: dataProductId,
            action: AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES,
        },
        { skip: !dataProductId },
    );
    const { data: delete_access } = useCheckAccessQuery(
        {
            resource: dataProductId,
            action: AuthorizationAction.DATA_PRODUCT__DELETE,
        },
        { skip: !dataProductId },
    );

    const canCreate = mode === 'create' && mayCreateInADomain;
    const canEdit = mode === 'edit' && (update_access?.allowed ?? false);
    const canDelete = mode === 'edit' && (delete_access?.allowed ?? false);
    const canSubmit = canCreate || canEdit;

    const isLoading = isCreating || isUpdating || isUpdatingDomain || isFetchingInitialValues || areFormItemsLoading;

    const { setBreadcrumbs } = useBreadcrumbs();
    useEffect(() => {
        if (mode === 'edit') {
            setBreadcrumbs([
                {
                    title: (
                        <>
                            <ProductOutlined /> {t('Product Studio')}
                        </>
                    ),
                    path: ApplicationPaths.Studio,
                },
                { title: currentDataProduct?.name, path: createDataProductIdPath(dataProductId ?? '') },
                { title: t('Edit') },
            ]);
        }
        if (mode === 'create') {
            setBreadcrumbs([
                {
                    title: (
                        <>
                            <ProductOutlined /> {t('Product Studio')}
                        </>
                    ),
                    path: ApplicationPaths.Studio,
                },
                { title: t('New Data Product') },
            ]);
        }
    }, [setBreadcrumbs, t, dataProductId, mode, currentDataProduct?.name]);

    const onFinish: FormProps<DataProductCreate>['onFinish'] = async (values) => {
        try {
            if (mode === 'create') {
                const request: DataProductCreate = {
                    name: values.name,
                    namespace: values.namespace,
                    description: values.description,
                    owners: values.owners,
                    lifecycle_id: values.lifecycle_id,
                    type_id: values.type_id,
                    tag_ids: values.tag_ids ?? [],
                    domain_id: values.domain_id,
                    environment_ids: values.environment_ids,
                    visibility: values.visibility,
                };
                const response = await createDataProduct(request).unwrap();
                dispatchMessage({ content: t('Data Product created successfully'), type: 'success' });
                posthog.capture(PosthogEvents.CREATE_DATA_PRODUCT_COMPLETED, {
                    visibility: request.visibility,
                });

                if (fromMarketplace) {
                    navigate({
                        pathname: ApplicationPaths.MarketplaceCart,
                        search: new URLSearchParams({ createdProductId: response.id }).toString(),
                    });
                } else {
                    navigate(createDataProductIdPath(response.id));
                }
            } else if (mode === 'edit' && dataProductId) {
                if (!canEdit) {
                    dispatchMessage({ content: t('You are not allowed to edit this Data Product'), type: 'error' });
                    return;
                }

                const request: DataProductUpdate = {
                    name: values.name,
                    namespace: values.namespace,
                    description: values.description,
                    type_id: values.type_id,
                    lifecycle_id: values.lifecycle_id,
                    environment_ids: values.environment_ids,
                    tag_ids: values.tag_ids,
                };
                const response = await updateDataProduct({
                    dataProductUpdate: request,
                    id: dataProductId,
                }).unwrap();
                if (values.domain_id !== currentDataProduct?.domain.id) {
                    try {
                        await updateDataProductDomain({
                            id: dataProductId,
                            dataProductDomainUpdate: { domain_id: values.domain_id },
                        }).unwrap();
                    } catch {
                        dispatchMessage({
                            content: t('Data Product saved, but it could not be moved to the selected Domain'),
                            type: 'error',
                        });
                        return;
                    }
                }

                dispatchMessage({ content: t('Data Product updated successfully'), type: 'success' });
                navigate(createDataProductIdPath(response.id));
            }

            form.resetFields();
        } catch (_e) {
            const errorMessage =
                mode === 'edit' ? t('Failed to update Data Product') : t('Failed to create Data Product');
            dispatchMessage({ content: errorMessage, type: 'error' });
        }
    };

    const onCancel = () => {
        form.resetFields();
        if (mode === 'edit' && dataProductId) {
            navigate(createDataProductIdPath(dataProductId));
        } else {
            navigate(ApplicationPaths.Studio);
        }
    };

    const onFinishFailed: FormProps<DataProductCreate>['onFinishFailed'] = () => {
        dispatchMessage({ content: t('Please check for invalid form fields'), type: 'info' });
    };

    const handleDeleteDataProduct = async () => {
        if (canDelete && currentDataProduct) {
            try {
                await deleteDataProduct(currentDataProduct.id).unwrap();
                dispatchMessage({ content: t('Data Product deleted successfully'), type: 'success' });
                navigate(ApplicationPaths.Studio);
            } catch (_error) {
                dispatchMessage({
                    content: t('Failed to delete Data Product, please try again later'),
                    type: 'error',
                });
            }
        }
    };

    const ownerIds = useGetDataProductOwnerIds(currentDataProduct?.id);

    if (mode === 'edit' && (!currentDataProduct || ownerIds === undefined)) {
        return <Skeleton active />;
    }

    const initialValues = {
        name: currentDataProduct?.name,
        namespace: currentDataProduct?.namespace,
        description: currentDataProduct?.description,
        type_id: currentDataProduct?.type.id,
        lifecycle_id: currentDataProduct?.lifecycle?.id,
        domain_id: currentDataProduct?.domain.id,
        environment_ids: currentDataProduct?.environments.map((item) => item.environment_id),
        tag_ids: currentDataProduct?.tags.map((tag) => tag.id),
        owners: mode === 'edit' ? ownerIds : currentUser?.id ? [currentUser?.id] : [],
        visibility: currentDataProduct?.visibility,
    };

    return (
        <>
            {mode === 'edit' && <Typography.Title level={3}>{currentDataProduct?.name}</Typography.Title>}
            {mode === 'create' && <Typography.Title level={3}>{t('New Data Product')}</Typography.Title>}
            <Form<DataProductCreate>
                form={form}
                labelWrap
                labelCol={FORM_GRID_WRAPPER_COLS}
                wrapperCol={FORM_GRID_WRAPPER_COLS}
                layout="vertical"
                onFinish={onFinish}
                onFinishFailed={onFinishFailed}
                autoComplete="off"
                disabled={isLoading || !canSubmit}
                initialValues={initialValues}
            >
                <DataProductFormItems
                    form={form}
                    mode={mode}
                    currentDataProduct={currentDataProduct}
                    setAreFormItemsLoading={setAreFormItemsLoading}
                />
                <Form.Item>
                    <Row>
                        {mode !== 'create' && (
                            <Col>
                                <Popconfirm
                                    title={t('Are you sure you want to delete this Data Product?')}
                                    onConfirm={handleDeleteDataProduct}
                                    okText={t('Yes')}
                                    showCancel={false}
                                >
                                    <Button
                                        className={styles.formButton}
                                        type="default"
                                        danger
                                        loading={isDeleting}
                                        disabled={isLoading || !canDelete}
                                    >
                                        {t('Delete')}
                                    </Button>
                                </Popconfirm>
                            </Col>
                        )}
                        <Col flex="auto" />
                        <Col>
                            <Space>
                                <Button
                                    className={styles.formButton}
                                    type="default"
                                    onClick={onCancel}
                                    loading={isCreating || isUpdating}
                                    disabled={isLoading}
                                >
                                    {t('Cancel')}
                                </Button>
                                <Popconfirm
                                    title={<HiddenWarningText />}
                                    onConfirm={() => form.submit()}
                                    okText={t('Create')}
                                    cancelText={t('Cancel')}
                                    styles={{ root: { maxWidth: '30vw' } }}
                                    disabled={mode === 'edit' || visibility !== DataProductVisibility.Hidden}
                                >
                                    <Button
                                        className={styles.formButton}
                                        type="primary"
                                        htmlType={
                                            mode === 'create' && visibility === DataProductVisibility.Hidden
                                                ? 'button'
                                                : 'submit'
                                        }
                                        loading={isCreating || isUpdating}
                                        disabled={isLoading || !canSubmit}
                                    >
                                        {mode === 'edit' ? t('Save') : t('Create')}
                                    </Button>
                                </Popconfirm>
                            </Space>
                        </Col>
                    </Row>
                </Form.Item>
            </Form>
        </>
    );
}
