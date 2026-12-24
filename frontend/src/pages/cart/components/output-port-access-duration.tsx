import { Flex, Typography } from 'antd';
import { useMemo } from 'react';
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
    const forIdentity = dataProductTypeChoice === DataProductChoiceOptions.identity;
    const { data: accessDurations, isLoading } = useGetOutputPortAccessDurationsQuery(
        { id: outputPort.id, dataProductId: outputPort.data_product_id },
        { skip: forIdentity },
    );
    const { t } = useTranslation();

    const { label } = useMemo(() => {
        if (forIdentity) {
            return { label: t('Permanent access') };
        }
        if (!accessDurations) {
            return { label: '', isPermanent: true };
        }
        const abstractTypeAccessDuration =
            dataProductTypeChoice === DataProductChoiceOptions.data_product
                ? accessDurations?.data_product_access_duration
                : accessDurations?.exploration_access_duration;
        const isPermanent = abstractTypeAccessDuration.access_duration_type === AccessDurationType.Permanent;
        return {
            label: isPermanent
                ? t('Permanent access')
                : t('Timebound access ({{count}} days)', {
                      count: abstractTypeAccessDuration.days,
                  }),
            isPermanent,
        };
    }, [accessDurations, dataProductTypeChoice, forIdentity, t]);

    if (isLoading) {
        return <LoadingSpinner />;
    }

    return (
        <Flex align="center" gap="small">
            <Typography.Text type="secondary">{label}</Typography.Text>
        </Flex>
    );
}
