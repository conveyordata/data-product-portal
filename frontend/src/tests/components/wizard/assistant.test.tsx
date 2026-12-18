import { act, createRef } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Assistant } from '@/components/wizard/assistant.tsx';
import { HatType } from '@/components/wizard/living-portal/hats.tsx';
import { LivingPortal, type LivingPortalHandle } from '@/components/wizard/living-portal/living-portal.tsx';
import { fireEvent, renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const originalMatchMedia = window.matchMedia;

function speakTo(message: string) {
    const ref = createRef<LivingPortalHandle>();
    renderWithProviders(<LivingPortal ref={ref} open={false} onToggle={vi.fn()} hat={HatType.None} />);
    act(() => ref.current?.speak(message));
}

describe('Assistant', () => {
    afterEach(() => {
        window.matchMedia = originalMatchMedia;
        vi.useRealTimers();
    });

    it('opens and closes the chat when the launcher is clicked', async () => {
        renderWithProviders(<Assistant />, { routerProps: {} });
        const launcher = screen.getByLabelText('Open chat');

        await userEvent.click(launcher);
        expect(await screen.findByLabelText('Your question')).toBeInTheDocument();
        expect(launcher).toHaveAttribute('aria-expanded', 'true');

        await userEvent.click(screen.getByLabelText('Close chat'));
        await waitFor(() => expect(launcher).toHaveAttribute('aria-expanded', 'false'));
    });

    it('resizes the chat by dragging its edge', async () => {
        renderWithProviders(<Assistant />, { routerProps: {} });
        await userEvent.click(screen.getByLabelText('Open chat'));
        await screen.findByLabelText('Your question');
        const panel = () => document.querySelector<HTMLElement>('.ant-drawer-content-wrapper');
        const edge = document.querySelector('.ant-drawer-resizable-dragger');
        expect(panel()?.style.width).toBe('492px');

        fireEvent.mouseDown(edge as Element, { clientX: 1000 });
        fireEvent.mouseMove(document, { clientX: 900 });
        fireEvent.mouseUp(document);

        await waitFor(() => expect(panel()?.style.width).toBe('592px'));
    });

    it('says something in character when it gets a new hat', async () => {
        window.matchMedia = ((query: string) => ({
            ...originalMatchMedia(query),
            matches: query === '(prefers-reduced-motion: reduce)',
        })) as typeof window.matchMedia;
        renderWithProviders(<Assistant />, { routerProps: {} });
        await userEvent.click(screen.getByLabelText('Open chat'));
        await userEvent.click(await screen.findByRole('button', { name: 'Settings' }));
        await userEvent.click(await screen.findByText('Pirate hat'));

        expect(await screen.findByText('Arr! The treasure be buried in the Output Ports, matey!')).toBeInTheDocument();
    });

    it('types what it speaks after the typing dots', () => {
        vi.useFakeTimers();
        speakTo('Hello there');

        expect(screen.getByLabelText('Typing')).toBeInTheDocument();
        expect(screen.queryByText('Hello there')).not.toBeInTheDocument();

        act(() => vi.advanceTimersByTime(900));
        expect(screen.queryByText('Hello there')).not.toBeInTheDocument();

        act(() => vi.advanceTimersByTime(1000));
        expect(screen.getByText('Hello there')).toBeInTheDocument();
    });

    it('shows the whole message at once when motion is reduced', () => {
        window.matchMedia = ((query: string) => ({
            ...originalMatchMedia(query),
            matches: query === '(prefers-reduced-motion: reduce)',
        })) as typeof window.matchMedia;

        speakTo('Hello there');

        expect(screen.getByText('Hello there')).toBeInTheDocument();
        expect(screen.queryByLabelText('Typing')).not.toBeInTheDocument();
    });
});
