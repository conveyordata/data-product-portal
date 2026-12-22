import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import {
    HistoryWindow,
    ScoreHistoryChart,
} from '@/pages/data-product/components/data-product-tabs/scorecard/scorecard-history.tsx';
import { CheckKey, type GovernanceHistoryResponse } from '@/store/api/services/generated/dataProductsApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent } from '@/tests/test-utils.tsx';

const passing = (key: CheckKey) => ({ key, redacted: false, earned_fraction: 1 });
const failing = (key: CheckKey) => ({ key, redacted: false, earned_fraction: 0 });

const history = {
    assessments: [
        {
            evaluated_at: '2026-12-15T04:00:00Z',
            score: 100,
            assessment_revision: 2,
            checks: [
                passing(CheckKey.Description),
                passing(CheckKey.About),
                passing(CheckKey.PublishedOutputPort),
                passing(CheckKey.ReportedQuality),
            ],
        },
        {
            evaluated_at: '2026-12-01T04:00:00Z',
            score: 66.7,
            assessment_revision: 2,
            checks: [
                passing(CheckKey.Description),
                failing(CheckKey.About),
                passing(CheckKey.PublishedOutputPort),
                passing(CheckKey.ReportedQuality),
            ],
        },
        {
            evaluated_at: '2026-11-20T04:00:00Z',
            score: 100,
            assessment_revision: 1,
            checks: [
                passing(CheckKey.Description),
                passing(CheckKey.PublishedOutputPort),
                passing(CheckKey.ReportedQuality),
            ],
        },
        {
            evaluated_at: '2026-10-10T04:00:00Z',
            score: 66.7,
            assessment_revision: 1,
            checks: [
                passing(CheckKey.Description),
                passing(CheckKey.PublishedOutputPort),
                failing(CheckKey.ReportedQuality),
            ],
        },
    ],
} satisfies GovernanceHistoryResponse;

function renderHistory(response: GovernanceHistoryResponse) {
    server.use(
        http.get('*/api/v2/data_products/:id/computational_governance/history', () => HttpResponse.json(response)),
    );
    return renderWithProviders(<ScoreHistoryChart dataProductId="product-1" period={HistoryWindow.SixMonths} />, {
        routerProps: { initialEntries: ['/'] },
    });
}

describe('Governance score history', () => {
    it('draws a dot for every assessment and a line where the revision changed', async () => {
        const { container } = renderHistory(history);

        expect(
            await screen.findByLabelText('Score history from 10th Oct 2026 to 15th Dec 2026, latest score 100%'),
        ).toBeVisible();
        expect(container.querySelectorAll('svg[role="img"] g[aria-label]')).toHaveLength(4);
        expect(screen.getByText('Rev. 2')).toBeInTheDocument();
        expect(
            screen.getByText(
                'Rules changed on 1st Dec 2026 (revision 2). The About check was added. Part of the score change comes from the new rules.',
            ),
        ).toBeInTheDocument();
    });

    it('shows the date and score when hovering a dot', async () => {
        renderHistory(history);

        await userEvent.hover(await screen.findByLabelText('1st Dec 2026: 67%'));
        expect(await screen.findByText('1st Dec 2026: 67%')).toBeInTheDocument();
    });

    it('names a removed check with the labels of the revision it was part of', async () => {
        renderHistory({
            assessments: [
                {
                    ...history.assessments[0],
                    evaluated_at: '2026-12-20T04:00:00Z',
                    assessment_revision: 3,
                    checks: history.assessments[0].checks.filter((check) => check.key !== CheckKey.About),
                },
                history.assessments[0],
            ],
        });

        expect(
            await screen.findByText(
                'Rules changed on 20th Dec 2026 (revision 3). The About check was removed. Part of the score change comes from the new rules.',
            ),
        ).toBeInTheDocument();
    });

    it('leaves a missing score out of the line instead of drawing zero', async () => {
        const { container } = renderHistory({
            assessments: [{ ...history.assessments[0], score: null }, history.assessments[3]],
        });

        expect(
            await screen.findByLabelText('Score history from 10th Oct 2026 to 15th Dec 2026, latest score —'),
        ).toBeVisible();
        expect(container.querySelectorAll('svg[role="img"] g[aria-label]')).toHaveLength(1);
        expect(container.querySelector('svg[role="img"] path')).not.toBeInTheDocument();
    });

    it('shows the chart from the first assessment on', async () => {
        const { container } = renderHistory({ assessments: [history.assessments[0]] });

        expect(
            await screen.findByLabelText('Score history from 15th Dec 2026 to 15th Dec 2026, latest score 100%'),
        ).toBeVisible();
        expect(container.querySelectorAll('svg[role="img"] g[aria-label]')).toHaveLength(1);
    });

    it('shows an empty state when there are no assessments in the period', async () => {
        renderHistory({ assessments: [] });

        expect(await screen.findByText('No assessments in this period. Assessments run daily.')).toBeInTheDocument();
    });
});
