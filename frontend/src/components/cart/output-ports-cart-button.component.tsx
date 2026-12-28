import { ShoppingCartOutlined } from '@ant-design/icons';
import { Button, Tooltip } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import {
    ADD_TO_CART_BUTTON_PROPS,
    COMPACT_CART_BUTTON_PROPS,
    IN_CART_BUTTON_PROPS,
} from '@/components/cart/cart-button-props.ts';
import { SelectOutputPortsModal } from '@/components/cart/select-output-ports-modal.component.tsx';
import { useAppDispatch } from '@/store';
import { AssignmentFilter, useGetOutputPortsQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import type { SearchDataProductsOutputPort } from '@/store/api/services/generated/dataProductsSearchApi.ts';
import {
    addOutputPortToCart,
    removeOutputPortFromCart,
    selectCartOutputPortIds,
} from '@/store/features/cart/cart-slice.ts';

type Props = {
    outputPorts: SearchDataProductsOutputPort[];
    dataProductName: string;
    compact?: boolean;
    isLoading?: boolean;
};

export function OutputPortsCartButton({ outputPorts: visibleOutputPorts, dataProductName, compact, isLoading }: Props) {
    const { t } = useTranslation();
    const dispatch = useAppDispatch();
    const cartOutputPortIds = useSelector(selectCartOutputPortIds);
    const { data: requestable } = useGetOutputPortsQuery(AssignmentFilter.All);
    const outputPorts = requestable
        ? visibleOutputPorts.filter(({ id }) => requestable.output_ports.some((port) => port.id === id))
        : visibleOutputPorts;
    const inCartCount = outputPorts.filter((port) => cartOutputPortIds.includes(port.id)).length;
    const [modalOpen, setModalOpen] = useState(false);
    const single = outputPorts.length === 1 ? outputPorts[0] : undefined;

    const disabledReason =
        visibleOutputPorts.length > 0
            ? t("You can't request access to Invite only Output Ports. Ask the owner to add your Data Product.")
            : t("This Data Product doesn't share any data yet.");

    const onClick = () => {
        if (single && inCartCount > 0) {
            dispatch(removeOutputPortFromCart({ outputPortId: single.id }));
        } else if (single && single.access_modes.length <= 1) {
            dispatch(addOutputPortToCart({ outputPortId: single.id, accessModeId: single.access_modes[0]?.id }));
        } else {
            setModalOpen(true);
        }
    };

    return (
        <>
            <Tooltip title={!isLoading && outputPorts.length === 0 ? disabledReason : null}>
                <Button
                    {...(compact ? COMPACT_CART_BUTTON_PROPS : { icon: <ShoppingCartOutlined /> })}
                    disabled={outputPorts.length === 0}
                    {...(inCartCount > 0 ? IN_CART_BUTTON_PROPS : ADD_TO_CART_BUTTON_PROPS)}
                    onClick={onClick}
                >
                    {inCartCount === 0
                        ? t('Add to cart')
                        : single
                          ? t('In cart')
                          : t('{{count}} in cart', { count: inCartCount })}
                </Button>
            </Tooltip>
            {modalOpen && (
                <SelectOutputPortsModal
                    dataProduct={{ name: dataProductName, output_ports: outputPorts }}
                    onClose={() => setModalOpen(false)}
                />
            )}
        </>
    );
}
