import { HttpResponse, http } from 'msw';
import type {
    DataProductRoleAssignmentRequest,
    InputPortRequest,
    PendingActionResponse,
} from '@/store/api/services/generated/usersApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { notifiedUser } from '@/tests/mocks/userNotifications.ts';
import {
    type Request,
    RequestType_DataProductRoleAssignment,
    RequestType_InputPort,
} from '@/types/request-types/request-types.tsx';
import { DecisionStatus } from '@/types/roles';

export function roleAssignmentRequest(id: string, dataProductName: string): DataProductRoleAssignmentRequest {
    return {
        id,
        data_product: {
            id: `data-product-${id}`,
            name: dataProductName,
            namespace: `data-product-${id}`,
            description: '',
            status: 'active',
            type: { id: 'type', name: 'Analytics', description: '', icon_key: 'reporting' },
        },
        identity: { ...notifiedUser, type: 'user' },
        role: null,
        decision: DecisionStatus.Pending,
        requested_on: '2026-10-26T10:00:00',
        requested_by: notifiedUser,
        decided_on: null,
        decided_by: null,
        request_type: RequestType_DataProductRoleAssignment,
    };
}

export function userAccessRequest(id: string, outputPortName: string): InputPortRequest {
    const request = {
        id,
        justification: 'Quarterly forecast',
        valid_until: null,
        access_duration_type: 'permanent' as const,
        requested_by: notifiedUser,
        decision: 'pending' as const,
        created_on: '2026-10-26T10:00:00',
        requested_on: '2026-10-26T10:00:00',
    };
    return {
        ...request,
        request_type: RequestType_InputPort,
        input_port: {
            id: `input-port-${id}`,
            consumer_type: 'identity',
            consuming_identity_id: notifiedUser.id,
            consuming_identity: { ...notifiedUser, type: 'user' },
            output_port_id: `output-port-${id}`,
            output_port: {
                id: `output-port-${id}`,
                name: outputPortName,
                namespace: outputPortName,
                description: '',
                status: 'active',
                access_type: { id: 'restricted', name: 'Restricted', access_function: 'restricted' },
                data_product_id: 'data-product-1',
                tags: [],
                access_modes: [],
            },
            current_request: request,
        },
    };
}

export function mockUserPendingActions(pendingActions: Request[]) {
    server.use(
        http.get('*/api/v2/users/current/pending_actions', () =>
            HttpResponse.json({ pending_actions: pendingActions } satisfies PendingActionResponse),
        ),
    );
}
