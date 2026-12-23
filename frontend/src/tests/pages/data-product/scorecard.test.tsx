import { delay, HttpResponse, http } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { GovernanceScore } from '@/components/governance/governance-score.component.tsx';
import { Scorecard } from '@/pages/data-product/components/data-product-tabs/scorecard/scorecard.tsx';
import {
    CheckKey,
    CheckReason,
    DataQualityStatus,
    type GovernanceCurrentResponse,
    type GovernanceHistoryResponse,
} from '@/store/api/services/generated/dataProductsApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { renderWithProviders, screen, userEvent, waitFor, within } from '@/tests/test-utils.tsx';
import { getScoreBracket, ScoreBracket } from '@/utils/governance-score.helper.ts';

const assessment = {
    assessment: {
        evaluated_at: '2026-12-15T12:00:00Z',
        score: 83.3,
        assessment_revision: 1,
        checks: [
            { key: CheckKey.Description, redacted: false, earned_fraction: 1 },
            { key: CheckKey.PublishedOutputPort, redacted: false, earned_fraction: 1 },
            {
                key: CheckKey.ReportedQuality,
                redacted: false,
                earned_fraction: 0.5,
                observed_count: 1,
                eligible_count: 2,
                quality_observations: [
                    {
                        output_port_id: 'port-1',
                        summary_id: 'report-1',
                        reported_at: '2026-12-15T10:00:00Z',
                        overall_status: DataQualityStatus.Success,
                    },
                    { output_port_id: 'port-2', summary_id: null, reported_at: null, overall_status: null },
                ],
            },
        ],
    },
    stale: false,
    last_failure_at: null,
    interrupted: false,
} satisfies GovernanceCurrentResponse;

function mockOutputPorts() {
    server.use(
        http.get('*/api/v2/data_products/:id/output_ports', () =>
            HttpResponse.json({
                output_ports: [
                    { id: 'port-1', name: 'Orders' },
                    { id: 'port-2', name: 'Events' },
                    { id: 'port-3', name: 'Invoices' },
                    { id: 'port-4', name: 'Shipments' },
                    { id: 'port-5', name: 'Returns' },
                ],
            }),
        ),
    );
}

function mockHistory(response: GovernanceHistoryResponse = { assessments: [] }, onRequest?: (url: URL) => void) {
    server.use(
        http.get('*/api/v2/data_products/:id/computational_governance/history', ({ request }) => {
            onRequest?.(new URL(request.url));
            return HttpResponse.json(response);
        }),
    );
}

function renderScorecard(
    response: GovernanceCurrentResponse,
    history?: GovernanceHistoryResponse,
    onHistoryRequest?: (url: URL) => void,
) {
    mockOutputPorts();
    mockHistory(history, onHistoryRequest);
    server.use(http.get('*/api/v2/data_products/:id/computational_governance', () => HttpResponse.json(response)));
    return renderWithProviders(<Scorecard dataProductId="product-1" onNavigate={vi.fn()} />, {
        routerProps: { initialEntries: ['/'] },
    });
}

describe('Governance score indicator', () => {
    it.each([
        [32, ScoreBracket.Low],
        [33, ScoreBracket.Middle],
        [65, ScoreBracket.Middle],
        [66, ScoreBracket.High],
    ])('puts a %s%% score in the %s colour bracket', (score, bracket) => {
        expect(getScoreBracket(score)).toBe(bracket);
    });

    it('rounds the score to a whole percentage', async () => {
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', () =>
                HttpResponse.json({ ...assessment, assessment: { ...assessment.assessment, score: 65.6 } }),
            ),
        );
        renderWithProviders(<GovernanceScore dataProductId="product-1" />, {
            routerProps: { initialEntries: ['/'] },
        });
        expect(await screen.findByText('66%')).toBeInTheDocument();
    });

    it('does not show a previous Data Product score while a new one loads', async () => {
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', async ({ params }) => {
                if (params.id === 'product-1') return HttpResponse.json(assessment);
                await delay('infinite');
                return HttpResponse.json(assessment);
            }),
        );
        const { rerender } = renderWithProviders(<GovernanceScore dataProductId="product-1" />, {
            routerProps: { initialEntries: ['/'] },
        });
        expect(await screen.findByText('83%')).toBeInTheDocument();
        rerender(<GovernanceScore dataProductId="product-2" />);
        expect(screen.getByText('Loading score')).toBeInTheDocument();
        expect(screen.queryByText('83%')).not.toBeInTheDocument();
    });

    it.each([null, { detail: 'Failure' }])('distinguishes a failed request from a missing assessment', async (body) => {
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', () =>
                body ? HttpResponse.json(body, { status: 500 }) : new HttpResponse(null, { status: 500 }),
            ),
        );
        renderWithProviders(<GovernanceScore dataProductId="product-1" />, {
            routerProps: { initialEntries: ['/'] },
        });
        expect(await screen.findByText('Score unavailable')).toBeInTheDocument();
        expect(screen.queryByText('Not assessed')).not.toBeInTheDocument();
        expect(screen.queryByText('Please try again later')).not.toBeInTheDocument();
    });
});

describe('Governance scorecard', () => {
    it('shows the recorded score and only the Output Ports that did not pass', async () => {
        renderScorecard(assessment);

        expect(await screen.findByText('83%')).toBeInTheDocument();
        expect(await screen.findByText('Events')).toBeInTheDocument();
        expect(screen.getByText('1 of 2 Output Ports have passing reports.')).toBeInTheDocument();
        const reliability = screen.getByText('Reliability').closest('.ant-card') as HTMLElement;
        expect(within(reliability).getByText('No data')).toBeInTheDocument();
        expect(screen.queryByText('Orders')).not.toBeInTheDocument();
        expect(screen.queryByText('Success')).not.toBeInTheDocument();
    });

    it('does not expose restricted check details', async () => {
        renderScorecard({
            ...assessment,
            assessment: {
                ...assessment.assessment,
                checks: [
                    { key: CheckKey.Description, redacted: false, earned_fraction: 1 },
                    {
                        ...assessment.assessment.checks[2],
                        key: CheckKey.ReportedQuality,
                        redacted: true,
                    },
                ],
            },
        });

        expect(await screen.findByText('83%')).toBeInTheDocument();
        expect(screen.getByText('Restricted')).toBeInTheDocument();
        expect(screen.queryByText('Latest reports by Output Port')).not.toBeInTheDocument();
        expect(screen.queryByText(/50%/)).not.toBeInTheDocument();
    });

    it('uses checkmarks for binary checks and a percentage for partially achievable checks', async () => {
        renderScorecard({
            ...assessment,
            assessment: {
                ...assessment.assessment,
                checks: [
                    { key: CheckKey.Description, redacted: false, earned_fraction: 1 },
                    { key: CheckKey.PublishedOutputPort, redacted: false, earned_fraction: 0 },
                    assessment.assessment.checks[2],
                ],
            },
        });

        const passed = (await screen.findByText('Discoverability')).closest('.ant-card') as HTMLElement;
        const failed = screen.getByText('Interoperability').closest('.ant-card') as HTMLElement;
        const partial = screen.getByText('Reliability').closest('.ant-card') as HTMLElement;
        expect(within(passed).getByText('Passed')).toBeInTheDocument();
        expect(within(failed).getByText('Failed')).toBeInTheDocument();
        expect(passed.querySelector('.anticon-check-circle')).toBeInTheDocument();
        expect(failed.querySelector('.anticon-close-circle')).toBeInTheDocument();
        expect(within(partial).getByText('50% passed')).toBeInTheDocument();
    });

    it('shows the About check under Discoverability, actions only on failing checks and an empty Reuse area', async () => {
        const onNavigate = vi.fn();
        mockOutputPorts();
        mockHistory();
        server.use(
            http.get('*/api/v2/data_products/:id/computational_governance', () =>
                HttpResponse.json({
                    ...assessment,
                    assessment: {
                        ...assessment.assessment,
                        assessment_revision: 1,
                        checks: [
                            ...assessment.assessment.checks,
                            { key: CheckKey.DataProductAbout, redacted: false, earned_fraction: 0 },
                        ],
                    },
                }),
            ),
        );
        renderWithProviders(<Scorecard dataProductId="product-1" onNavigate={onNavigate} />, {
            routerProps: { initialEntries: ['/'] },
        });

        const discoverability = (await screen.findByText('Discoverability')).closest('.ant-card') as HTMLElement;
        expect(within(discoverability).getByText('About')).toBeInTheDocument();
        expect(within(discoverability).getByText('50%')).toBeInTheDocument();
        await userEvent.click(within(discoverability).getByText('Go to About'));
        expect(onNavigate).toHaveBeenCalledWith('about');
        const interoperability = screen.getByText('Interoperability').closest('.ant-card') as HTMLElement;
        expect(within(interoperability).queryByText('Go to Output Ports')).not.toBeInTheDocument();
        const reliability = screen.getByText('Reliability').closest('.ant-card') as HTMLElement;
        expect(within(reliability).queryByText('Go to Output Ports')).not.toBeInTheDocument();
        const reuse = screen.getByText('Reuse').closest('.ant-card') as HTMLElement;
        expect(within(reuse).getByText('No checks in this area yet.')).toBeInTheDocument();
    });

    it('shows two failing Output Ports and expands the rest on request', async () => {
        const noReport = (id: string) => ({
            output_port_id: id,
            summary_id: null,
            reported_at: null,
            overall_status: null,
        });
        renderScorecard({
            ...assessment,
            assessment: {
                ...assessment.assessment,
                checks: [
                    {
                        ...assessment.assessment.checks[2],
                        earned_fraction: 0,
                        observed_count: 0,
                        eligible_count: 4,
                        quality_observations: ['port-2', 'port-3', 'port-4', 'port-5'].map(noReport),
                    },
                ],
            },
        });

        expect(await screen.findByText('Events')).toBeInTheDocument();
        expect(screen.getByText('Invoices')).toBeInTheDocument();
        expect(screen.queryByText('Shipments')).not.toBeInTheDocument();
        await userEvent.click(screen.getByText('+2 more'));
        expect(screen.getByText('Shipments')).toBeInTheDocument();
        expect(screen.getByText('Returns')).toBeInTheDocument();
        expect(screen.queryByText('+2 more')).not.toBeInTheDocument();
    });

    it('does not infer restricted, unavailable or inapplicable checks are failing', async () => {
        renderScorecard({
            ...assessment,
            assessment: {
                ...assessment.assessment,
                checks: [
                    { key: CheckKey.Description, redacted: true },
                    { key: CheckKey.PublishedOutputPort, redacted: false, earned_fraction: null },
                    {
                        key: CheckKey.ReportedQuality,
                        redacted: false,
                        earned_fraction: null,
                        reason: CheckReason.Inapplicable,
                    },
                ],
            },
        });
        expect(await screen.findByText('Restricted')).toBeInTheDocument();
        expect(screen.getByText('Unavailable')).toBeInTheDocument();
        expect(screen.getByText('Not applicable')).toBeInTheDocument();
        expect(screen.queryByText('Failed')).not.toBeInTheDocument();
        expect(screen.queryByText('Go to Output Ports')).not.toBeInTheDocument();
    });

    it('distinguishes a first interrupted run from an unavailable score', async () => {
        const { unmount } = renderScorecard({
            assessment: null,
            stale: true,
            interrupted: true,
            last_failure_at: null,
        });
        expect(await screen.findByText('The daily assessment was interrupted.')).toBeInTheDocument();
        expect(screen.getByText('No assessment yet')).toBeInTheDocument();
        unmount();

        renderScorecard({
            ...assessment,
            assessment: {
                ...assessment.assessment,
                score: null,
                checks: [
                    {
                        key: CheckKey.ReportedQuality,
                        redacted: false,
                        earned_fraction: null,
                        reason: CheckReason.Inapplicable,
                    },
                ],
            },
        });
        expect(await screen.findByText('Score unavailable')).toBeInTheDocument();
        expect(screen.getByText('Not applicable')).toBeInTheDocument();
    });

    it('shows stale results and does not interpret unsupported revisions', async () => {
        renderScorecard({
            ...assessment,
            stale: true,
            last_failure_at: '2026-12-16T12:00:00Z',
            assessment: { ...assessment.assessment, assessment_revision: 3 },
        });
        expect(await screen.findByText('The latest assessment failed.')).toBeInTheDocument();
        expect(screen.getByText('83%')).toBeInTheDocument();
        expect(screen.getByText('Check details are unavailable for this assessment revision.')).toBeInTheDocument();
        expect(screen.queryByText('Reported quality')).not.toBeInTheDocument();
    });

    it('shows a real zero score instead of treating it as unavailable', async () => {
        renderScorecard({
            ...assessment,
            assessment: { ...assessment.assessment, score: 0, checks: [] },
        });
        expect(await screen.findByText('0%')).toBeInTheDocument();
        expect(screen.queryByText('Score unavailable')).not.toBeInTheDocument();
    });

    it('shows the score history next to the score and requests the whole history on demand', async () => {
        const requested: (string | null)[] = [];
        renderScorecard(
            assessment,
            {
                assessments: ['2026-12-15', '2026-12-14', '2026-12-13'].map((day) => ({
                    ...assessment.assessment,
                    evaluated_at: `${day}T12:00:00Z`,
                })),
            },
            (url) => requested.push(url.searchParams.get('since')),
        );

        expect(
            await screen.findByLabelText('Score history from 13th Dec 2026 to 15th Dec 2026, latest score 83%'),
        ).toBeVisible();
        await userEvent.click(screen.getByLabelText('History period'));
        await userEvent.click(await screen.findByText('Since first assessment'));
        await waitFor(() => expect(requested).toContain('1970-01-01'));
    });

    it('reports a failed request instead of showing an empty score', async () => {
        server.use(
            http.get(
                '*/api/v2/data_products/:id/computational_governance',
                () => new HttpResponse(null, { status: 500 }),
            ),
        );
        renderWithProviders(<Scorecard dataProductId="product-1" onNavigate={vi.fn()} />, {
            routerProps: { initialEntries: ['/'] },
        });
        await waitFor(() => expect(screen.getByText("Couldn't load this section")).toBeInTheDocument());
        expect(screen.queryByText('No assessment yet')).not.toBeInTheDocument();
    });
});
