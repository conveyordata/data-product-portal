import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import {
    HistoryWindow,
    ScoreHistoryChart,
} from '@/pages/data-product/components/data-product-tabs/scorecard/scorecard-history.tsx';
import { CheckKey, type GovernanceHistoryResponse } from '@/store/api/services/generated/dataProductsApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen } from '@/tests/test-utils.tsx';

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
                passing(CheckKey.DataProductAbout),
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
                failing(CheckKey.DataProductAbout),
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
                passing(CheckKey.DataProductAbout),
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
                passing(CheckKey.DataProductAbout),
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
    it('shows the score history with a note where the revision changed', async () => {
        renderHistory(history);

        expect(
            await screen.findByLabelText('Score history from 10th Oct 2026 to 15th Dec 2026, latest score 100%'),
        ).toBeVisible();
        expect(
            screen.getByText(
                'Rules changed on 1st Dec 2026 (revision 2). Part of the score change comes from the new rules.',
            ),
        ).toBeInTheDocument();
    });

    it('names a removed check with the labels of the revision it was part of', async () => {
        renderHistory({
            assessments: [
                {
                    ...history.assessments[0],
                    checks: history.assessments[0].checks.filter((check) => check.key !== CheckKey.DataProductAbout),
                },
                history.assessments[2],
                history.assessments[3],
            ],
        });

        expect(
            await screen.findByText(
                'Rules changed on 15th Dec 2026 (revision 2). The About check was removed. Part of the score change comes from the new rules.',
            ),
        ).toBeInTheDocument();
    });

    it('reports a missing latest score as unavailable instead of zero', async () => {
        renderHistory({
            assessments: [{ ...history.assessments[0], score: null }, history.assessments[2], history.assessments[3]],
        });

        expect(
            await screen.findByLabelText('Score history from 10th Oct 2026 to 15th Dec 2026, latest score —'),
        ).toBeVisible();
    });

    it.each([0, 2])('hides the history with %s assessments in the period', async (count) => {
        renderHistory({ assessments: history.assessments.slice(0, count) });

        expect(
            await screen.findByText('The score history appears once there are three assessments in this period.'),
        ).toBeInTheDocument();
        expect(screen.queryByLabelText(/Score history from/)).not.toBeInTheDocument();
    });
});
