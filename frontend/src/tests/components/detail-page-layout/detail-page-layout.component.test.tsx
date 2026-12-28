import type { ReactNode } from 'react';
import { Route, Routes } from 'react-router';
import { describe, expect, it } from 'vitest';
import { DetailPageLayout } from '@/components/detail-page-layout/detail-page-layout.component.tsx';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils';

function renderLayout(props: { editPath?: string; actions?: ReactNode; sidebar?: ReactNode }) {
    return renderWithProviders(
        <Routes>
            <Route
                path="/entity"
                element={
                    <DetailPageLayout icon={null} title="Entity name" {...props}>
                        Page content
                    </DetailPageLayout>
                }
            />
            <Route path="/entity/edit" element="Edit page" />
        </Routes>,
        { routerProps: { initialEntries: ['/entity'] } },
    );
}

describe('DetailPageLayout', () => {
    it('renders the title and content', () => {
        renderLayout({});

        expect(screen.getByText('Entity name')).toBeInTheDocument();
        expect(screen.getByText('Page content')).toBeInTheDocument();
    });

    it('renders the actions in the header', () => {
        renderLayout({ actions: <button type="button">Add to cart</button> });

        expect(screen.getByText('Add to cart')).toBeInTheDocument();
    });

    it('hides the edit button without an edit path', () => {
        renderLayout({});

        expect(screen.queryByLabelText('edit')).not.toBeInTheDocument();
    });

    it('navigates to the edit path', async () => {
        renderLayout({ editPath: '/entity/edit' });

        await userEvent.click(screen.getByText('Edit'));

        expect(await screen.findByText('Edit page')).toBeInTheDocument();
    });

    it('collapses and expands the sidebar', async () => {
        renderLayout({ sidebar: 'Sidebar content' });

        await userEvent.click(screen.getByLabelText('menu-unfold'));
        expect(screen.queryByText('Sidebar content')).not.toBeInTheDocument();

        await userEvent.click(screen.getByLabelText('menu-fold'));
        expect(screen.getByText('Sidebar content')).toBeInTheDocument();
    });

    it('has no sidebar toggle without a sidebar', () => {
        renderLayout({});

        expect(screen.queryByLabelText('menu-unfold')).not.toBeInTheDocument();
    });
});
