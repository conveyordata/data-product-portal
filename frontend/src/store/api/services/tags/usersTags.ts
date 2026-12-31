import type { api } from '@/store/api/services/generated/completeServiceApi.ts';
import { STATIC_TAG_ID, TagTypes } from '@/store/api/services/tag-types.ts';
import { requestForIdentityTags } from '@/store/api/services/tags/requestTags.ts';

type EndpointDefinitions = Parameters<typeof api.enhanceEndpoints>[0]['endpoints'];

const USER_STATUS_TAGS = [
    { type: TagTypes.User, id: STATIC_TAG_ID.LIST },
    TagTypes.DataProductRoleAssignments,
    TagTypes.OutputPortRoleAssignments,
    TagTypes.GlobalRoleAssignments,
    TagTypes.Exploration,
    TagTypes.History,
    TagTypes.Notifications,
    TagTypes.PendingAction,
    TagTypes.MyRequests,
    TagTypes.Announcements,
];

export const usersTags = {
    getUsers: {
        providesTags: [{ type: TagTypes.User, id: STATIC_TAG_ID.LIST }],
    },
    createUser: {
        invalidatesTags: [{ type: TagTypes.User, id: STATIC_TAG_ID.LIST }],
    },
    removeUser: {
        invalidatesTags: USER_STATUS_TAGS,
    },
    reactivateUser: {
        invalidatesTags: USER_STATUS_TAGS,
    },
    markTourAsSeen: {
        invalidatesTags: [{ type: TagTypes.User, id: STATIC_TAG_ID.CURRENT_USER }],
    },
    getCurrentUser: {
        providesTags: [{ type: TagTypes.User, id: STATIC_TAG_ID.CURRENT_USER }],
    },
    getUserPendingActions: {
        providesTags: [{ type: TagTypes.PendingAction, id: STATIC_TAG_ID.LIST }],
    },
    getUserRequests: {
        providesTags: [{ type: TagTypes.MyRequests, id: STATIC_TAG_ID.LIST }],
    },
    getInputPortsForUser: {
        providesTags: [{ type: TagTypes.MyRequests, id: STATIC_TAG_ID.LIST }],
    },
    cancelInputPortForUser: {
        invalidatesTags: (_, __, { outputPortId }) => requestForIdentityTags([{ output_port_id: outputPortId }]),
    },
    requestInputPortsForUser: {
        invalidatesTags: (_, __, { requestInputPortsForIdentityRequest: { output_ports } }) =>
            requestForIdentityTags(output_ports),
    },
} satisfies EndpointDefinitions;
