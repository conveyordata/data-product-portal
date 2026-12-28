import { beforeEach, describe, expect, it } from 'vitest';
import { DataProductCartButton } from '@/components/cart/data-product-cart-button.component.tsx';
import {
    type OutputPort,
    OutputPortAccessFunction,
    OutputPortStatus,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { mockDataProductOutputPorts } from '@/tests/mocks/dataProductOutputPorts.ts';
import { mockGetOutputPorts, mockOutputPorts } from '@/tests/mocks/outputPorts.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

function outputPort(id: string, name: string): OutputPort {
    return {
        id,
        name,
        namespace: id,
        description: `${name} description`,
        status: OutputPortStatus.Active,
        access_type: { id: 'restricted', name: 'Restricted', access_function: OutputPortAccessFunction.Restricted },
        data_product_id: 'dp-1',
        tags: [],
        access_modes: [],
    };
}

function mockRequestable(...ids: string[]) {
    mockGetOutputPorts(ids.map((id) => ({ ...mockOutputPorts[0], id })));
}

function cart() {
    return JSON.parse(localStorage.getItem('CartOutputPortIds') ?? '[]');
}

function renderButton(cartOutputPortIds?: string[]) {
    renderWithProviders(<DataProductCartButton dataProductId="dp-1" dataProductName="Marketing Campaign Analysis" />, {
        preloadedState: cartOutputPortIds ? { cart: { DatasetIds: cartOutputPortIds } } : undefined,
    });
}

async function cartButton(label: string) {
    const button = (await screen.findByText(label)).closest('button');
    await waitFor(() => expect(button).toBeEnabled());
    return button as HTMLButtonElement;
}

describe('DataProductCartButton', () => {
    beforeEach(() => {
        localStorage.clear();
        mockRequestable('op-1', 'op-2');
    });

    it('adds the Output Ports chosen in the selection dialog', async () => {
        mockDataProductOutputPorts('dp-1', [
            outputPort('op-1', 'Campaign Performance Summary'),
            outputPort('op-2', 'Ad Spend vs ROI'),
        ]);
        const user = userEvent.setup();
        renderButton();

        await user.click(await cartButton('Add to cart'));
        await user.click(await screen.findByLabelText('Ad Spend vs ROI'));
        await user.click(screen.getByText('Add 1 to cart'));

        expect(cart()).toEqual([{ outputPortId: 'op-2' }]);
        expect(await screen.findByText('1 in cart')).toBeInTheDocument();
    });

    it('adds its only Output Port without the selection dialog', async () => {
        mockDataProductOutputPorts('dp-1', [outputPort('op-1', 'Campaign Performance Summary')]);
        const user = userEvent.setup();
        renderButton();

        await user.click(await cartButton('Add to cart'));

        expect(cart()).toEqual([{ outputPortId: 'op-1' }]);
        expect(screen.getByText('In cart')).toBeInTheDocument();
        expect(screen.queryByText('Add 1 to cart')).not.toBeInTheDocument();
    });

    it('shows how many of its Output Ports are in the cart', async () => {
        mockDataProductOutputPorts('dp-1', [
            outputPort('op-1', 'Campaign Performance Summary'),
            outputPort('op-2', 'Ad Spend vs ROI'),
        ]);
        renderButton(['op-1', 'op-2', 'op-other']);

        expect(await cartButton('2 in cart')).toBeInTheDocument();
    });

    it('leaves out Output Ports the user cannot request', async () => {
        mockRequestable('op-1');
        mockDataProductOutputPorts('dp-1', [
            outputPort('op-1', 'Campaign Performance Summary'),
            outputPort('op-2', 'Ad Spend vs ROI'),
        ]);
        const user = userEvent.setup();
        renderButton();

        await user.click(await cartButton('Add to cart'));

        expect(cart()).toEqual([{ outputPortId: 'op-1' }]);
    });

    it('explains why it is disabled when the user cannot request any of the Output Ports', async () => {
        mockRequestable();
        mockDataProductOutputPorts('dp-1', [outputPort('op-1', 'Campaign Performance Summary')]);
        const user = userEvent.setup({ pointerEventsCheck: 0 });
        renderButton();

        await waitFor(async () => {
            await user.hover(screen.getByText('Add to cart'));
            expect(
                await screen.findByText(
                    "You can't request access to Invite only Output Ports. Ask the owner to add your Data Product.",
                ),
            ).toBeInTheDocument();
        });
        expect(screen.getByText('Add to cart').closest('button')).toBeDisabled();
    });

    it('is disabled when the Data Product has no Output Ports', async () => {
        mockDataProductOutputPorts('dp-1', []);
        const user = userEvent.setup({ pointerEventsCheck: 0 });
        renderButton();

        const button = screen.getByText('Add to cart').closest('button');
        expect(button).toBeDisabled();
        await waitFor(async () => {
            await user.hover(screen.getByText('Add to cart'));
            expect(await screen.findByText("This Data Product doesn't share any data yet.")).toBeInTheDocument();
        });
    });
});
