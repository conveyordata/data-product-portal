import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { ScorecardHistory } from '@/pages/data-product/components/data-product-tabs/scorecard/scorecard-history.tsx';
import type { GovernanceHistoryResponse } from '@/store/api/services/generated/dataProductsApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const passing = (key: string) => ({ key, redacted: false, earned_fraction: 1 });
const failing = (key: string) => ({ key, redacted: false, earned_fraction: 0 });

const history = {
    assessments: [
        {
            evaluated_at: '2026-12-15T04:00:00Z',
            score: 100,
            assessment_revision: 2,
            checks: [passing('description'), passing('about'), passing('published_output_port')],
        },
        {
            evaluated_at: '2026-12-01T04:00:00Z',
            score: 66.7,
            assessment_revision: 2,
            checks: [passing('description'), failing('about'), passing('published_output_port')],
        },
        {
            evaluated_at: '2026-11-20T04:00:00Z',
            score: 100,
            assessment_revision: 1,
            checks: [passing('description'), passing('published_output_port'), passing('reported_quality')],
        },
        {
            evaluated_at: '2026-10-10T04:00:00Z',
            score: 66.7,
            assessment_revision: 1,
            checks: [passing('description'), passing('published_output_port'), failing('reported_quality')],
        },
    ],
} satisfies GovernanceHistoryResponse;

function renderHistory(response: GovernanceHistoryResponse, onRequest?: (url: URL) => void) {
    server.use(
        http.get('*/api/v2/data_products/:id/computational_governance/history', ({ request }) => {
            onRequest?.(new URL(request.url));
            return HttpResponse.json(response);
        }),
    );
    return renderWithProviders(<ScorecardHistory dataProductId="product-1" />, {
        routerProps: { initialEntries: ['/'] },
    });
}

describe('Governance score history', () => {
    it('shows the last score of each month with the revision change marked', async () => {
        renderHistory(history);

        expect(
            await screen.findByLabelText('Score per month: Oct 2026 67%, Nov 2026 100%, Dec 2026 100%'),
        ).toBeVisible();
        expect(screen.getByText('Rev. 2')).toBeInTheDocument();
        expect(screen.getByText('Assessment rules changed on 1st Dec 2026 (revision 2)')).toBeInTheDocument();
        expect(screen.getByText(/The About check was added\./)).toBeInTheDocument();
    });

    it('explains what changed between assessments using the definitions of their own revision', async () => {
        renderHistory(history);

        expect(await screen.findByText('About: Failed → Passed')).toBeInTheDocument();
        expect(screen.getByText('Assessment rules updated to revision 2')).toBeInTheDocument();
        expect(screen.getByText('Reported quality: Failed → Passed')).toBeInTheDocument();
        expect(screen.getByText('First assessment in this period')).toBeInTheDocument();
    });

    it('does not reveal changes of restricted checks', async () => {
        renderHistory({
            assessments: [
                {
                    ...history.assessments[3],
                    evaluated_at: '2026-10-11T04:00:00Z',
                    checks: [{ key: 'reported_quality', redacted: true }],
                },
                { ...history.assessments[3], checks: [{ key: 'reported_quality', redacted: true }] },
            ],
        });

        expect(await screen.findByText('No change')).toBeInTheDocument();
        expect(screen.queryByText(/Reported quality/)).not.toBeInTheDocument();
    });

    it('shows a missing score as unavailable instead of zero', async () => {
        renderHistory({
            assessments: [{ ...history.assessments[0], score: null }, history.assessments[3]],
        });

        expect(await screen.findByLabelText('Score per month: Oct 2026 67%, Dec 2026 —')).toBeVisible();
        expect(screen.queryByText('0%')).not.toBeInTheDocument();
    });

    it('explains that the chart needs assessments from two months', async () => {
        renderHistory({ assessments: [history.assessments[0], history.assessments[1]] });

        expect(
            await screen.findByText('The chart appears once there are assessments from two months.'),
        ).toBeInTheDocument();
        expect(screen.getByText('About: Failed → Passed')).toBeInTheDocument();
    });

    it('shows an empty state when there are no assessments in the period', async () => {
        renderHistory({ assessments: [] });

        expect(await screen.findByText('No assessments in this period. Assessments run daily.')).toBeInTheDocument();
    });

    it('requests the whole history when selecting since first assessment', async () => {
        const requested: (string | null)[] = [];
        renderHistory(history, (url) => requested.push(url.searchParams.get('since')));

        await screen.findByText('First assessment in this period');
        await userEvent.click(screen.getByLabelText('History period'));
        await userEvent.click(await screen.findByText('Since first assessment'));

        await waitFor(() => expect(requested).toContain('1970-01-01'));
    });
});
