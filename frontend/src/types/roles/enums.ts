import type { DecisionStatus as ApiDecisionStatus } from '@/store/api/services/generated/authorizationRoleAssignmentsApi.ts';
import type {
    Prototype as ApiPrototype,
    Scope as ApiScope,
} from '@/store/api/services/generated/authorizationRolesApi.ts';
import type { InputPortRequestDecision as ApiInputPortRequestDecision } from '@/store/api/services/generated/usersApi.ts';

export const Prototype = {
    CUSTOM: 0,
    EVERYONE: 1,
    OWNER: 2,
    ADMIN: 3,
} as const satisfies Record<string, ApiPrototype>;

export type Prototype = (typeof Prototype)[keyof typeof Prototype];

export const Scope = {
    GLOBAL: 'global',
    DATA_PRODUCT: 'data_product',
    DATASET: 'dataset',
} as const satisfies Record<string, ApiScope>;

export type Scope = (typeof Scope)[keyof typeof Scope];

export const DecisionStatus = {
    Approved: 'approved',
    Pending: 'pending',
    Denied: 'denied',
} as const satisfies Record<string, ApiDecisionStatus>;

export type DecisionStatus = (typeof DecisionStatus)[keyof typeof DecisionStatus];

export const InputPortRequestDecision = {
    Pending: 'pending',
    Approved: 'approved',
    Denied: 'denied',
    Cancelled: 'cancelled',
} as const satisfies Record<string, ApiInputPortRequestDecision>;

export type InputPortRequestDecision = (typeof InputPortRequestDecision)[keyof typeof InputPortRequestDecision];
