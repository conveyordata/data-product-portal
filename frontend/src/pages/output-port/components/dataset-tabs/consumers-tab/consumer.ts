import type { TFunction } from 'i18next';
import {
    InputPortConsumerType,
    type OutputPortInputPort,
    type RevokeOutputPortAsInputPortRequest,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { getIdentityDisplayName, getIdentityTypeLabel } from '@/utils/identity.ts';

export function consumerName({ consuming_identity, consuming_abstract_data_product }: OutputPortInputPort) {
    if (consuming_identity) return getIdentityDisplayName(consuming_identity);
    return consuming_abstract_data_product?.name ?? '';
}

export function consumerId({ consuming_identity_id, consuming_abstract_data_product_id }: OutputPortInputPort) {
    return consuming_identity_id ?? consuming_abstract_data_product_id ?? '';
}

export function consumerRequestFor({
    consumer_type,
    consuming_identity_id,
    consuming_abstract_data_product_id,
}: OutputPortInputPort): RevokeOutputPortAsInputPortRequest {
    switch (consumer_type) {
        case InputPortConsumerType.Identity:
            return { consuming_identity_id };
        case InputPortConsumerType.AbstractDataProduct:
            return { consuming_data_product_id: consuming_abstract_data_product_id };
    }
}

export function consumerType(
    t: TFunction,
    { consumer_type, consuming_identity, consuming_abstract_data_product }: OutputPortInputPort,
): string {
    switch (consumer_type) {
        case InputPortConsumerType.Identity:
            return consuming_identity ? getIdentityTypeLabel(consuming_identity, t) : '';
        case InputPortConsumerType.AbstractDataProduct:
            return consuming_abstract_data_product?.abstract_data_product_type === 'explorations'
                ? t('Exploration')
                : t('Data Product');
    }
}
