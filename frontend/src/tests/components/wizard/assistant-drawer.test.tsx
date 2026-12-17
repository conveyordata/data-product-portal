import { HttpResponse, http } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { AssistantDrawer } from '@/components/wizard/assistant-drawer.tsx';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const ENDPOINT = '*/api/v2/assistant';
const STREAM = `${ENDPOINT}/stream`;

function sse(...events: [string, unknown][]) {
    return new HttpResponse(
        events.map(([event, data]) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`).join(''),
        {
            headers: { 'Content-Type': 'text/event-stream' },
        },
    );
}

function mockStatus(status: {
    configured: boolean;
    recipient: string | null;
    consent_given: boolean;
    models?: string[];
}) {
    server.use(http.get(ENDPOINT, () => HttpResponse.json(status)));
}

const ready = { configured: true, recipient: 'some-model (model.example)', consent_given: true };

async function askQuestion(question: string) {
    await waitFor(() => expect(screen.getByLabelText('Your question')).toBeEnabled());
    await userEvent.type(screen.getByLabelText('Your question'), `${question}{Enter}`);
}

function renderDrawer() {
    renderWithProviders(<AssistantDrawer title="Ask the witch" open onClose={vi.fn()} />, {
        routerProps: { initialEntries: ['/studio?tab=explorations'] },
    });
}

describe('AssistantDrawer', () => {
    it('sends the conversation and current page, and links to Portal and docs pages', async () => {
        const requests: unknown[] = [];
        mockStatus(ready);
        server.use(
            http.post(STREAM, async ({ request }) => {
                requests.push(await request.json());
                return sse([
                    'answer',
                    {
                        id: 'question-1',
                        answer: 'You have one Exploration.',
                        links: [
                            { title: 'My Explorations', url: '/studio?tab=explorations' },
                            { title: 'Explorations docs', url: 'https://docs.example/explorations' },
                        ],
                    },
                ]);
            }),
        );
        renderDrawer();

        await askQuestion('What do I have?');

        expect(await screen.findByText('You have one Exploration.')).toBeInTheDocument();
        expect(screen.getByText('My Explorations')).toHaveAttribute('href', '/studio?tab=explorations');
        expect(screen.getByText('Explorations docs')).toHaveAttribute('target', '_blank');

        await askQuestion('And?');

        await waitFor(() => expect(requests).toHaveLength(2));
        expect(requests[1]).toEqual({
            messages: [
                { role: 'user', content: 'What do I have?' },
                { role: 'assistant', content: 'You have one Exploration.' },
                { role: 'user', content: 'And?' },
            ],
            page: '/studio?tab=explorations',
        });
    });

    it('asks the model the user picked', async () => {
        const requests: { model?: string }[] = [];
        mockStatus({ ...ready, models: ['haiku', 'sonnet'] });
        server.use(
            http.post(STREAM, async ({ request }) => {
                requests.push((await request.json()) as { model?: string });
                return sse(['answer', { id: 'question-1', answer: 'Hi.', links: [] }]);
            }),
        );
        renderDrawer();

        await userEvent.click(await screen.findByLabelText('AI model'));
        await userEvent.click(await screen.findByTitle('sonnet'));
        await askQuestion('Hello');

        await waitFor(() => expect(requests).toHaveLength(1));
        expect(requests[0].model).toBe('sonnet');
    });

    it('makes the pages an answer mentions clickable', async () => {
        mockStatus(ready);
        server.use(
            http.post(STREAM, () =>
                sse([
                    'answer',
                    { id: 'question-1', answer: 'Go to the [Marketplace](/marketplace) first.', links: [] },
                ]),
            ),
        );
        renderDrawer();

        await askQuestion('Where do I find data?');

        expect(await screen.findByRole('link', { name: 'Marketplace' })).toHaveAttribute('href', '/marketplace');
    });

    it('shows the steps behind an answer when the user opens them', async () => {
        mockStatus(ready);
        server.use(
            http.post(STREAM, () =>
                sse(
                    ['step', { index: 0, title: 'Checked who you are', detail: '' }],
                    [
                        'answer',
                        {
                            id: 'question-1',
                            answer: 'You own Mine.',
                            links: [],
                            steps: [{ title: 'Checked who you are', detail: '' }],
                        },
                    ],
                ),
            ),
        );
        renderDrawer();

        await askQuestion('What do I have?');
        await userEvent.click(await screen.findByText('Steps (1)'));

        expect(await screen.findByText('Checked who you are')).toBeInTheDocument();
    });

    it('gives the question back when the assistant fails', async () => {
        mockStatus(ready);
        server.use(http.post(STREAM, () => sse(['error', { status: 504, detail: 'Too slow' }])));
        renderDrawer();

        await askQuestion('What do I have?');

        await waitFor(() => expect(screen.getByLabelText('Your question')).toHaveValue('What do I have?'));
        expect(screen.getByText('What would you like to do today?')).toBeInTheDocument();
    });

    it('prints an error when the portal has no AI model set up', async () => {
        mockStatus({ configured: false, recipient: null, consent_given: false });
        renderDrawer();

        expect(await screen.findByText('The assistant is not set up on this portal')).toBeInTheDocument();
        expect(screen.getByLabelText('Your question')).toBeDisabled();
        expect(screen.queryByText('I agree')).not.toBeInTheDocument();
    });

    it('prints an error when its status cannot be loaded', async () => {
        server.use(http.get(ENDPOINT, () => HttpResponse.json({ detail: 'Down' }, { status: 500 })));
        renderDrawer();

        expect(await screen.findByText('The assistant is not available, try again later')).toBeInTheDocument();
        expect(screen.getByLabelText('Your question')).toBeDisabled();
    });

    it('takes no questions until the user agrees to the privacy notice', async () => {
        let consent: unknown;
        mockStatus({ ...ready, consent_given: false });
        server.use(
            http.post(`${ENDPOINT}/consent`, async ({ request }) => {
                consent = await request.json();
                mockStatus(ready);
                return HttpResponse.json(null);
            }),
        );
        renderDrawer();

        expect(await screen.findByText(/some-model \(model\.example\)/)).toBeInTheDocument();
        expect(screen.getByLabelText('Your question')).toBeDisabled();
        expect(screen.queryByText('What would you like to do today?')).not.toBeInTheDocument();

        await userEvent.click(screen.getByText('I agree'));

        expect(await screen.findByText('What would you like to do today?')).toBeInTheDocument();
        expect(screen.getByLabelText('Your question')).toBeEnabled();
        expect(consent).toEqual({ recipient: 'some-model (model.example)' });
    });

    it('rates an answer', async () => {
        let rating: unknown;
        mockStatus(ready);
        server.use(
            http.post(STREAM, () => sse(['answer', { id: 'question-1', answer: 'Two.', links: [] }])),
            http.put(`${ENDPOINT}/questions/question-1/rating`, async ({ request }) => {
                rating = await request.json();
                return HttpResponse.json(null);
            }),
        );
        renderDrawer();

        await askQuestion('How many?');
        await userEvent.click(await screen.findByText('No'));

        expect(await screen.findByText('Thanks for your feedback')).toBeInTheDocument();
        expect(rating).toEqual({ helpful: false });
    });
});
