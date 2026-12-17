import { useState } from 'react';
import { useSelector } from 'react-redux';
import { Route, Routes } from 'react-router';
import { describe, expect, it } from 'vitest';
import { ActionCard } from '@/components/wizard/action-card.tsx';
import { useAssistantAction, useAssistantModal } from '@/components/wizard/use-assistant-action.ts';
import { type AssistantAction, Kind } from '@/store/api/services/generated/assistantApi.ts';
import { selectCartOutputPorts } from '@/store/features/cart/cart-slice.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

function renderCard(action: AssistantAction, page: React.ReactNode) {
    return renderWithProviders(
        <Routes>
            <Route path="/" element={<ActionCard action={action} />} />
            <Route path={action.path.split('?')[0]} element={page} />
        </Routes>,
        { routerProps: { initialEntries: ['/'] } },
    );
}

function NewDataProductPage() {
    const [action] = useAssistantAction(Kind.CreateDataProduct);
    return <p>Name: {action?.prefill?.name ?? 'empty'}</p>;
}

function CartPage() {
    const cart = useSelector(selectCartOutputPorts);
    return <p>In cart: {cart.map(({ outputPortId }) => outputPortId).join(',')}</p>;
}

function AnnouncementsTab() {
    const [opened, setOpened] = useState(0);
    const action = useAssistantModal(Kind.PostAnnouncement, () => setOpened((count) => count + 1));
    const [still] = useAssistantAction(Kind.PostAnnouncement);
    return (
        <p>
            Opened {opened} with {action?.prefill?.message}, still in state: {String(Boolean(still))}
        </p>
    );
}

describe('ActionCard', () => {
    it('opens the form with only what the assistant filled in', async () => {
        renderCard(
            {
                kind: Kind.CreateDataProduct,
                title: 'Create a Data Product',
                path: '/studio/new',
                prefill: { name: 'Churn' },
            },
            <NewDataProductPage />,
        );

        expect(screen.getByText('Churn')).toBeInTheDocument();
        await userEvent.click(screen.getByRole('button', { name: 'Open the form' }));

        expect(await screen.findByText('Name: Churn')).toBeInTheDocument();
    });

    it('puts the Output Port in the cart and opens it', async () => {
        renderCard(
            {
                kind: Kind.RequestAccess,
                title: 'Request access to Sales',
                path: '/marketplace/cart',
                output_port_id: 'port-1',
            },
            <CartPage />,
        );

        await userEvent.click(screen.getByRole('button', { name: 'Open the cart' }));

        expect(await screen.findByText('In cart: port-1')).toBeInTheDocument();
    });

    it('opens a modal once and clears the navigation state', async () => {
        renderCard(
            {
                kind: Kind.PostAnnouncement,
                title: 'Post an announcement on Sales',
                path: '/studio/product/output-port/port-1',
                prefill: { message: 'Down today' },
            },
            <AnnouncementsTab />,
        );

        await userEvent.click(screen.getByRole('button', { name: 'Open the form' }));

        expect(await screen.findByText('Opened 1 with Down today, still in state: false')).toBeInTheDocument();
    });
});
