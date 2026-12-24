import { getConsumerName } from '@/pages/product-studio/components/requests/request-utils.ts';
import {
    type Request,
    RequestType_DataProductRoleAssignment,
    RequestType_InputPort,
} from '@/types/request-types/request-types.tsx';
import { identityMatchesSearch } from '@/utils/identity.ts';

export function filterBySearch(requests: Request[], searchTerm: string): Request[] {
    if (!searchTerm) return requests;

    const lowerSearch = searchTerm.toLowerCase();

    return requests.filter((action) => {
        // Check data link requests
        if (action.request_type === RequestType_InputPort) {
            return (
                action.input_port.output_port.name.toLowerCase().includes(lowerSearch) ||
                getConsumerName(action.input_port).toLowerCase().includes(lowerSearch) ||
                action.requested_by.first_name.toLowerCase().includes(lowerSearch) ||
                action.requested_by.last_name.toLowerCase().includes(lowerSearch) ||
                action.requested_by.email.toLowerCase().includes(lowerSearch)
            );
        }

        // Check role assignment requests
        if (action.request_type === RequestType_DataProductRoleAssignment) {
            return (
                identityMatchesSearch(action.identity, lowerSearch) ||
                action.role?.name.toLowerCase().includes(lowerSearch) ||
                action.data_product.name.toLowerCase().includes(lowerSearch)
            );
        }

        return false;
    });
}
