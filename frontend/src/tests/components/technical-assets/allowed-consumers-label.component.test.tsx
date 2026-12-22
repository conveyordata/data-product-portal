import { describe, expect, it } from 'vitest';
import { AllowedConsumersLabel } from '@/components/technical-assets/allowed-consumers-label/allowed-consumers-label.component.tsx';
import { AllowedConsumers } from '@/store/api/services/generated/pluginsApi.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

describe('AllowedConsumersLabel', () => {
    it.each([
        [AllowedConsumers.None, 'Allowed Consumers: None', []],
        [
            AllowedConsumers.DataProductsAndExplorations,
            'Allowed Consumers: Data Products and Explorations',
            ['Data Products', 'Explorations'],
        ],
        [AllowedConsumers.Identities, 'Allowed Consumers: Users and groups', ['Users and groups']],
    ])('lists who may consume for %s', async (allowedConsumers, label, allowed) => {
        const user = userEvent.setup();
        renderWithProviders(<AllowedConsumersLabel allowedConsumers={allowedConsumers} />);

        await user.hover(screen.getByText(label));

        for (const name of ['Data Products', 'Explorations', 'Users and groups']) {
            const row = (await screen.findByText(name)).closest('.ant-space');
            const icon = allowed.includes(name) ? 'check' : 'close';
            expect(row?.querySelector(`[aria-label="${icon}"]`)).toBeInTheDocument();
        }
    });

    it('lists who may consume when focused with the keyboard', async () => {
        const user = userEvent.setup();
        renderWithProviders(<AllowedConsumersLabel allowedConsumers={AllowedConsumers.Identities} />);

        await user.tab();

        expect(await screen.findByText('Explorations')).toBeInTheDocument();
    });

    it('shows nothing when all consumers are allowed', () => {
        const { container } = renderWithProviders(<AllowedConsumersLabel allowedConsumers={AllowedConsumers.All} />);

        expect(container).toBeEmptyDOMElement();
    });

    it('shows all as a field', () => {
        renderWithProviders(<AllowedConsumersLabel allowedConsumers={AllowedConsumers.All} asField />);

        expect(screen.getByText('Allowed Consumers')).toBeInTheDocument();
        expect(screen.getByText('All')).toBeInTheDocument();
    });
});
