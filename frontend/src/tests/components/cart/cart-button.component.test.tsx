import { ConfigProvider } from 'antd';
import { Link } from 'react-router';
import { beforeEach, describe, expect, it } from 'vitest';
import { CartButton } from '@/components/cart/cart-button.component.tsx';
import { useAppDispatch } from '@/store';
import { addOutputPortToCart, removeOutputPortFromCart } from '@/store/features/cart/cart-slice.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const ADDED_TITLE = 'Added to your cart';

function CartControls() {
    const dispatch = useAppDispatch();
    return (
        <>
            <button type="button" onClick={() => dispatch(addOutputPortToCart({ outputPortId: 'op-2' }))}>
                Add
            </button>
            <button type="button" onClick={() => dispatch(removeOutputPortFromCart({ outputPortId: 'op-1' }))}>
                Remove
            </button>
            <Link to="/studio">Leave</Link>
        </>
    );
}

function renderCartButton(path: string, cart = ['op-1']) {
    renderWithProviders(
        <ConfigProvider theme={{ token: { motion: false } }}>
            <CartButton />
            <CartControls />
        </ConfigProvider>,
        {
            routerProps: { initialEntries: [path] },
            preloadedState: { cart: { DatasetIds: cart } },
        },
    );
}

describe('CartButton', () => {
    beforeEach(() => localStorage.clear());

    it('confirms an Output Port added on a detail page', async () => {
        const user = userEvent.setup();
        renderCartButton('/marketplace/dp-1/datasets/op-2');

        await user.click(screen.getByText('Add'));

        expect(await screen.findByText(ADDED_TITLE)).toBeInTheDocument();
        expect(screen.getByText('You now have 2 Output Ports in your cart.')).toBeInTheDocument();
        expect(screen.getByText('Continue to checkout').closest('a')).toHaveAttribute('href', '/marketplace/cart');
    });

    it('confirms an Output Port added on the Marketplace', async () => {
        const user = userEvent.setup();
        renderCartButton('/marketplace');

        await user.click(screen.getByText('Add'));

        expect(await screen.findByText(ADDED_TITLE)).toBeInTheDocument();
    });

    it('closes when the user goes to another page', async () => {
        const user = userEvent.setup();
        renderCartButton('/marketplace');

        await user.click(screen.getByText('Add'));
        await screen.findByText(ADDED_TITLE);
        await user.click(screen.getByText('Leave'));

        await waitFor(() => expect(screen.queryByText(ADDED_TITLE)).not.toBeInTheDocument());
    });

    it('stays closed when an Output Port is removed', async () => {
        const user = userEvent.setup();
        renderCartButton('/studio/dp-1');

        await user.click(screen.getByText('Remove'));

        expect(screen.queryByText(ADDED_TITLE)).not.toBeInTheDocument();
    });

    it('keeps the confirmation when the cart is hovered', async () => {
        const user = userEvent.setup();
        renderCartButton('/studio/dp-1');

        await user.click(screen.getByText('Add'));
        await screen.findByText(ADDED_TITLE);
        await user.hover(screen.getByLabelText('shopping-cart'));

        expect(screen.getByText(ADDED_TITLE)).toBeInTheDocument();
        expect(screen.queryByText('Your cart')).not.toBeInTheDocument();
    });

    it('keeps the confirmation when the mouse leaves it', async () => {
        const user = userEvent.setup();
        renderCartButton('/studio/dp-1');

        await user.click(screen.getByText('Add'));
        await user.hover(await screen.findByText(ADDED_TITLE));
        await user.unhover(screen.getByText(ADDED_TITLE));
        await new Promise((resolve) => setTimeout(resolve, 300));

        expect(screen.getByText(ADDED_TITLE)).toBeInTheDocument();
    });

    it('shows the cart on hover', async () => {
        const user = userEvent.setup();
        renderCartButton('/studio/dp-1', ['op-1', 'op-2']);

        await user.hover(screen.getByLabelText('shopping-cart'));

        expect(await screen.findByText('Your cart')).toBeInTheDocument();
        expect(screen.getByText('You have 2 Output Ports in your cart.')).toBeInTheDocument();
        expect(screen.getByText('Continue to checkout').closest('a')).toHaveAttribute('href', '/marketplace/cart');
    });

    it('closes after continuing to checkout from the hovered cart', async () => {
        const user = userEvent.setup();
        renderCartButton('/studio/dp-1');

        await user.hover(screen.getByLabelText('shopping-cart'));
        await user.hover(await screen.findByText('Continue to checkout'));
        await new Promise((resolve) => setTimeout(resolve, 300));
        await user.click(screen.getByText('Continue to checkout'));

        await waitFor(() => expect(screen.queryByText('Your cart')).not.toBeInTheDocument());
    });

    it('points to the Marketplace on hover when the cart is empty', async () => {
        const user = userEvent.setup();
        renderCartButton('/studio/dp-1', []);

        await user.hover(screen.getByLabelText('shopping-cart'));

        expect(await screen.findByText('Your cart is empty')).toBeInTheDocument();
        expect(screen.getByText('Browse Marketplace').closest('a')).toHaveAttribute('href', '/marketplace');
    });

    it('closes on a click outside it', async () => {
        const user = userEvent.setup();
        renderCartButton('/studio/dp-1');

        await user.click(screen.getByText('Add'));
        await screen.findByText(ADDED_TITLE);
        await user.click(document.body);

        await waitFor(() => expect(screen.queryByText(ADDED_TITLE)).not.toBeInTheDocument());
    });
});
