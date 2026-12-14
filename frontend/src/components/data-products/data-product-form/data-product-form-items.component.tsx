import { Alert, Button, Form, Input, Radio, Select, Skeleton, Tooltip, Typography } from 'antd';
import type { FormInstance } from 'antd/es/form/hooks/useForm';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useDebouncedCallback } from 'use-debounce';
import { HiddenWarningText } from '@/components/data-products/data-product-form/hidden-warning.tsx';
import { NoCreatableDomainAlert } from '@/components/domains/no-creatable-domain-alert.component.tsx';
import { ResourceNameFormItem } from '@/components/resource-name/resource-name-form-item.tsx';
import { MAX_DESCRIPTION_INPUT_LENGTH } from '@/constants/form.constants.ts';
import { useAllowedDomainSelection, useDomainsAllowing } from '@/hooks/use-domains-allowing.ts';
import { useGetDataProductsLifecyclesQuery } from '@/store/api/services/generated/configurationDataProductLifecyclesApi.ts';
import { useGetDataProductsTypesQuery } from '@/store/api/services/generated/configurationDataProductTypesApi.ts';
import { useGetEnvironmentsQuery } from '@/store/api/services/generated/configurationEnvironmentsApi.ts';
import { useGetTagsQuery } from '@/store/api/services/generated/configurationTagsApi.ts';
import {
    type DataProductCreate,
    DataProductVisibility,
    type GetDataProductResponse,
} from '@/store/api/services/generated/dataProductsApi.ts';
import {
    ResourceNameModel,
    useLazySanitizeResourceNameQuery,
    useLazyValidateResourceNameQuery,
    useResourceNameConstraintsQuery,
} from '@/store/api/services/generated/resourceNamesApi.ts';
import { useGetUsersQuery } from '@/store/api/services/generated/usersApi.ts';
import { AuthorizationAction } from '@/types/authorization/rbac-actions.ts';
import { useGetDataProductOwners } from '@/utils/data-product-role.helper.ts';
import { selectFilterOptionByLabel, selectFilterOptionByLabelAndValue } from '@/utils/form.helper.ts';
import {
    getIdentityDisplayName,
    getIdentitySecondaryLabel,
    getIdentityTypeLabel,
    identityMatchesSearch,
} from '@/utils/identity.ts';

const { TextArea } = Input;

type Props<T extends DataProductCreate> = {
    form: FormInstance<T>;
    currentDataProduct?: GetDataProductResponse;
    mode: 'create' | 'edit';
    setAreFormItemsLoading: (loading: boolean) => void;
};
export const DataProductFormItems = <T extends DataProductCreate>({
    form: formT,
    mode,
    currentDataProduct,
    setAreFormItemsLoading,
}: Props<T>) => {
    const form = formT as unknown as FormInstance<DataProductCreate>;
    const { t } = useTranslation();

    const { data: lifecycles = undefined, isFetching: isFetchingLifecycles } = useGetDataProductsLifecyclesQuery();
    const { domains: allowedDomains, isFetching: isFetchingDomains } = useDomainsAllowing(
        AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT,
    );
    useAllowedDomainSelection(form, mode === 'create' ? allowedDomains : undefined);
    const { data: { environments } = {}, isFetching: isFetchingEnvironments } = useGetEnvironmentsQuery();
    const { data: dataProductTypes = undefined, isFetching: isFetchingDataProductTypes } =
        useGetDataProductsTypesQuery();
    const usersQuery = useGetUsersQuery(undefined, { skip: mode !== 'create' });
    const { isFetching: isFetchingUsers } = usersQuery;
    const owners = useGetDataProductOwners(currentDataProduct?.id);
    const { data: { tags: availableTags = [] } = {}, isFetching: isFetchingTags } = useGetTagsQuery();
    const [
        sanitizeResourceName,
        {
            data: sanitizedResourceName,
            isSuccess: sanitizedResourceNameSuccess,
            isFetching: sanitizingResourceName,
            originalArgs: sanitizedName,
        },
    ] = useLazySanitizeResourceNameQuery();
    const [validateResourceName] = useLazyValidateResourceNameQuery();
    const { data: constraints } = useResourceNameConstraintsQuery();
    useEffect(() => {
        setAreFormItemsLoading(
            (isFetchingTags ||
                isFetchingUsers ||
                isFetchingDataProductTypes ||
                isFetchingDomains ||
                isFetchingEnvironments ||
                isFetchingLifecycles) ??
                true,
        );
    }, [
        isFetchingTags,
        isFetchingUsers,
        isFetchingDataProductTypes,
        isFetchingDomains,
        isFetchingEnvironments,
        isFetchingLifecycles,
        setAreFormItemsLoading,
    ]);

    const dataProductNameValue = Form.useWatch('name', form);
    const visibility = Form.useWatch('visibility', form);
    const savedEnvironmentIds = currentDataProduct?.environments.map((item) => item.environment_id) ?? [];
    const selectedEnvironmentIds: string[] = Form.useWatch('environment_ids', form) ?? [];
    const [environmentSearch, setEnvironmentSearch] = useState('');
    const allEnvironmentsSelected =
        !!environments?.length && environments.every((environment) => selectedEnvironmentIds.includes(environment.id));

    useEffect(() => {
        if (mode === 'create' && environments && form.getFieldValue('environment_ids') === undefined) {
            form.setFieldValue(
                'environment_ids',
                environments
                    .filter((environment) => environment.is_global !== false)
                    .map((environment) => environment.id),
            );
        }
    }, [environments, form, mode]);

    const currentDomain = currentDataProduct?.domain;
    const domainOptions = [
        ...(currentDomain && !allowedDomains?.some((domain) => domain.id === currentDomain.id) ? [currentDomain] : []),
        ...(allowedDomains ?? []),
    ].map((domain) => ({ label: domain.name, value: domain.id }));

    const [canEditResourceName, setCanEditResourceName] = useState<boolean>(false);

    const dataProductTypeSelectOptions = dataProductTypes?.data_product_types.map((type) => ({
        label: type.name,
        value: type.id,
    }));
    const ownerSelectOptions = (
        mode === 'create'
            ? (usersQuery.currentData?.users ?? []).map((user) => ({ ...user, type: 'user' as const }))
            : (owners ?? [])
    ).map((owner) => ({
        label: `${getIdentityDisplayName(owner)} (${getIdentityTypeLabel(owner, t)}: ${getIdentitySecondaryLabel(owner)})`,
        value: owner.id,
        identity: owner,
    }));
    const tagSelectOptions = availableTags.map((tag) => ({ label: tag.value, value: tag.id }));

    const fetchResourceNameDebounced = useDebouncedCallback((name: string) => sanitizeResourceName({ name }), 500);

    useEffect(() => {
        if (mode === 'create' && !canEditResourceName) {
            form.setFields([
                {
                    name: 'namespace',
                    validating: true,
                    errors: [],
                },
            ]);
            fetchResourceNameDebounced(dataProductNameValue ?? '');
        }
    }, [form, mode, canEditResourceName, dataProductNameValue, fetchResourceNameDebounced]);

    const namespaceIsCurrent =
        sanitizedResourceNameSuccess && !sanitizingResourceName && sanitizedName?.name === (dataProductNameValue ?? '');

    useEffect(() => {
        if (mode === 'create' && !canEditResourceName && namespaceIsCurrent && sanitizedResourceName) {
            if (dataProductNameValue && !sanitizedResourceName.resource_name) {
                setCanEditResourceName(true);
            }
            form.setFieldValue('namespace', sanitizedResourceName.resource_name);
            form.validateFields(['namespace']);
        }
    }, [form, mode, canEditResourceName, dataProductNameValue, namespaceIsCurrent, sanitizedResourceName]);

    const resourceNameValidationCallback = useCallback(
        (resourceName: string) =>
            validateResourceName({ resourceName: resourceName, model: ResourceNameModel.DataProduct }).unwrap(),
        [validateResourceName],
    );

    if (mode === 'edit' && (!currentDataProduct || owners === undefined)) {
        return <Skeleton active />;
    }

    return (
        <>
            {mode === 'create' && <NoCreatableDomainAlert action={AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT} />}
            <Form.Item<DataProductCreate>
                name="name"
                label={t('Name')}
                tooltip={t('The name of your Data Product')}
                rules={[
                    {
                        required: true,
                        message: t('Please provide the name of the Data Product'),
                    },
                ]}
            >
                <Input data-cy="data-product-name" />
            </Form.Item>
            <ResourceNameFormItem
                form={form}
                tooltip={t('The namespace of the Data Product')}
                max_length={constraints?.max_length}
                editToggleDisabled={mode === 'edit'}
                canEditResourceName={canEditResourceName}
                toggleCanEditResourceName={() => setCanEditResourceName((prev) => !prev)}
                validationRequired={mode === 'create'}
                validateResourceName={resourceNameValidationCallback}
            />
            <Form.Item<DataProductCreate>
                name="owners"
                label={t('Owners')}
                tooltip={t('The owners of the Data Product')}
                rules={[
                    {
                        required: true,
                        message: t('Please select at least one owner for the Data Product'),
                    },
                ]}
                extra={
                    mode === 'create' && usersQuery.isError ? (
                        <Alert
                            type="error"
                            title={t("Couldn't load {{subject}}", { subject: t('users') })}
                            showIcon
                            action={
                                <Button size="small" onClick={() => usersQuery.refetch()}>
                                    {t('Try again')}
                                </Button>
                            }
                        />
                    ) : undefined
                }
            >
                <Select
                    loading={isFetchingUsers}
                    mode="multiple"
                    options={ownerSelectOptions}
                    showSearch={{
                        filterOption: (search, option) => !!option && identityMatchesSearch(option.identity, search),
                    }}
                    disabled={mode !== 'create' || !usersQuery.currentData}
                    tokenSeparators={[',']}
                />
            </Form.Item>
            <Form.Item<DataProductCreate>
                name="type_id"
                label={t('Type')}
                rules={[
                    {
                        required: true,
                        message: t('Please select the type of the Data Product'),
                    },
                ]}
            >
                <Select
                    data-cy="data-product-type"
                    loading={isFetchingDataProductTypes}
                    allowClear
                    showSearch={{ filterOption: selectFilterOptionByLabelAndValue }}
                    options={dataProductTypeSelectOptions}
                    popupRender={(menu) => <div data-cy="data-product-type-options">{menu}</div>}
                />
            </Form.Item>
            <Form.Item<DataProductCreate>
                name="lifecycle_id"
                label={t('Status')}
                rules={[
                    {
                        required: true,
                        message: t('Please select the status of the Data Product'),
                    },
                ]}
            >
                <Select
                    data-cy="data-product-lifecycle"
                    loading={isFetchingLifecycles}
                    options={lifecycles?.data_product_life_cycles.map((lifecycle) => ({
                        value: lifecycle.id,
                        label: lifecycle.name,
                    }))}
                    showSearch={{ filterOption: selectFilterOptionByLabelAndValue }}
                    allowClear
                    popupRender={(menu) => <div data-cy="data-product-lifecycle-options">{menu}</div>}
                />
            </Form.Item>
            <Form.Item<DataProductCreate>
                name="domain_id"
                label={t('Domain')}
                tooltip={t('The domain to which this Data Product belongs')}
                rules={[
                    {
                        required: true,
                        message: t('Please select the domain of the Data Product'),
                    },
                ]}
            >
                <Select
                    data-cy="data-product-domain"
                    loading={isFetchingDomains}
                    options={domainOptions}
                    showSearch={{ filterOption: selectFilterOptionByLabelAndValue }}
                    allowClear={mode !== 'create' || allowedDomains?.length !== 1}
                    popupRender={(menu) => <div data-cy="data-product-domain-options">{menu}</div>}
                />
            </Form.Item>
            <Form.Item<DataProductCreate>
                name="environment_ids"
                label={t('Environments')}
                tooltip={t('Environments apply to all Technical Assets and Output Ports in this Data Product')}
                rules={[{ required: true, message: t('Please select at least one environment') }]}
                getValueFromEvent={(selected: string[]) => [...new Set([...savedEnvironmentIds, ...selected])]}
            >
                <Select
                    data-cy="data-product-environments"
                    mode="multiple"
                    loading={isFetchingEnvironments}
                    options={environments?.map((environment) => ({
                        label: environment.name,
                        value: environment.id,
                        disabled: savedEnvironmentIds.includes(environment.id),
                    }))}
                    showSearch={{ filterOption: selectFilterOptionByLabel, onSearch: setEnvironmentSearch }}
                    onChange={() => setEnvironmentSearch('')}
                    onOpenChange={(open) => {
                        if (!open) setEnvironmentSearch('');
                    }}
                    allowClear={mode === 'create'}
                    labelRender={({ label, value }) => (
                        <Tooltip
                            title={
                                typeof value === 'string' && savedEnvironmentIds.includes(value)
                                    ? t(
                                          'Declared environments cannot be removed because resources may already be provisioned in them.',
                                      )
                                    : undefined
                            }
                        >
                            <span>{label}</span>
                        </Tooltip>
                    )}
                    notFoundContent={
                        <Typography.Text type="secondary">
                            {environmentSearch.trim()
                                ? t('No matching environments')
                                : t('No environments are configured')}
                        </Typography.Text>
                    }
                    popupRender={(menu) => (
                        <div data-cy="data-product-environments-options">
                            {menu}
                            {allEnvironmentsSelected && !environmentSearch.trim() && (
                                <Typography.Text type="secondary">
                                    {t('All available environments are already selected')}
                                </Typography.Text>
                            )}
                        </div>
                    )}
                />
            </Form.Item>
            <Form.Item<DataProductCreate> name="tag_ids" label={t('Tags')}>
                <Select
                    tokenSeparators={[',']}
                    placeholder={t('Select Data Product tags')}
                    mode="multiple"
                    options={tagSelectOptions}
                    showSearch={{ filterOption: selectFilterOptionByLabel }}
                />
            </Form.Item>
            <Form.Item
                name="visibility"
                label={t('Visibility')}
                tooltip={t('The visibility of the Data Product, this cannot be changed after creation')}
                initialValue={mode === 'create' ? DataProductVisibility.Discoverable : undefined}
            >
                <Radio.Group
                    optionType="button"
                    options={[
                        { label: t('Discoverable'), value: DataProductVisibility.Discoverable },
                        { label: t('Hidden'), value: DataProductVisibility.Hidden },
                    ]}
                    disabled={mode === 'edit'}
                />
            </Form.Item>
            {visibility === DataProductVisibility.Hidden && (
                <Form.Item>
                    <Alert type="warning" showIcon title={<HiddenWarningText />} />
                </Form.Item>
            )}
            <Form.Item<DataProductCreate>
                name="description"
                label={t('Description')}
                tooltip={t('A description for your Data Product')}
                rules={[
                    {
                        required: true,
                        message: t('Please provide a description for the Data Product'),
                    },
                    {
                        max: MAX_DESCRIPTION_INPUT_LENGTH,
                        message: t('Description must be less than {{length}} characters', {
                            length: MAX_DESCRIPTION_INPUT_LENGTH,
                        }),
                    },
                ]}
            >
                <TextArea
                    data-cy="data-product-description"
                    rows={4}
                    count={{ show: true, max: MAX_DESCRIPTION_INPUT_LENGTH }}
                />
            </Form.Item>
        </>
    );
};
