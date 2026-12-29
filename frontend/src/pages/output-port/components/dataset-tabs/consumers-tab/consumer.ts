import type { TFunction } from 'i18next';
import type {
    OutputPortInputPort,
    RevokeOutputPortAsInputPortRequest,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { getIdentityDisplayName } from '@/utils/identity.ts';

export function consumerName({ consuming_identity, consuming_abstract_data_product }: OutputPortInputPort) {
    if (consuming_identity) return getIdentityDisplayName(consuming_identity);
    return consuming_abstract_data_product?.name ?? '';
}

export function consumerId({ consuming_identity_id, consuming_abstract_data_product_id }: OutputPortInputPort) {
    return consuming_identity_id ?? consuming_abstract_data_product_id ?? '';
}

export function revokeRequestFor({
    consuming_identity_id,
    consuming_abstract_data_product_id,
}: OutputPortInputPort): RevokeOutputPortAsInputPortRequest {
    return consuming_identity_id
        ? { consuming_identity_id }
        : { consuming_data_product_id: consuming_abstract_data_product_id };
}

export function consumerType(
    t: TFunction,
    { consuming_identity, consuming_abstract_data_product }: OutputPortInputPort,
): string {
    if (consuming_identity) return consuming_identity.type === 'user' ? t('User') : t('Group');
    return consuming_abstract_data_product?.abstract_data_product_type === 'explorations'
        ? t('Exploration')
        : t('Data Product');
}
