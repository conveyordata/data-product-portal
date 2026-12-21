import { Button, Flex, Form, type FormProps, Input, Popconfirm, Select, Skeleton, Space } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { EnvironmentChangesModal } from '@/components/environment-settings/environment-changes-modal.component';
import { EnvironmentSettingsFields } from '@/components/environment-settings/environment-settings-section.component';
import { SharedConfigurationFields } from '@/components/environment-settings/shared-configuration-fields.component';
import { useEnvironmentSettings } from '@/components/environment-settings/use-environment-settings';
import { ResourceNameFormItem } from '@/components/resource-name/resource-name-form-item.tsx';
import { FORM_GRID_WRAPPER_COLS, MAX_DESCRIPTION_INPUT_LENGTH } from '@/constants/form.constants.ts';
import { useCheckAccessQuery } from '@/store/api/services/generated/authorizationApi.ts';
import { useGetTagsQuery } from '@/store/api/services/generated/configurationTagsApi.ts';
import { useGetDataProductQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import {
    useGetTechnicalAssetQuery,
    useRemoveTechnicalAssetMutation,
    useUpdateTechnicalAssetMutation,
} from '@/store/api/services/generated/dataProductsTechnicalAssetsApi.ts';
import { useGetPluginsQuery } from '@/store/api/services/generated/pluginsApi.ts';
import { useResourceNameConstraintsQuery } from '@/store/api/services/generated/resourceNamesApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';
import { createDataOutputIdPath, createDataProductIdPath } from '@/types/navigation.ts';
import type { TechnicalAssetsCreateForm } from '@/types/technical-asset';
import { dispatchMessage } from '@/utils/feedback.ts';
import { selectFilterOptionByLabel } from '@/utils/form.helper.ts';
import styles from './technical-asset-form.module.scss';

type Props = {
    mode: 'edit';
    dataProductId: string;
    technicalAssetId: string;
};

export function TechnicalAssetForm({ mode, dataProductId, technicalAssetId }: Props) {
    const { t } = useTranslation();
    const navigate = useNavigate();
    const { data: currentTechnicalAsset, isFetching: isFetchingInitialValues } = useGetTechnicalAssetQuery({
        id: technicalAssetId,
        dataProductId: dataProductId,
    });
    const { data: dataProduct } = useGetDataProductQuery(currentTechnicalAsset?.owner.id ?? '', {
        skip: !currentTechnicalAsset?.owner.id || isFetchingInitialValues || !technicalAssetId,
    });
    const { data: { tags: availableTags = [] } = {}, isFetching: isFetchingTags } = useGetTagsQuery();
    const [updateTechnicalAsset, { isLoading: isUpdating }] = useUpdateTechnicalAssetMutation();
    const [deleteTechnicalAsset, { isLoading: isArchiving }] = useRemoveTechnicalAssetMutation();
    const [form] = Form.useForm<TechnicalAssetsCreateForm>();
    const environmentSettings = useEnvironmentSettings(dataProductId, currentTechnicalAsset);
    const [pendingValues, setPendingValues] = useState<TechnicalAssetsCreateForm>();

    const { data: update_access } = useCheckAccessQuery(
        {
            resource: dataProduct?.id,
            action: AuthorizationAction.DATA_PRODUCT__UPDATE_TECHNICAL_ASSET,
        },
        { skip: !dataProduct?.id },
    );
    const { data: delete_access } = useCheckAccessQuery(
        {
            resource: dataProduct?.id,
            action: AuthorizationAction.DATA_PRODUCT__DELETE_TECHNICAL_ASSET,
        },
        { skip: !dataProduct?.id },
    );

    const canEdit = mode === 'edit' && (update_access?.allowed ?? false);
    const canDelete = mode === 'edit' && (delete_access?.allowed ?? false);

    const isLoading = isFetchingInitialValues || isFetchingTags;
    const tagSelectOptions = availableTags.map((tag) => ({ label: tag.value, value: tag.id }));
    const { data: constraints } = useResourceNameConstraintsQuery();
    const { data: { plugins } = {} } = useGetPluginsQuery();
    const pluginMetadata = plugins?.find((plugin) => plugin.plugin === currentTechnicalAsset?.configuration.name);

    const handleDeleteTechnicalAsset = async () => {
        if (canDelete && currentTechnicalAsset && dataProduct) {
            try {
                await deleteTechnicalAsset({
                    dataProductId: currentTechnicalAsset.owner_id,
                    id: currentTechnicalAsset.id,
                }).unwrap();
                dispatchMessage({ content: t('Technical Asset deleted successfully'), type: 'success' });
                navigate(createDataProductIdPath(dataProduct.id));
            } catch (_error) {
                dispatchMessage({
                    content: t('Failed to delete Technical Asset, please try again later'),
                    type: 'error',
                });
            }
        }
    };

    const onSubmit: FormProps<TechnicalAssetsCreateForm>['onFinish'] = async (values) => {
        if (environmentSettings.hasChanges) {
            if (await environmentSettings.validateNow()) setPendingValues(values);
            return;
        }
        save(values);
    };

    const save = async (values: TechnicalAssetsCreateForm) => {
        try {
            if (technicalAssetId && currentTechnicalAsset) {
                if (!canEdit) {
                    dispatchMessage({ content: t('You are not allowed to edit this Technical Asset'), type: 'error' });
                    return;
                }

                if (environmentSettings.hasChanges) {
                    const saved = await environmentSettings.save();
                    setPendingValues(undefined);
                    if (!saved) {
                        return;
                    }
                }

                const existingTagIds = currentTechnicalAsset.tags.map((tag) => tag.id);
                const submittedTagIds = values.tag_ids ?? [];
                const metadataChanged =
                    values.name !== currentTechnicalAsset.name ||
                    values.description !== currentTechnicalAsset.description ||
                    existingTagIds.length !== submittedTagIds.length ||
                    existingTagIds.some((id, index) => id !== submittedTagIds[index]);

                if (!environmentSettings.hasChanges || metadataChanged) {
                    await updateTechnicalAsset({
                        id: technicalAssetId,
                        dataProductId: currentTechnicalAsset.owner_id,
                        technicalAssetUpdate: {
                            name: values.name,
                            description: values.description,
                            tag_ids: submittedTagIds,
                        },
                    }).unwrap();
                }

                dispatchMessage({ content: t('Technical Asset updated successfully'), type: 'success' });

                navigate(createDataOutputIdPath(technicalAssetId, currentTechnicalAsset.owner.id));
            }

            form.resetFields();
        } catch (_e) {
            const errorMessage = t('Failed to update Technical Asset');
            dispatchMessage({ content: errorMessage, type: 'error' });
        }
    };

    const onSubmitFailed: FormProps<TechnicalAssetsCreateForm>['onFinishFailed'] = () => {
        dispatchMessage({ content: t('Please check for invalid form fields'), type: 'info' });
    };

    const onCancel = () => {
        form.resetFields();
        if (technicalAssetId && currentTechnicalAsset) {
            navigate(createDataOutputIdPath(technicalAssetId, currentTechnicalAsset.owner.id));
        }
    };

    if (mode === 'edit' && !currentTechnicalAsset) {
        return <Skeleton active />;
    }

    const initialValues = {
        namespace: currentTechnicalAsset?.namespace,
        name: currentTechnicalAsset?.name,
        description: currentTechnicalAsset?.description,
        tag_ids: currentTechnicalAsset?.tags.map((tag) => tag.id),
    };

    return (
        <Form
            form={form}
            labelWrap
            labelCol={FORM_GRID_WRAPPER_COLS}
            wrapperCol={FORM_GRID_WRAPPER_COLS}
            layout="vertical"
            onFinish={onSubmit}
            onFinishFailed={onSubmitFailed}
            autoComplete="off"
            disabled={isLoading || !canEdit}
            initialValues={initialValues}
        >
            <Form.Item<TechnicalAssetsCreateForm>
                name="name"
                label={t('Name')}
                tooltip={t('The name of your Technical Asset')}
                rules={[
                    {
                        required: true,
                        message: t('Please provide the name of the Technical Asset'),
                    },
                ]}
            >
                <Input />
            </Form.Item>
            <ResourceNameFormItem
                form={form}
                tooltip={t('The namespace of the Technical Asset')}
                max_length={pluginMetadata?.namespace_max_length ?? constraints?.max_length}
                editToggleDisabled
                canEditResourceName={false}
            />
            <Form.Item<TechnicalAssetsCreateForm>
                name="description"
                label={t('Description')}
                tooltip={t('A description for your Technical Asset')}
                rules={[
                    {
                        required: true,
                        message: t('Please provide a description for the Technical Asset'),
                    },
                    {
                        max: MAX_DESCRIPTION_INPUT_LENGTH,
                        message: t('Description must be less than {{length}} characters', {
                            length: MAX_DESCRIPTION_INPUT_LENGTH,
                        }),
                    },
                ]}
            >
                <Input.TextArea rows={3} count={{ show: true, max: MAX_DESCRIPTION_INPUT_LENGTH }} />
            </Form.Item>
            <Form.Item<TechnicalAssetsCreateForm> name="tag_ids" label={t('Tags')}>
                <Select
                    placeholder={t('Select Technical Asset tags')}
                    mode="multiple"
                    tokenSeparators={[',']}
                    options={tagSelectOptions}
                    showSearch={{ filterOption: selectFilterOptionByLabel }}
                />
            </Form.Item>
            {environmentSettings.hasEditableSharedFields && (
                <Form.Item label={t('Configuration')}>
                    <SharedConfigurationFields
                        uiMetadata={environmentSettings.sharedMetadata}
                        values={environmentSettings.sharedValues}
                        onChange={environmentSettings.setSharedValue}
                        disabled={isLoading || !canEdit || environmentSettings.isSaving}
                        generalError={environmentSettings.sharedGeneralError}
                        fieldErrors={environmentSettings.sharedFieldErrors}
                        idPrefix="edit-technical-asset-config"
                    />
                </Form.Item>
            )}
            {environmentSettings.hasEnvironmentSettings && (
                <Form.Item label={t('Environment Settings')}>
                    <EnvironmentSettingsFields
                        settings={environmentSettings}
                        disabled={isLoading || !canEdit || environmentSettings.isSaving}
                    />
                </Form.Item>
            )}
            <EnvironmentChangesModal
                open={pendingValues !== undefined}
                environments={environmentSettings.environments}
                changes={environmentSettings.changes}
                sharedChanges={environmentSettings.sharedChanges}
                loading={isUpdating || environmentSettings.isSaving}
                onConfirm={() => pendingValues && save(pendingValues)}
                onCancel={() => setPendingValues(undefined)}
            />
            <Form.Item>
                <Flex justify="space-between">
                    <div>
                        {canDelete && (
                            <Popconfirm
                                title={t('Are you sure you want to delete this Technical Asset?')}
                                onConfirm={handleDeleteTechnicalAsset}
                                okText={t('Yes')}
                                cancelText={t('No')}
                            >
                                <Button
                                    className={styles.formButton}
                                    type="default"
                                    danger
                                    loading={isArchiving}
                                    disabled={isLoading}
                                >
                                    {t('Delete')}
                                </Button>
                            </Popconfirm>
                        )}
                    </div>
                    <Space>
                        <Button
                            className={styles.formButton}
                            type="default"
                            onClick={onCancel}
                            loading={isUpdating}
                            disabled={isLoading || !canEdit}
                        >
                            {t('Cancel')}
                        </Button>
                        <Button
                            className={styles.formButton}
                            type="primary"
                            htmlType="submit"
                            loading={isUpdating || environmentSettings.isValidating}
                            disabled={isLoading || !canEdit || environmentSettings.hasErrors}
                        >
                            {t('Save')}
                        </Button>
                    </Space>
                </Flex>
            </Form.Item>
        </Form>
    );
}
