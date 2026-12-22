import type { api } from '@/store/api/services/generated/completeServiceApi.ts';
import { STATIC_TAG_ID, TagTypes } from '@/store/api/services/tag-types.ts';
import { requestListTags } from '@/store/api/services/tags/requestTags.ts';

type EndpointDefinitions = Parameters<typeof api.enhanceEndpoints>[0]['endpoints'];

const invalidateOutputPortAsInputPort = (
    dataProductId: string,
    outputPortId: string,
    consumingDataProductId?: string | null,
) => [
    {
        type: TagTypes.OutputPort,
        id: outputPortId,
    },
    {
        type: TagTypes.OutputPort,
        id: STATIC_TAG_ID.LIST,
    },
    {
        type: TagTypes.DataProductOutputPorts,
        id: dataProductId,
    },
    {
        type: TagTypes.History,
        id: outputPortId,
    },
    {
        type: TagTypes.History,
        id: dataProductId,
    },
    {
        type: TagTypes.OutputPortInputPorts,
        id: outputPortId,
    },
    ...(consumingDataProductId
        ? [
              { type: TagTypes.History, id: consumingDataProductId },
              { type: TagTypes.DataProductInputPorts, id: consumingDataProductId },
              { type: TagTypes.ExplorationInputPorts, id: consumingDataProductId },
          ]
        : []),
    ...requestListTags,
];

export const dataProductsOutputPortsInputPortsTags = {
    grantOutputPortAccess: {
        invalidatesTags: (
            _,
            __,
            {
                dataProductId,
                outputPortId,
                grantOutputPortAccessRequest: { consuming_abstract_data_product_id: consumingAbstractDataProductId },
            },
        ) => invalidateOutputPortAsInputPort(dataProductId, outputPortId, consumingAbstractDataProductId),
    },
    getInputPortsForOutputPort: {
        providesTags: (_, __, { outputPortId }) => [
            {
                type: TagTypes.OutputPortInputPorts,
                id: outputPortId,
            },
        ],
    },
    approveOutputPortAsInputPort: {
        invalidatesTags: (
            _,
            __,
            {
                dataProductId,
                outputPortId,
                approveOutputPortAsInputPortRequest: { consuming_data_product_id: consumingDataProductId },
            },
        ) => invalidateOutputPortAsInputPort(dataProductId, outputPortId, consumingDataProductId),
    },
    denyOutputPortAsInputPort: {
        invalidatesTags: (
            _,
            __,
            {
                dataProductId,
                outputPortId,
                denyOutputPortAsInputPortRequest: { consuming_data_product_id: consumingDataProductId },
            },
        ) => invalidateOutputPortAsInputPort(dataProductId, outputPortId, consumingDataProductId),
    },
    renewOutputPortAsInputPort: {
        invalidatesTags: (
            _,
            __,
            {
                dataProductId,
                outputPortId,
                renewOutputPortAsInputPortRequest: { consuming_data_product_id: consumingDataProductId },
            },
        ) => invalidateOutputPortAsInputPort(dataProductId, outputPortId, consumingDataProductId),
    },
    revokeOutputPortAsInputPort: {
        invalidatesTags: (
            _,
            __,
            {
                dataProductId,
                outputPortId,
                revokeOutputPortAsInputPortRequest: { consuming_data_product_id: consumingDataProductId },
            },
        ) => invalidateOutputPortAsInputPort(dataProductId, outputPortId, consumingDataProductId),
    },
} satisfies EndpointDefinitions;
