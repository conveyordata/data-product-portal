import { Flex, Space, Tag, Typography, theme } from 'antd';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { EnvironmentsField } from '@/components/environments/environments-field.component.tsx';
import { AllowedConsumersLabel } from '@/components/technical-assets/allowed-consumers-label/allowed-consumers-label.component.tsx';
import type { GetDataProductResponse } from '@/store/api/services/generated/dataProductsApi.ts';
import type {
    AllowedConsumers,
    DataProductLifeCycle,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { createDataProductIdPath } from '@/types/navigation';
import type { TagModel } from '@/types/tag';

type Props = {
    lifecycle: DataProductLifeCycle | null;
    description: string;
    data_product?: GetDataProductResponse;
    domain: string;
    tags: TagModel[];
    namespace: string;
    allowedConsumers: AllowedConsumers;
};

export function OutputPortDescription({
    lifecycle,
    description,
    data_product,
    domain,
    tags,
    namespace,
    allowedConsumers,
}: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();

    return (
        <Flex vertical gap="medium">
            <Flex wrap gap="12px 36px">
                {data_product && (
                    <Space>
                        <Typography.Text strong>{t('Data Product')}</Typography.Text>
                        <Link to={createDataProductIdPath(data_product.id)}>
                            <Typography.Text style={{ color: token.colorPrimary }}>{data_product.name}</Typography.Text>
                        </Link>
                    </Space>
                )}

                <Space>
                    <Typography.Text strong>{t('Domain')}</Typography.Text>
                    <Typography.Text>{domain}</Typography.Text>
                </Space>

                <Space>
                    <Typography.Text strong>{t('Status')}</Typography.Text>
                    <Tag color={lifecycle?.color ?? 'default'}>{lifecycle?.name || t('Unknown')}</Tag>
                </Space>

                <Space>
                    <Typography.Text strong>{t('Namespace')}</Typography.Text>
                    <Typography.Text>{namespace}</Typography.Text>
                </Space>

                <AllowedConsumersLabel allowedConsumers={allowedConsumers} asField />
            </Flex>

            <EnvironmentsField environments={data_product?.environments || []} />

            {tags.length > 0 && (
                <Space wrap>
                    {tags.map((tag) => (
                        <Tag color={tag.rolled_up ? 'red' : 'success'} key={tag.id}>
                            {tag.value}
                        </Tag>
                    ))}
                </Space>
            )}

            {description && <Typography.Text italic>{description}</Typography.Text>}
        </Flex>
    );
}
