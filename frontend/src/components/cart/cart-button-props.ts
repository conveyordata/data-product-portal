import type { ButtonProps } from 'antd';

type CartButtonProps = Pick<ButtonProps, 'color' | 'variant'>;

export const ADD_TO_CART_BUTTON_PROPS: CartButtonProps = { color: 'primary', variant: 'solid' };
export const IN_CART_BUTTON_PROPS: CartButtonProps = { color: 'green', variant: 'filled' };
// The minWidth is the width of "Add to cart" in a small button, so the shorter "In cart" label keeps the same width.
export const COMPACT_CART_BUTTON_PROPS: ButtonProps = { size: 'small', style: { minWidth: 90 } };
