import { useTranslation } from 'react-i18next';
import BlurredText from '@/components/blurred/blurred-text.tsx';
import { AbstractProductIcon } from '@/components/icons';
import { TableCellAvatar } from '@/components/list/table-cell-avatar/table-cell-avatar.component.tsx';
import type {
    AbstractDataProductInfo,
    User,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import { createAbstractDataProductIdPath } from '@/types/navigation.ts';

type Props = {
    requestedBy: User;
    consumingAbstractDataProductId: string;
    consumingAbstractDataProduct: AbstractDataProductInfo;
};
export function ConsumerColumn({ consumingAbstractDataProduct, consumingAbstractDataProductId, requestedBy }: Props) {
    const { t } = useTranslation();
    return (
        <TableCellAvatar
            popover={
                consumingAbstractDataProduct.is_redacted
                    ? {
                          title: t(
                              'The consumer is a hidden Data Product, contact the requester ({{ requester }}) for more information',
                              { requester: requestedBy.email },
                          ),
                      }
                    : undefined
            }
            linkTo={
                consumingAbstractDataProduct.is_redacted
                    ? undefined
                    : createAbstractDataProductIdPath(
                          consumingAbstractDataProductId,
                          consumingAbstractDataProduct.abstract_data_product_type,
                      )
            }
            icon={<AbstractProductIcon type={consumingAbstractDataProduct.abstract_data_product_type} />}
            title={
                consumingAbstractDataProduct.is_redacted ? (
                    <BlurredText>{consumingAbstractDataProduct.name}</BlurredText>
                ) : (
                    consumingAbstractDataProduct.name
                )
            }
        />
    );
}
