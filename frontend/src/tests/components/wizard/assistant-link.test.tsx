import { describe, expect, it } from 'vitest';
import { AnswerText } from '@/components/wizard/assistant-link.tsx';
import { renderWithProviders } from '@/tests/test-utils.tsx';

describe('AnswerText', () => {
    it('links only web and portal addresses', () => {
        const { container } = renderWithProviders(
            <AnswerText text="See [Docs](https://docs.example/a), [Studio](/studio) and [evil](javascript:void) [far](/\\evil.com)." />,
            { routerProps: {} },
        );

        expect(container).toHaveTextContent('See Docs, Studio and evil far.');
        expect([...container.querySelectorAll('a')].map((a) => a.getAttribute('href'))).toEqual([
            'https://docs.example/a',
            '/studio',
        ]);
    });
});
