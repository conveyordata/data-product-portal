import { beforeEach, describe, expect, it } from 'vitest';
import { Assistant } from '@/components/wizard/assistant.tsx';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

const renderAssistant = () => renderWithProviders(<Assistant />, { routerProps: {} });

describe('Assistant', () => {
    beforeEach(() => localStorage.clear());

    it('shows the witch by default and opens the chat when clicked', async () => {
        renderAssistant();

        await userEvent.click(await screen.findByLabelText('Ask the witch'));

        expect(await screen.findByLabelText('Your question')).toBeInTheDocument();
    });

    it('shows the switch button only while the mouse is over it', async () => {
        renderAssistant();
        const button = screen.getByText('Switch to wizard');
        expect(button).not.toBeVisible();

        await userEvent.hover(button);
        expect(button).toBeVisible();

        await userEvent.unhover(button);
        expect(button).not.toBeVisible();
    });

    it('switches to the wizard and remembers it', async () => {
        const { unmount } = renderAssistant();

        await userEvent.click(await screen.findByText('Switch to wizard'));
        expect(await screen.findByLabelText('Ask the wizard')).toBeInTheDocument();

        unmount();
        renderAssistant();
        expect(await screen.findByLabelText('Ask the wizard')).toBeInTheDocument();
        expect(screen.getByText('Switch to witch')).toBeInTheDocument();
    });
});
