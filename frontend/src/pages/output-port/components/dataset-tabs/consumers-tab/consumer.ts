import type { TFunction } from 'i18next';
import type {
    OutputPortInputPort,
    RevokeOutputPortAsInputPortRequest,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';

export function consumerName({ consuming_identity, consuming_abstract_data_product }: OutputPortInputPort) {
    if (consuming_identity?.type === 'user') {
        return `${consuming_identity.first_name} ${consuming_identity.last_name}`;
    }
    return consuming_identity?.display_name ?? consuming_abstract_data_product?.name ?? '';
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
