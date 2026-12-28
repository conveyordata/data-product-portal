import { HttpResponse, http } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { DataProductMarketplaceCard } from '@/pages/marketplace/data-product-marketplace-card/data-product-marketplace-card.component.tsx';
import {
    DataProductIconKey,
    type SearchDataProductsOutputPort,
    type SearchDataProductsResponseItem,
} from '@/store/api/services/generated/dataProductsSearchApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

const read = { id: 'read', name: 'Read', description: 'Read access' };
const write = { id: 'write', name: 'Write', description: 'Write access' };
const SELECTION_MODAL_TEXT = 'Select the Output Ports you need and pick an access mode for each.';

function outputPort(id: string, access_modes = [read]): SearchDataProductsOutputPort {
    return { id, name: `Output Port ${id}`, description: `Description ${id}`, access_modes };
}

function outputPorts(count: number): SearchDataProductsOutputPort[] {
    return Array.from({ length: count }, (_, index) => outputPort(`op-${index + 1}`));
}

function dataProduct(output_ports: SearchDataProductsOutputPort[]): SearchDataProductsResponseItem {
    return {
        id: 'dp-1',
        name: 'Marketing Campaign Analysis',
        description: 'Campaign KPIs',
        tags: [],
        domain: { id: 'dom-1', name: 'Customer Insights', namespace: 'ci', description: '' },
        type: { id: 'type-1', name: 'Analytics', description: '', icon_key: DataProductIconKey.Analytics },
        lifecycle: null,
        output_ports,
        consumer_count: 2,
    };
}

function cart() {
    return JSON.parse(localStorage.getItem('CartOutputPortIds') ?? '[]');
}

function renderCard(item: SearchDataProductsResponseItem, cartOutputPortIds?: string[]) {
    renderWithProviders(<DataProductMarketplaceCard dataProduct={item} />, {
        routerProps: { initialEntries: ['/marketplace'] },
        preloadedState: cartOutputPortIds ? { cart: { DatasetIds: cartOutputPortIds } } : undefined,
    });
}

describe('DataProductMarketplaceCard', () => {
    beforeEach(() => {
        localStorage.clear();
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', () =>
                HttpResponse.json({ assessment: null, stale: false, last_failure_at: null, interrupted: false }),
            ),
        );
    });

    it('shows the recorded score and links to the scorecard', async () => {
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', () =>
                HttpResponse.json({
                    assessment: { score: 65, evaluated_at: '2026-12-15T12:00:00Z', assessment_revision: 1, checks: [] },
                    stale: true,
                    interrupted: false,
                    last_failure_at: '2026-12-16T12:00:00Z',
                }),
            ),
        );
        renderCard(dataProduct([]));

        expect((await screen.findByText('65%')).closest('a')).toHaveAttribute('href', '/studio/dp-1?tab=scorecard');
        expect(screen.getByText('Out of date')).toBeInTheDocument();
    });

    it('explains instead of offering a cart button when the Data Product has no Output Ports', async () => {
        const user = userEvent.setup();
        renderCard(dataProduct([]));

        expect(screen.getByText('0 Output Ports')).toBeInTheDocument();
        expect(screen.queryByText('Add to cart')).not.toBeInTheDocument();

        await user.hover(screen.getByLabelText('question-circle'));
        expect(await screen.findByText(/doesn't share any data yet/)).toBeInTheDocument();
    });

    it('opens the selection modal with only the Output Port when it has several access modes', async () => {
        const user = userEvent.setup();
        renderCard(dataProduct([outputPort('op-1', [read, write]), outputPort('op-2')]));

        await user.click(screen.getAllByText('Add to cart')[0]);

        expect(await screen.findByText(SELECTION_MODAL_TEXT)).toBeInTheDocument();
        expect(screen.getByLabelText('Output Port op-1')).toBeChecked();
        expect(screen.queryByLabelText('Output Port op-2')).not.toBeInTheDocument();
        expect(cart()).toEqual([]);
    });

    it('adds an Output Port without access modes to the cart', async () => {
        const user = userEvent.setup();
        renderCard(dataProduct([outputPort('op-1', [])]));

        await user.click(screen.getByText('Add to cart'));

        expect(cart()).toEqual([{ outputPortId: 'op-1' }]);
    });

    it('removes an Output Port from the cart when clicked again', async () => {
        const user = userEvent.setup();
        renderCard(dataProduct([outputPort('op-1')]));

        await user.click(screen.getByText('Add to cart'));
        await user.click(screen.getByText('In cart'));

        expect(cart()).toEqual([]);
    });

    it('adds only the Output Port whose button is clicked', async () => {
        const user = userEvent.setup();
        renderCard(dataProduct(outputPorts(2)));

        await user.click(screen.getAllByText('Add to cart')[1]);

        expect(cart()).toEqual([{ outputPortId: 'op-2', accessModeId: 'read' }]);
    });

    it('lists all Output Ports when there are three', () => {
        renderCard(dataProduct(outputPorts(3)));

        expect(screen.getByText('Output Port op-3')).toBeInTheDocument();
        expect(screen.queryByText(/more$/)).not.toBeInTheDocument();
    });

    it('lists two Output Ports and a count of the rest when there are more than three', () => {
        renderCard(dataProduct(outputPorts(4)));

        expect(screen.getByText('Output Port op-2')).toBeInTheDocument();
        expect(screen.queryByText('Output Port op-3')).not.toBeInTheDocument();
        expect(screen.getByText('+2 more')).toBeInTheDocument();
    });

    it('links each Output Port to its marketplace page', () => {
        renderCard(dataProduct([outputPort('op-1')]));

        expect(screen.getByText('Output Port op-1').closest('a')).toHaveAttribute(
            'href',
            '/marketplace/dp-1/datasets/op-1?tab=about',
        );
    });

    it('opens the selection modal with only the hidden Output Ports from their cart button', async () => {
        const user = userEvent.setup();
        renderCard(dataProduct(outputPorts(4)));

        await user.click(screen.getAllByText('Add to cart')[2]);

        expect(await screen.findByText(SELECTION_MODAL_TEXT)).toBeInTheDocument();
        expect(screen.getByLabelText('Output Port op-3')).toBeInTheDocument();
        expect(screen.getByLabelText('Output Port op-4')).toBeInTheDocument();
        expect(screen.queryByLabelText('Output Port op-1')).not.toBeInTheDocument();
        expect(cart()).toEqual([]);
    });

    it('shows how many hidden Output Ports are in the cart', () => {
        renderCard(dataProduct(outputPorts(4)), ['op-1', 'op-3']);

        expect(screen.getByText('In cart')).toBeInTheDocument();
        expect(screen.getByText('1 in cart')).toBeInTheDocument();
    });

    it('shows the Output Port preview when hovering its name', async () => {
        const user = userEvent.setup();
        renderCard(dataProduct([outputPort('op-1')]));

        await user.hover(screen.getByText('Output Port op-1'));

        expect(await screen.findByText('Description op-1')).toBeInTheDocument();
    });

    it('keeps the chosen access mode when the selection is opened again', async () => {
        const user = userEvent.setup();
        renderCard(
            dataProduct([
                outputPort('op-1'),
                outputPort('op-2'),
                outputPort('op-3', [read, write]),
                outputPort('op-4'),
            ]),
        );

        await user.click(screen.getAllByText('Add to cart')[2]);
        await user.click(screen.getByLabelText('Output Port op-3'));
        await user.click(screen.getByLabelText('Access mode for Output Port op-3'));
        await user.click(await screen.findByText('Write'));
        await user.click(screen.getByText('Add 1 to cart'));

        await user.click(screen.getByText('1 in cart'));
        await user.click(await screen.findByText('Update cart'));

        expect(cart()).toEqual([{ outputPortId: 'op-3', accessModeId: 'write' }]);
    });
});
