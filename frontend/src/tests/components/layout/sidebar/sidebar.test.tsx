import { createMemoryRouter, RouterProvider } from 'react-router';
import { describe, expect, it } from 'vitest';
import { Sidebar } from '@/components/layout/sidebar/sidebar.component.tsx';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';

describe('Sidebar', () => {
    it('renders the portal icon with the black icon style', async () => {
        const router = createMemoryRouter([{ path: '*', element: <Sidebar /> }]);
        renderWithProviders(<RouterProvider router={router} />);

        await screen.findByText('Home');
        const icon = document.querySelector('.anticon:not([aria-label])') as HTMLElement;
        expect(icon.className).toMatch(/blackIcon/);
    });
});
