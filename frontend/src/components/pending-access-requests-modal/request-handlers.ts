import type {
    ApproveOutputPortAsInputPortApiArg,
    DenyOutputPortAsInputPortApiArg,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import type { InputPortRequest } from '@/store/api/services/generated/usersApi.ts';
import {
    type Request,
    RequestType_DataProductRoleAssignment,
    RequestType_InputPort,
} from '@/types/request-types/request-types.tsx';
import type { DataProductRoleRequest } from '@/utils/pending-request.helper.ts';

type ActionHandlers = {
    handleAcceptDataProductDatasetLink: (req: ApproveOutputPortAsInputPortApiArg) => Promise<void>;
    handleRejectDataProductDatasetLink: (req: DenyOutputPortAsInputPortApiArg) => Promise<void>;
    handleGrantAccessToDataProduct: (req: DataProductRoleRequest) => Promise<void>;
    handleDenyAccessToDataProduct: (req: DataProductRoleRequest) => Promise<void>;
};

function consumerOf({
    input_port: { consumer_type, consuming_identity_id, consuming_abstract_data_product_id },
}: InputPortRequest) {
    switch (consumer_type) {
        case 'identity':
            return { consuming_identity_id };
        case 'abstract_data_product':
            return { consuming_data_product_id: consuming_abstract_data_product_id };
    }
}

export async function acceptRequest(request: Request, handlers: ActionHandlers, decisionNote?: string): Promise<void> {
    switch (request.request_type) {
        case RequestType_InputPort:
            return handlers.handleAcceptDataProductDatasetLink({
                dataProductId: request.input_port.output_port.data_product_id,
                outputPortId: request.input_port.output_port_id,
                approveOutputPortAsInputPortRequest: {
                    ...consumerOf(request),
                    decision_note: decisionNote,
                },
            });
        case RequestType_DataProductRoleAssignment:
            return handlers.handleGrantAccessToDataProduct({
                assignment_id: request.id,
                data_product_id: request.data_product.id,
            });
    }
}

export async function rejectRequest(request: Request, handlers: ActionHandlers, decisionNote?: string): Promise<void> {
    switch (request.request_type) {
        case RequestType_InputPort:
            if (!decisionNote) {
                throw new Error('Decision note is required to reject a request');
            }
            return handlers.handleRejectDataProductDatasetLink({
                dataProductId: request.input_port.output_port.data_product_id,
                outputPortId: request.input_port.output_port_id,
                denyOutputPortAsInputPortRequest: {
                    ...consumerOf(request),
                    decision_note: decisionNote,
                },
            });
        case RequestType_DataProductRoleAssignment:
            return handlers.handleDenyAccessToDataProduct({
                assignment_id: request.id,
                data_product_id: request.data_product.id,
            });
    }
}
