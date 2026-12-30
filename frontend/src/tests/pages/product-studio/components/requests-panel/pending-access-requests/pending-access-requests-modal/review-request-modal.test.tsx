import { describe, expect, it, vi } from 'vitest';
import { ReviewRequestModal } from '@/components/pending-access-requests-modal/review-request-modal.tsx';
import type { InputPortRequest } from '@/store/api/services/generated/usersApi.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

const mockInputPortAction: InputPortRequest = {
    id: 'action-1',
    justification: 'We need this data for our quarterly reports.',
    valid_until: null,
    access_duration_type: 'permanent',
    requested_duration_days: null,
    decision: 'pending',
    created_on: '2024-03-15T10:00:00Z',
    requested_on: '2024-03-15T10:00:00Z',
    input_port: {
        id: 'input-port-1',
        consumer_type: 'abstract_data_product',
        consuming_abstract_data_product_id: 'adp-1',
        output_port_id: 'op-1',
        output_port: {
            id: 'op-1',
            name: 'Sales Output Port',
            namespace: 'sales',
            description: 'Sales data output port',
            status: 'active',
            access_type: {
                id: 'access-type-1',
                name: 'Restricted',
                access_function: 'restricted',
            },
            data_product_id: 'dp-1',
            tags: [],
            access_modes: [],
        },
        consuming_abstract_data_product: {
            name: 'Marketing Analytics',
            namespace: 'marketing',
            abstract_data_product_type: 'data_products',
            is_redacted: false,
        },
        current_request: {
            id: 'action-1',
            justification: 'We need this data for our quarterly reports.',
            valid_until: null,
            access_duration_type: 'permanent',
            decision: 'pending',
            created_on: '2024-03-15T10:00:00Z',
            requested_on: '2024-03-15T10:00:00Z',
            requested_by: {
                id: 'user-1',
                email: 'alice@example.com',
                external_id: 'ext-1',
                first_name: 'Alice',
                last_name: 'Smith',
                has_seen_tour: true,
            },
        },
    },
    requested_by: {
        id: 'user-1',
        email: 'alice@example.com',
        external_id: 'ext-1',
        first_name: 'Alice',
        last_name: 'Smith',
        has_seen_tour: true,
    },
    decided_by: null,
    request_type: 'InputPort',
    decision_note: null,
};

function renderModal(props: Partial<Parameters<typeof ReviewRequestModal>[0]> = {}) {
    const defaults = {
        action: mockInputPortAction,
        open: true,
        onClose: vi.fn(),
        onAccept: vi.fn(),
        onReject: vi.fn(),
    };
    return renderWithProviders(<ReviewRequestModal {...defaults} {...props} />, { routerProps: {} });
}

describe('ReviewRequestModal — InputPort', () => {
    it('hides the access mode tile when the request has no access mode', () => {
        renderModal();
        expect(screen.queryByText('Access Mode')).not.toBeInTheDocument();
    });

    it('shows the requested access mode', () => {
        renderModal({
            action: {
                ...mockInputPortAction,
                access_mode: { id: 'mode-1', name: 'Basic', description: 'Non-sensitive data' },
            },
        });
        expect(screen.getByText('Access Mode')).toBeInTheDocument();
        expect(screen.getByText('Basic')).toBeInTheDocument();
    });

    it('calls onAccept with the action when Accept is clicked (no decision note required)', async () => {
        const onClose = vi.fn();
        const onAccept = vi.fn();
        const user = userEvent.setup();
        renderModal({ onAccept, onClose });
        await user.click(screen.getByRole('button', { name: /accept/i }));
        expect(onAccept).toHaveBeenCalledWith(mockInputPortAction, undefined);
        expect(onClose).toHaveBeenCalled();
    });

    it('Passes decision note on accept when filled in', async () => {
        const onClose = vi.fn();
        const onAccept = vi.fn();
        const user = userEvent.setup();
        renderModal({ onAccept, onClose });

        const textarea = screen.getByRole('textbox');
        const decisionNote = 'Approved because you are awesome.';
        await user.type(textarea, decisionNote);
        await user.click(screen.getByRole('button', { name: /accept/i }));
        expect(onAccept).toHaveBeenCalledWith(mockInputPortAction, decisionNote);
        expect(onClose).toHaveBeenCalled();
    });

    it('shows validation error when declining without decision note', async () => {
        const onReject = vi.fn();
        const user = userEvent.setup();
        renderModal({ onReject });
        await user.click(screen.getByRole('button', { name: /decline/i }));
        expect(await screen.findByText('A decision note is required when declining')).toBeInTheDocument();
        expect(onReject).not.toHaveBeenCalled();
    });

    it('calls onReject with action and decision note when Decline is clicked with decision note filled in', async () => {
        const onClose = vi.fn();

        const onReject = vi.fn();
        const user = userEvent.setup();
        renderModal({ onReject, onClose });
        const textarea = screen.getByRole('textbox');
        await user.type(textarea, 'Not approved due to policy.');
        await user.click(screen.getByRole('button', { name: /decline/i }));
        await waitFor(() => {
            expect(onReject).toHaveBeenCalledWith(mockInputPortAction, 'Not approved due to policy.');
        });
        expect(onClose).toHaveBeenCalled();
    });
});
