import type { api } from '@/store/api/services/generated/completeServiceApi.ts';
import { STATIC_TAG_ID, TagTypes } from '@/store/api/services/tag-types.ts';
import { requestForIdentityTags } from '@/store/api/services/tags/requestTags.ts';

type EndpointDefinitions = Parameters<typeof api.enhanceEndpoints>[0]['endpoints'];

export const identitiesTags = {
    getInputPortsForGroup: {
        providesTags: [{ type: TagTypes.MyRequests, id: STATIC_TAG_ID.LIST }],
    },
    cancelInputPortForGroup: {
        invalidatesTags: (_, __, { outputPortId }) => requestForIdentityTags([{ output_port_id: outputPortId }]),
    },
    requestInputPortsForGroup: {
        invalidatesTags: (_, __, { requestInputPortsForIdentityRequest: { output_ports } }) =>
            requestForIdentityTags(output_ports),
    },
    getGroups: {
        providesTags: [TagTypes.Group],
    },
    getGroup: {
        providesTags: [TagTypes.Group],
    },
    createGroup: {
        invalidatesTags: [TagTypes.Group],
    },
    updateGroup: {
        invalidatesTags: [TagTypes.Group],
    },
    deleteGroup: {
        invalidatesTags: [TagTypes.Group, TagTypes.Access],
    },
    createGroupsBatch: {
        invalidatesTags: [TagTypes.Group],
    },
    deleteGroupsBatch: {
        invalidatesTags: [TagTypes.Group, TagTypes.Access],
    },
    getGroupMembers: {
        providesTags: [TagTypes.Group],
    },
    addGroupMembers: {
        invalidatesTags: [TagTypes.Group, TagTypes.Access],
    },
    replaceGroupMembers: {
        invalidatesTags: [TagTypes.Group, TagTypes.Access],
    },
    removeGroupMembers: {
        invalidatesTags: [TagTypes.Group, TagTypes.Access],
    },
    getMachineUsers: {
        providesTags: [TagTypes.MachineUser],
    },
    getMachineUser: {
        providesTags: [TagTypes.MachineUser],
    },
    createMachineUser: {
        invalidatesTags: [TagTypes.MachineUser],
    },
    updateMachineUser: {
        invalidatesTags: [TagTypes.MachineUser],
    },
    deleteMachineUser: {
        invalidatesTags: [TagTypes.MachineUser],
    },
    createMachineUsersBatch: {
        invalidatesTags: [TagTypes.MachineUser],
    },
    deleteMachineUsersBatch: {
        invalidatesTags: [TagTypes.MachineUser],
    },
} satisfies EndpointDefinitions;
