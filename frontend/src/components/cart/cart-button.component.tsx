import { ArrowRightOutlined, CheckCircleFilled, ShoppingCartOutlined } from '@ant-design/icons';
import { Badge, Button, Flex, Popover, Typography, theme } from 'antd';
import { type ReactNode, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { Link, useLocation } from 'react-router';
import styles from '@/components/layout/navbar/cli-download/cli-download-button.module.scss';
import { selectCartOutputPortIds } from '@/store/features/cart/cart-slice.ts';
import { ApplicationPaths } from '@/types/navigation.ts';

function useAddedToCartPopover() {
    const cartOutputPortIds = useSelector(selectCartOutputPortIds);
    const { pathname } = useLocation();
    const previousIds = useRef(cartOutputPortIds);
    const [openOn, setOpenOn] = useState<string>();

    useEffect(() => {
        const added = cartOutputPortIds.some((outputPortId) => !previousIds.current.includes(outputPortId));
        previousIds.current = cartOutputPortIds;
        setOpenOn(added ? pathname : undefined);
    }, [cartOutputPortIds, pathname]);

    return { open: openOn === pathname, close: () => setOpenOn(undefined) };
}

type CartSummaryProps = {
    icon: ReactNode;
    title: string;
    description: string;
    actionLabel: string;
    actionPath: string;
};

function CartSummary({ icon, title, description, actionLabel, actionPath }: CartSummaryProps) {
    return (
        <Flex vertical gap="small" style={{ width: 280 }}>
            <Typography.Text strong>
                {icon} {title}
            </Typography.Text>
            <Typography.Text type="secondary">{description}</Typography.Text>
            <Link to={actionPath}>
                <Button type="primary" block icon={<ArrowRightOutlined />} iconPlacement="end">
                    {actionLabel}
                </Button>
            </Link>
        </Flex>
    );
}

export const CartButton = () => {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const count = useSelector(selectCartOutputPortIds).length;
    const { open: added, close } = useAddedToCartPopover();
    const { pathname } = useLocation();
    const [hoveredOn, setHoveredOn] = useState<string>();

    return (
        <Popover
            open={added || hoveredOn === pathname}
            destroyOnHidden
            trigger={added ? 'click' : ['hover', 'click']}
            onOpenChange={(next) => {
                setHoveredOn(next ? pathname : undefined);
                if (!next) close();
            }}
            placement="bottomRight"
            content={
                added ? (
                    <CartSummary
                        icon={<CheckCircleFilled style={{ color: token.colorSuccess }} />}
                        title={t('Added to your cart')}
                        description={t('You now have {{count}} Output Ports in your cart.', { count })}
                        actionLabel={t('Continue to checkout')}
                        actionPath={ApplicationPaths.MarketplaceCart}
                    />
                ) : count > 0 ? (
                    <CartSummary
                        icon={<ShoppingCartOutlined />}
                        title={t('Your cart')}
                        description={t('You have {{count}} Output Ports in your cart.', { count })}
                        actionLabel={t('Continue to checkout')}
                        actionPath={ApplicationPaths.MarketplaceCart}
                    />
                ) : (
                    <CartSummary
                        icon={<ShoppingCartOutlined />}
                        title={t('Your cart is empty')}
                        description={t('Add Output Ports from the Marketplace, then request access to them together.')}
                        actionLabel={t('Browse Marketplace')}
                        actionPath={ApplicationPaths.Marketplace}
                    />
                )
            }
        >
            <Badge count={count}>
                <Link to={ApplicationPaths.MarketplaceCart}>
                    <Button shape="circle" className={styles.iconButton} icon={<ShoppingCartOutlined />} />
                </Link>
            </Badge>
        </Popover>
    );
};
