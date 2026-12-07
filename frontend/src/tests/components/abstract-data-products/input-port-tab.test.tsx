import { describe, expect, it } from 'vitest';
import { InputPortTab } from '@/components/abstract-data-products/input-port-tab/input-port-tab.tsx';
import { mockExpiringSoonThreshold } from '@/tests/mocks/configurationAccessDurations.ts';
import { mockInputPorts } from '@/tests/mocks/dataProducts.ts';
import { renderWithProviders, screen, userEvent, waitFor } from '@/tests/test-utils.tsx';

describe('InputPortTab', () => {
    it.each([false, true])('shows the access mode column if any Input Port has an access mode: %s', async (visible) => {
        const user = userEvent.setup();
        const [withoutMode] = mockInputPorts;
        const other = {
            ...withoutMode,
            id: 'id-2',
            output_port: { ...withoutMode.output_port, name: 'Other Output Port', description: '' },
            current_request: {
                ...withoutMode.current_request,
                access_mode: visible ? { id: 'mode-1', name: 'Basic', description: '' } : null,
            },
        };
        mockExpiringSoonThreshold();
        renderWithProviders(
            <InputPortTab
                query={{ isFetching: false, isUninitialized: false, isError: false, refetch: () => undefined }}
                inputPorts={[withoutMode, other]}
                canRequestAccess
                canRemoveAccess
                handleCancel={async () => undefined}
                handleRevoke={async () => undefined}
                handleRenew={async () => undefined}
            />,
            { routerProps: {} },
        );

        await user.type(screen.getByPlaceholderText('Filter by name'), withoutMode.output_port.name);
        await waitFor(() => expect(screen.queryByText('Other Output Port')).not.toBeInTheDocument());

        if (visible) {
            expect(screen.getByText('Access mode')).toBeInTheDocument();
        } else {
            expect(screen.queryByText('Access mode')).not.toBeInTheDocument();
        }
    });
});
