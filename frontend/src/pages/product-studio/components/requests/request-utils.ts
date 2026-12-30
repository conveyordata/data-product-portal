import type { User } from '@/store/api/services/generated/authorizationRoleAssignmentsApi.ts';
import type { UserInputPort } from '@/store/api/services/generated/usersApi.ts';
import type { Request } from '@/types/request-types/request-types.tsx';
import { RequestType_DataProductRoleAssignment, RequestType_InputPort } from '@/types/request-types/request-types.tsx';
import type { DecisionStatus, InputPortRequestDecision } from '@/types/roles';
import { getIdentityDisplayName } from '@/utils/identity.ts';

export interface TableRow {
    key: string;
    pendingAction: Request;
    description: string;
    requestedBy: User | null;
    decidedBy: User | null;
    date: string;
    decision: DecisionStatus | InputPortRequestDecision;
    decisionNote: string | null;
    revokedAt: string | null;
}

export function getConsumerName({ consuming_identity, consuming_abstract_data_product }: UserInputPort): string {
    return consuming_identity
        ? getIdentityDisplayName(consuming_identity)
        : (consuming_abstract_data_product?.name ?? '');
}

export function getRequestDescription(action: Request): string {
    switch (action.request_type) {
        case RequestType_InputPort:
            return `${getConsumerName(action.input_port)} requests read access to ${action.input_port.output_port.name}`;
        case RequestType_DataProductRoleAssignment: {
            const identityName = getIdentityDisplayName(action.identity);
            const roleName = action.role?.name || 'role';
            const productName = action.data_product.name;
            return `${identityName} requests the ${roleName} role for ${productName}`;
        }
        default:
            throw new Error('Unknown request type');
    }
}

export function transformToTableRow(action: Request): TableRow {
    const baseRow = {
        key: action.id,
        pendingAction: action,
    };

    switch (action.request_type) {
        case RequestType_InputPort:
            return {
                ...baseRow,
                requestedBy: action.requested_by,
                decidedBy: action.decided_by ?? null,
                description: getRequestDescription(action),
                date: action.requested_on,
                decision: action.decision,
                decisionNote: action.decision_note ?? null,
                revokedAt: action.revoked_at ?? null,
            };
        case RequestType_DataProductRoleAssignment:
            return {
                ...baseRow,
                requestedBy: action.requested_by,
                decidedBy: action.decided_by,
                description: getRequestDescription(action),
                date: action.requested_on || '',
                decision: action.decision,
                decisionNote: null,
                revokedAt: null,
            };
        default:
            throw new Error('Unknown request type');
    }
}
