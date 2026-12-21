import { describe, expect, it } from 'vitest';
import { AllowedConsumersLabel } from '@/components/technical-assets/allowed-consumers-label/allowed-consumers-label.component.tsx';
import { AllowedConsumers } from '@/store/api/services/generated/pluginsApi.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

describe('AllowedConsumersLabel', () => {
    it.each([
        [AllowedConsumers.DataProductsAndExplorations, 'Not allowsConsumers with Users and groups'],
        [AllowedConsumers.Identities, 'Not allowsConsumers with Data Products and Explorations'],
    ])('explains who may not consume for %s', async (allowedConsumers, explanation) => {
        const user = userEvent.setup();
        renderWithProviders(<AllowedConsumersLabel allowedConsumers={allowedConsumers} />);

        await user.hover(screen.getByText('Not allowsConsumers with:'));

        expect(await screen.findByText(explanation)).toBeInTheDocument();
    });

    it('says not allowsConsumers for none', () => {
        renderWithProviders(<AllowedConsumersLabel allowedConsumers={AllowedConsumers.None} />);

        expect(screen.getByText('No consumers allowed')).toBeInTheDocument();
    });

    it('shows nothing when all consumers are allowed', () => {
        const { container } = renderWithProviders(<AllowedConsumersLabel allowedConsumers={AllowedConsumers.All} />);

        expect(container).toBeEmptyDOMElement();
    });
});
