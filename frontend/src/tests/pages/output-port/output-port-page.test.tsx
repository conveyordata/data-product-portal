import { HttpResponse, http } from 'msw';
import { Link, Route, Routes } from 'react-router';
import { describe, expect, it } from 'vitest';
import { OutputPort } from '@/pages/output-port/output-port.page.tsx';
import { allowAllAuth } from '@/tests/mocks/auth.ts';
import { mockDataProductDetailCalls } from '@/tests/mocks/dataProducts.ts';
import { mockGetOutputPorts, mockOutputPorts } from '@/tests/mocks/outputPorts.ts';
import { server } from '@/tests/mocks/server.ts';
import { mockUsers } from '@/tests/mocks/users.ts';
import { fireEvent, renderWithProviders, screen, waitFor } from '@/tests/test-utils.tsx';

const outputPorts = ['op-1', 'op-2'].map((id) => ({
    ...mockOutputPorts[0],
    id,
    name: `Output Port ${id}`,
    about: '',
    rolled_up_tags: [],
    access_modes: [
        { id: 'read', name: 'Read', description: '' },
        { id: 'write', name: 'Write', description: '' },
    ],
}));

function renderOutputPortPage(requestable = outputPorts) {
    allowAllAuth();
    mockDataProductDetailCalls();
    mockGetOutputPorts(requestable);
    server.use(
        http.get('*/api/v2/data_products/dp-1/output_ports/:id', ({ params }) =>
            HttpResponse.json(outputPorts.find(({ id }) => id === params.id)),
        ),
    );
    renderWithProviders(
        <>
            <Link to="/marketplace/dp-1/op-2">Next</Link>
            <Routes>
                <Route path="/marketplace/:dataProductId/:datasetId" element={<OutputPort />} />
            </Routes>
        </>,
        { routerProps: { initialEntries: ['/marketplace/dp-1/op-1'] }, currentUser: mockUsers[0] },
    );
}

async function enabledCartButton() {
    await waitFor(() => expect(screen.getByText('Add to cart').closest('button')).toBeEnabled());
    return screen.getByText('Add to cart');
}

describe('OutputPort Page', () => {
    it('closes the selection dialog when going to another Output Port', async () => {
        renderOutputPortPage();
        fireEvent.click(await enabledCartButton());
        await screen.findByLabelText('Output Port op-1');

        fireEvent.click(screen.getByText('Next'));
        await screen.findAllByText('Output Port op-2');
        await enabledCartButton();

        expect(screen.queryByLabelText('Output Port op-1')).not.toBeInTheDocument();
        expect(screen.queryByLabelText('Output Port op-2')).not.toBeInTheDocument();
    });

    it('disables Add to cart when the user cannot request the Output Port', async () => {
        renderOutputPortPage([]);
        await screen.findAllByText('Output Port op-1');

        await waitFor(() => expect(screen.getByText('Add to cart').closest('button')).toBeDisabled());
    });
});
