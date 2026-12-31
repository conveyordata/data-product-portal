import { Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { LoadingSpinner } from '@/components/loading/loading-spinner/loading-spinner.tsx';
import {
    AccessDurationType,
    type GetOutputPortsResponseItem,
    useGetOutputPortAccessDurationsQuery,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { DataProductChoiceOptions } from '@/store/features/cart/cart-slice.ts';

type Props = {
    outputPort: GetOutputPortsResponseItem;
    dataProductTypeChoice: DataProductChoiceOptions;
};

export function OutputPortAccessDuration({ outputPort, dataProductTypeChoice }: Props) {
    const { data: accessDurations, isLoading } = useGetOutputPortAccessDurationsQuery({
        id: outputPort.id,
        dataProductId: outputPort.data_product_id,
    });
    const { t } = useTranslation();

    if (isLoading) {
        return <LoadingSpinner />;
    }

    if (!accessDurations) {
        return null;
    }

    const accessDuration = {
        [DataProductChoiceOptions.data_product]: accessDurations.data_product_access_duration,
        [DataProductChoiceOptions.exploration]: accessDurations.exploration_access_duration,
        [DataProductChoiceOptions.identity]: accessDurations.identity_access_duration,
    }[dataProductTypeChoice];

    return (
        <Typography.Text type="secondary">
            {accessDuration.access_duration_type === AccessDurationType.Permanent
                ? t('Permanent access')
                : t('Timebound access ({{count}} days)', { count: accessDuration.days })}
        </Typography.Text>
    );
}
