import { beforeEach, describe, expect, it } from 'vitest';
import { OutputPortsCartButton } from '@/components/cart/output-ports-cart-button.component.tsx';
import type { AccessMode } from '@/store/api/services/generated/dataProductsSearchApi.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

const read: AccessMode = { id: 'read', name: 'Read', description: '' };
const write: AccessMode = { id: 'write', name: 'Write', description: '' };

function cart() {
    return JSON.parse(localStorage.getItem('CartOutputPortIds') ?? '[]');
}

function renderButton(accessModes: AccessMode[], cartOutputPortIds?: string[]) {
    renderWithProviders(
        <OutputPortsCartButton
            outputPorts={[
                {
                    id: 'op-1',
                    name: 'Campaign Performance Summary',
                    description: 'Daily KPIs per campaign',
                    access_modes: accessModes,
                },
            ]}
            dataProductName="Marketing Campaign Analysis"
        />,
        { preloadedState: cartOutputPortIds ? { cart: { DatasetIds: cartOutputPortIds } } : undefined },
    );
}

describe('OutputPortsCartButton with one Output Port', () => {
    beforeEach(() => localStorage.clear());

    it('adds the Output Port with its only access mode', async () => {
        const user = userEvent.setup();
        renderButton([read]);

        await user.click(screen.getByText('Add to cart'));

        expect(cart()).toEqual([{ outputPortId: 'op-1', accessModeId: 'read' }]);
        expect(screen.getByText('In cart')).toBeInTheDocument();
    });

    it('removes the Output Port when it is in the cart', async () => {
        const user = userEvent.setup();
        renderButton([read], ['op-1']);

        await user.click(screen.getByText('In cart'));

        expect(cart()).toEqual([]);
        expect(screen.getByText('Add to cart')).toBeInTheDocument();
    });

    it('asks for the access mode when the Output Port has several', async () => {
        const user = userEvent.setup();
        renderButton([read, write]);

        await user.click(screen.getByText('Add to cart'));
        await user.click(await screen.findByLabelText('Access mode for Campaign Performance Summary'));
        await user.click(await screen.findByText('Write'));
        await user.click(screen.getByText('Add 1 to cart'));

        expect(cart()).toEqual([{ outputPortId: 'op-1', accessModeId: 'write' }]);
    });
});
