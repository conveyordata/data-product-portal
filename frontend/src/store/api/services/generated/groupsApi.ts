import { api } from "@/store/api/services/generated/usersNotificationsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    getGroups: build.query<GetGroupsApiResponse, GetGroupsApiArg>({
      query: () => ({ url: `/api/v2/groups` }),
    }),
    createGroup: build.mutation<CreateGroupApiResponse, CreateGroupApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/groups`,
        method: "POST",
        body: queryArg,
      }),
    }),
    getGroup: build.query<GetGroupApiResponse, GetGroupApiArg>({
      query: (queryArg) => ({ url: `/api/v2/groups/${queryArg}` }),
    }),
    updateGroup: build.mutation<UpdateGroupApiResponse, UpdateGroupApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/groups/${queryArg.id}`,
        method: "PUT",
        body: queryArg.groupUpdate,
      }),
    }),
    deleteGroup: build.mutation<DeleteGroupApiResponse, DeleteGroupApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/groups/${queryArg}`,
        method: "DELETE",
      }),
    }),
    createGroupsBatch: build.mutation<
      CreateGroupsBatchApiResponse,
      CreateGroupsBatchApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/groups/batch`,
        method: "POST",
        body: queryArg,
      }),
    }),
    deleteGroupsBatch: build.mutation<
      DeleteGroupsBatchApiResponse,
      DeleteGroupsBatchApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/groups/batch`,
        method: "DELETE",
        body: queryArg,
      }),
    }),
    getGroupMembers: build.query<
      GetGroupMembersApiResponse,
      GetGroupMembersApiArg
    >({
      query: (queryArg) => ({ url: `/api/v2/groups/${queryArg}/members` }),
    }),
    addGroupMembers: build.mutation<
      AddGroupMembersApiResponse,
      AddGroupMembersApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/groups/${queryArg.id}/members`,
        method: "POST",
        body: queryArg.groupMembersAdd,
      }),
    }),
    replaceGroupMembers: build.mutation<
      ReplaceGroupMembersApiResponse,
      ReplaceGroupMembersApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/groups/${queryArg.id}/members`,
        method: "PUT",
        body: queryArg.groupMembersReplace,
      }),
    }),
    removeGroupMembers: build.mutation<
      RemoveGroupMembersApiResponse,
      RemoveGroupMembersApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/groups/${queryArg.id}/members`,
        method: "DELETE",
        body: queryArg.groupMembersRemove,
      }),
    }),
    getInputPortsForGroup: build.query<
      GetInputPortsForGroupApiResponse,
      GetInputPortsForGroupApiArg
    >({
      query: (queryArg) => ({ url: `/api/v2/groups/${queryArg}/input_ports` }),
    }),
    requestInputPortsForGroup: build.mutation<
      RequestInputPortsForGroupApiResponse,
      RequestInputPortsForGroupApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/groups/${queryArg.id}/input_ports`,
        method: "POST",
        body: queryArg.requestInputPortsForIdentityRequest,
      }),
    }),
    cancelInputPortForGroup: build.mutation<
      CancelInputPortForGroupApiResponse,
      CancelInputPortForGroupApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/groups/${queryArg.id}/input_ports/${queryArg.outputPortId}/cancel`,
        method: "POST",
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type GetGroupsApiResponse =
  /** status 200 Successful Response */ GroupsGetResponse;
export type GetGroupsApiArg = void;
export type CreateGroupApiResponse =
  /** status 200 Successful Response */ GroupCreateResponse;
export type CreateGroupApiArg = GroupCreate;
export type GetGroupApiResponse =
  /** status 200 Successful Response */ GroupGet;
export type GetGroupApiArg = string;
export type UpdateGroupApiResponse =
  /** status 200 Successful Response */ GroupUpdateResponse;
export type UpdateGroupApiArg = {
  id: string;
  groupUpdate: GroupUpdate;
};
export type DeleteGroupApiResponse = unknown;
export type DeleteGroupApiArg = string;
export type CreateGroupsBatchApiResponse =
  /** status 200 Successful Response */ IdentityBatchCreateResponse;
export type CreateGroupsBatchApiArg = IdentityBatchCreateRequestGroupCreate;
export type DeleteGroupsBatchApiResponse = unknown;
export type DeleteGroupsBatchApiArg = IdentityBatchDeleteRequest;
export type GetGroupMembersApiResponse =
  /** status 200 Successful Response */ GroupMembershipsGetResponse;
export type GetGroupMembersApiArg = string;
export type AddGroupMembersApiResponse = unknown;
export type AddGroupMembersApiArg = {
  id: string;
  groupMembersAdd: GroupMembersAdd;
};
export type ReplaceGroupMembersApiResponse = unknown;
export type ReplaceGroupMembersApiArg = {
  id: string;
  groupMembersReplace: GroupMembersReplace;
};
export type RemoveGroupMembersApiResponse = unknown;
export type RemoveGroupMembersApiArg = {
  id: string;
  groupMembersRemove: GroupMembersRemove;
};
export type GetInputPortsForGroupApiResponse =
  /** status 200 Successful Response */ GetInputPortsForIdentityResponse;
export type GetInputPortsForGroupApiArg = string;
export type RequestInputPortsForGroupApiResponse =
  /** status 200 Successful Response */ RequestInputPortsForIdentityResponse;
export type RequestInputPortsForGroupApiArg = {
  id: string;
  requestInputPortsForIdentityRequest: RequestInputPortsForIdentityRequest;
};
export type CancelInputPortForGroupApiResponse =
  /** status 200 Successful Response */ CancelInputPortForIdentityResponse;
export type CancelInputPortForGroupApiArg = {
  id: string;
  outputPortId: string;
};
export type GroupGet = {
  id: string;
  external_id: string;
  display_name: string;
};
export type GroupsGetResponse = {
  groups: GroupGet[];
};
export type ValidationError = {
  loc: (string | number)[];
  msg: string;
  type: string;
  input?: any;
  ctx?: object;
};
export type HttpValidationError = {
  detail?: ValidationError[];
};
export type GroupCreateResponse = {
  id: string;
};
export type AppSharedSchemaNonEmptyStr3 = string;
export type GroupCreate = {
  external_id: AppSharedSchemaNonEmptyStr3;
  display_name: AppSharedSchemaNonEmptyStr3;
};
export type GroupUpdateResponse = {
  id: string;
};
export type GroupUpdate = {
  display_name: AppSharedSchemaNonEmptyStr3;
};
export type IdentityBatchCreateError = {
  item: any;
  errors: string[];
};
export type IdentityBatchCreateResponse = {
  ids: string[];
  errors: IdentityBatchCreateError[];
};
export type IdentityBatchCreateRequestGroupCreate = {
  items: {
    external_id: AppSharedSchemaNonEmptyStr3;
    display_name: AppSharedSchemaNonEmptyStr3;
  }[];
};
export type IdentityBatchDeleteRequest = {
  ids: string[];
};
export type GroupMemberIdentityGet = {
  id: string;
  type: IdentityType;
  external_id: string;
};
export type GroupMembershipGet = {
  group_id: string;
  member_identity_id: string;
  member: GroupMemberIdentityGet;
};
export type GroupMembershipsGetResponse = {
  members: GroupMembershipGet[];
};
export type GroupMembersAdd = {
  member_identity_ids: string[];
};
export type GroupMembersReplace = {
  member_identity_ids: string[];
};
export type GroupMembersRemove = {
  member_identity_ids: string[];
};
export type User = {
  id: string;
  email: string;
  external_id: string;
  first_name: string;
  last_name: string;
  has_seen_tour: boolean;
  deactivated_at?: string | null;
};
export type AccessMode = {
  id: string;
  name: string;
  description: string;
};
export type InputPortRequestBase = {
  id: string;
  justification: string;
  decision_note?: string | null;
  valid_from?: string | null;
  valid_until: string | null;
  access_duration_type: AccessDurationType;
  requested_duration_days?: number | null;
  requested_by: User;
  decided_by?: User | null;
  decision: InputPortRequestDecision;
  revoked_at?: string | null;
  revoked_by?: User | null;
  created_on: string;
  requested_on: string;
  access_mode?: AccessMode | null;
};
export type IdentityInputPort = {
  id: string;
  status: InputPortStatus;
  current_request: InputPortRequestBase;
  renewal_status?: RenewalStatus | null;
  output_port_id: string;
};
export type GetInputPortsForIdentityResponse = {
  input_ports: IdentityInputPort[];
};
export type RequestInputPortsForIdentityResponse = {
  input_port_ids: string[];
};
export type RequestInputPortsForAbstractDataProductRequestItem = {
  output_port_id: string;
  access_mode_id?: string | null;
};
export type RequestInputPortsForIdentityRequest = {
  output_ports: RequestInputPortsForAbstractDataProductRequestItem[];
  justification: string;
};
export type CancelInputPortForIdentityResponse = {
  input_port_id: string;
};
export enum IdentityType {
  User = "user",
  Group = "group",
  MachineUser = "machine_user",
}
export enum InputPortStatus {
  Pending = "pending",
  Approved = "approved",
  Denied = "denied",
  Expired = "expired",
  Revoked = "revoked",
  Cancelled = "cancelled",
}
export enum AccessDurationType {
  Permanent = "permanent",
  TimeBound = "time_bound",
}
export enum InputPortRequestDecision {
  Pending = "pending",
  Approved = "approved",
  Denied = "denied",
  Cancelled = "cancelled",
}
export enum RenewalStatus {
  Pending = "pending",
  Denied = "denied",
}
export const {
  useGetGroupsQuery,
  useLazyGetGroupsQuery,
  useCreateGroupMutation,
  useGetGroupQuery,
  useLazyGetGroupQuery,
  useUpdateGroupMutation,
  useDeleteGroupMutation,
  useCreateGroupsBatchMutation,
  useDeleteGroupsBatchMutation,
  useGetGroupMembersQuery,
  useLazyGetGroupMembersQuery,
  useAddGroupMembersMutation,
  useReplaceGroupMembersMutation,
  useRemoveGroupMembersMutation,
  useGetInputPortsForGroupQuery,
  useLazyGetInputPortsForGroupQuery,
  useRequestInputPortsForGroupMutation,
  useCancelInputPortForGroupMutation,
} = injectedRtkApi;
