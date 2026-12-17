import { Form, Select, Space, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import { AssignmentFilter, useGetDataProductsQuery } from '@/store/api/services/generated/dataProductsApi.ts';
import { useGetExplorationsQuery } from '@/store/api/services/generated/explorationsApi.ts';

type Consumer = { id: string; name: string; description?: string | null };

type Props = {
    name: string;
    exclude?: string[];
    openOnMount?: boolean;
};

type ConsumerSelectProps = Props & {
    consumers: Consumer[];
    loading: boolean;
    label: string;
    placeholder: string;
    requiredMessage: string;
};

function ConsumerSelectFormItem({
    name,
    exclude = [],
    openOnMount,
    consumers,
    loading,
    label,
    placeholder,
    requiredMessage,
}: ConsumerSelectProps) {
    return (
        <Form.Item name={name} label={label} rules={[{ required: true, message: requiredMessage }]}>
            <Select
                placeholder={placeholder}
                showSearch={{ optionFilterProp: 'label' }}
                autoFocus={openOnMount}
                defaultOpen={openOnMount}
                loading={loading}
                options={consumers
                    .filter(({ id }) => !exclude.includes(id))
                    .map(({ id, name, description }) => ({ value: id, label: name, description }))}
                optionRender={(option) => (
                    <Space vertical>
                        <Typography.Text>{option.data.label}</Typography.Text>
                        <Typography.Text type="secondary">{option.data.description}</Typography.Text>
                    </Space>
                )}
            />
        </Form.Item>
    );
}

export function DataProductSelectFormItem(props: Props) {
    const { t } = useTranslation();
    const currentUser = useSelector(selectCurrentUser);
    const { data: { data_products = [] } = {}, isFetching } = useGetDataProductsQuery(AssignmentFilter.OnlyAssigned, {
        skip: !currentUser?.id,
    });
    return (
        <ConsumerSelectFormItem
            {...props}
            consumers={data_products}
            loading={isFetching}
            label={t('Data Product')}
            placeholder={t('Search Data Products')}
            requiredMessage={t('Please select a Data Product')}
        />
    );
}

export function ExplorationSelectFormItem(props: Props) {
    const { t } = useTranslation();
    const currentUser = useSelector(selectCurrentUser);
    const { data: { explorations = [] } = {}, isFetching } = useGetExplorationsQuery(currentUser?.id, {
        skip: !currentUser?.id,
    });
    return (
        <ConsumerSelectFormItem
            {...props}
            consumers={explorations}
            loading={isFetching}
            label={t('Exploration')}
            placeholder={t('Search Exploration')}
            requiredMessage={t('Please select an Exploration')}
        />
    );
}
