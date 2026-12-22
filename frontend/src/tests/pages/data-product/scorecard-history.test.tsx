import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import {
    AssessmentHistory,
    HistoryWindow,
    ScoreHistoryChart,
} from '@/pages/data-product/components/data-product-tabs/scorecard/scorecard-history.tsx';
import type { GovernanceHistoryResponse } from '@/store/api/services/generated/dataProductsApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';

const passing = (key: string) => ({ key, redacted: false, earned_fraction: 1 });
const failing = (key: string) => ({ key, redacted: false, earned_fraction: 0 });

const history = {
    assessments: [
        {
            evaluated_at: '2026-12-15T04:00:00Z',
            score: 100,
            assessment_revision: 2,
            checks: [
                passing('description'),
                passing('about'),
                passing('published_output_port'),
                passing('reported_quality'),
            ],
        },
        {
            evaluated_at: '2026-12-01T04:00:00Z',
            score: 66.7,
            assessment_revision: 2,
            checks: [
                passing('description'),
                failing('about'),
                passing('published_output_port'),
                passing('reported_quality'),
            ],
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

function renderHistory(response: GovernanceHistoryResponse) {
    server.use(
        http.get('*/api/v2/data_products/:id/computational_governance/history', () => HttpResponse.json(response)),
    );
    return renderWithProviders(
        <>
            <ScoreHistoryChart dataProductId="product-1" period={HistoryWindow.SixMonths} />
            <AssessmentHistory dataProductId="product-1" period={HistoryWindow.SixMonths} />
        </>,
        {
            routerProps: { initialEntries: ['/'] },
        },
    );
}

describe('Governance score history', () => {
    it('draws a dot for every assessment and a line where the revision changed', async () => {
        const { container } = renderHistory(history);

        expect(
            await screen.findByLabelText('Score history from 10th Oct 2026 to 15th Dec 2026, latest score 100%'),
        ).toBeVisible();
        expect(container.querySelectorAll('circle')).toHaveLength(4);
        expect(screen.getByText('Rev. 2')).toBeInTheDocument();
        expect(
            screen.getByText(
                'Rules changed on 1st Dec 2026 (revision 2). The About check was added. Part of the score change comes from the new rules.',
            ),
        ).toBeInTheDocument();
    });

    it('only names checks it knows when a newer revision changes the checks', async () => {
        renderHistory({
            assessments: [
                {
                    ...history.assessments[0],
                    evaluated_at: '2026-12-20T04:00:00Z',
                    assessment_revision: 3,
                    checks: [...history.assessments[0].checks, passing('upstream_stability')],
                },
                history.assessments[0],
            ],
        });

        expect(
            await screen.findByText(
                'Rules changed on 20th Dec 2026 (revision 3). Part of the score change comes from the new rules.',
            ),
        ).toBeInTheDocument();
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

    it('leaves a missing score out of the line instead of drawing zero', async () => {
        const { container } = renderHistory({
            assessments: [{ ...history.assessments[0], score: null }, history.assessments[3]],
        });

        expect(
            await screen.findByLabelText('Score history from 10th Oct 2026 to 15th Dec 2026, latest score —'),
        ).toBeVisible();
        expect(container.querySelectorAll('circle')).toHaveLength(1);
        expect(container.querySelector('svg[role="img"] path')).not.toBeInTheDocument();
    });

    it('shows the chart from the first assessment on', async () => {
        const { container } = renderHistory({ assessments: [history.assessments[0]] });

        expect(
            await screen.findByLabelText('Score history from 15th Dec 2026 to 15th Dec 2026, latest score 100%'),
        ).toBeVisible();
        expect(container.querySelectorAll('circle')).toHaveLength(1);
    });

    it('shows an empty state when there are no assessments in the period', async () => {
        renderHistory({ assessments: [] });

        expect(await screen.findByText('No assessments in this period. Assessments run daily.')).toBeInTheDocument();
    });
});
