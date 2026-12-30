import {
    InputPortRequestDecision,
    InputPortStatus,
    RenewalStatus,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';

type InputPortState = {
    status: string;
    renewal_status?: string | null;
    current_request: { decision: string; valid_until?: string | null };
};

export function hasAccessOrPendingRequest({ status, renewal_status, current_request }: InputPortState): boolean {
    const { decision, valid_until: validUntil } = current_request;
    const utcToday = new Date().toISOString().slice(0, 10);
    const isActive = decision === InputPortRequestDecision.Approved && (!validUntil || validUntil >= utcToday);
    return (
        (status === InputPortStatus.Approved && isActive) ||
        status === InputPortStatus.Pending ||
        renewal_status === RenewalStatus.Pending
    );
}
