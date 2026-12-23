import type { DataProductRoleAssignmentRequest, InputPortRequest } from '@/store/api/services/generated/usersApi.ts';

export type Request = InputPortRequest | DataProductRoleAssignmentRequest;

export const RequestType_InputPort = 'InputPort';
export const RequestType_DataProductRoleAssignment = 'DataProductRoleAssignment';
