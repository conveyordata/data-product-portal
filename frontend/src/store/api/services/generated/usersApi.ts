import { api } from "@/store/api/services/generated/authorizationRolesApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    getUsers: build.query<GetUsersApiResponse, GetUsersApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/users`,
        params: {
          include_deactivated: queryArg,
        },
      }),
    }),
    createUser: build.mutation<CreateUserApiResponse, CreateUserApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/users`,
        method: "POST",
        body: queryArg,
      }),
    }),
    createUsersBatch: build.mutation<
      CreateUsersBatchApiResponse,
      CreateUsersBatchApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/users/batch`,
        method: "POST",
        body: queryArg,
      }),
    }),
    removeUsersBatch: build.mutation<
      RemoveUsersBatchApiResponse,
      RemoveUsersBatchApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/users/batch`,
        method: "DELETE",
        body: queryArg,
      }),
    }),
    getCurrentUser: build.query<
      GetCurrentUserApiResponse,
      GetCurrentUserApiArg
    >({
      query: () => ({ url: `/api/v2/users/current` }),
    }),
    getCurrentUserGroups: build.query<
      GetCurrentUserGroupsApiResponse,
      GetCurrentUserGroupsApiArg
    >({
      query: () => ({ url: `/api/v2/users/current/groups` }),
    }),
    getUserRequests: build.query<
      GetUserRequestsApiResponse,
      GetUserRequestsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/users/current/my_requests`,
        params: {
          hide_old_inactive: queryArg,
        },
      }),
    }),
    getUserPendingActions: build.query<
      GetUserPendingActionsApiResponse,
      GetUserPendingActionsApiArg
    >({
      query: () => ({ url: `/api/v2/users/current/pending_actions` }),
    }),
    markTourAsSeen: build.mutation<
      MarkTourAsSeenApiResponse,
      MarkTourAsSeenApiArg
    >({
      query: () => ({ url: `/api/v2/users/current/seen_tour`, method: "POST" }),
    }),
    getUserGroups: build.query<GetUserGroupsApiResponse, GetUserGroupsApiArg>({
      query: (queryArg) => ({ url: `/api/v2/users/${queryArg}/groups` }),
    }),
    removeUser: build.mutation<RemoveUserApiResponse, RemoveUserApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/users/${queryArg}`,
        method: "DELETE",
      }),
    }),
    reactivateUser: build.mutation<
      ReactivateUserApiResponse,
      ReactivateUserApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/users/${queryArg}/reactivate`,
        method: "POST",
      }),
    }),
    getInputPortsForUser: build.query<
      GetInputPortsForUserApiResponse,
      GetInputPortsForUserApiArg
    >({
      query: (queryArg) => ({ url: `/api/v2/users/${queryArg}/input_ports` }),
    }),
    requestInputPortsForUser: build.mutation<
      RequestInputPortsForUserApiResponse,
      RequestInputPortsForUserApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/users/${queryArg.id}/input_ports`,
        method: "POST",
        body: queryArg.requestInputPortsForIdentityRequest,
      }),
    }),
    cancelInputPortForUser: build.mutation<
      CancelInputPortForUserApiResponse,
      CancelInputPortForUserApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/users/${queryArg.id}/input_ports/${queryArg.outputPortId}/cancel`,
        method: "POST",
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type GetUsersApiResponse =
  /** status 200 Successful Response */ GetUsersResponse;
export type GetUsersApiArg =
  /** Also return deactivated users */ boolean | undefined;
export type CreateUserApiResponse =
  /** status 200 User successfully created */ UserCreateResponse;
export type CreateUserApiArg = UserCreate;
export type CreateUsersBatchApiResponse =
  /** status 200 Successful Response */ IdentityBatchCreateResponse;
export type CreateUsersBatchApiArg = IdentityBatchCreateRequestUserCreate;
export type RemoveUsersBatchApiResponse = unknown;
export type RemoveUsersBatchApiArg = IdentityBatchDeleteRequest;
export type GetCurrentUserApiResponse =
  /** status 200 Successful Response */ User;
export type GetCurrentUserApiArg = void;
export type GetCurrentUserGroupsApiResponse =
  /** status 200 Successful Response */ GroupsGetResponse;
export type GetCurrentUserGroupsApiArg = void;
export type GetUserRequestsApiResponse =
  /** status 200 Successful Response */ MyRequestsResponse;
export type GetUserRequestsApiArg =
  /** Filter out inactive requests older than 30 days */ boolean | undefined;
export type GetUserPendingActionsApiResponse =
  /** status 200 Successful Response */ PendingActionResponse;
export type GetUserPendingActionsApiArg = void;
export type MarkTourAsSeenApiResponse =
  /** status 200 Successful Response */ any;
export type MarkTourAsSeenApiArg = void;
export type GetUserGroupsApiResponse =
  /** status 200 Successful Response */ GroupsGetResponse;
export type GetUserGroupsApiArg = string;
export type RemoveUserApiResponse = /** status 200 Successful Response */ any;
export type RemoveUserApiArg = string;
export type ReactivateUserApiResponse =
  /** status 200 Successful Response */ any;
export type ReactivateUserApiArg = string;
export type GetInputPortsForUserApiResponse =
  /** status 200 Successful Response */ GetInputPortsForIdentityResponse;
export type GetInputPortsForUserApiArg = string;
export type RequestInputPortsForUserApiResponse =
  /** status 200 Successful Response */ RequestInputPortsForIdentityResponse;
export type RequestInputPortsForUserApiArg = {
  id: string;
  requestInputPortsForIdentityRequest: RequestInputPortsForIdentityRequest;
};
export type CancelInputPortForUserApiResponse =
  /** status 200 Successful Response */ CancelInputPortForIdentityResponse;
export type CancelInputPortForUserApiArg = {
  id: string;
  outputPortId: string;
};
export type GroupIdentity = {
  id: string;
  external_id: string;
  display_name: string;
  type: "group";
};
export type MachineUserIdentity = {
  id: string;
  external_id: string;
  display_name: string;
  type: "machine_user";
};
export type UserIdentity = {
  id: string;
  email: string;
  external_id: string;
  first_name: string;
  last_name: string;
  has_seen_tour: boolean;
  deactivated_at?: string | null;
  type: "user";
};
export type IdentityGet =
  | ({
      type: "group";
    } & GroupIdentity)
  | ({
      type: "machine_user";
    } & MachineUserIdentity)
  | ({
      type: "user";
    } & UserIdentity);
export type Scope = "dataset" | "data_product" | "domain" | "global";
export type AuthorizationAction =
  | 101
  | 103
  | 104
  | 105
  | 106
  | 107
  | 109
  | 110
  | 111
  | 112
  | 113
  | 114
  | 115
  | 116
  | 201
  | 202
  | 203
  | 102
  | 108
  | 301
  | 302
  | 303
  | 304
  | 305
  | 306
  | 307
  | 308
  | 309
  | 310
  | 311
  | 312
  | 313
  | 314
  | 315
  | 316
  | 401
  | 402
  | 403
  | 404
  | 405
  | 406
  | 407
  | 408
  | 411
  | 412
  | 413
  | 414
  | 415
  | 416
  | 901
  | 902;
export type Prototype = 0 | 1 | 2;
export type Role = {
  name: string;
  scope: Scope;
  description: string;
  permissions: AuthorizationAction[];
  id: string;
  prototype: Prototype;
};
export type DecisionStatus = "approved" | "pending" | "denied";
export type User = {
  id: string;
  email: string;
  external_id: string;
  first_name: string;
  last_name: string;
  has_seen_tour: boolean;
  deactivated_at?: string | null;
};
export type GlobalRoleAssignmentResponse = {
  id: string;
  identity: IdentityGet;
  role: Role;
  decision: DecisionStatus;
  requested_on: string | null;
  requested_by: User | null;
  decided_on: string | null;
  decided_by: User | null;
};
export type UsersGet = {
  id: string;
  email: string;
  external_id: string;
  first_name: string;
  last_name: string;
  has_seen_tour: boolean;
  deactivated_at?: string | null;
  global_role: GlobalRoleAssignmentResponse | null;
};
export type GetUsersResponse = {
  users: UsersGet[];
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
export type UserCreateResponse = {
  id: string;
};
export type UserCreate = {
  email: string;
  external_id: string;
  first_name: string;
  last_name: string;
};
export type IdentityBatchCreateError = {
  item: any;
  errors: string[];
};
export type IdentityBatchCreateResponse = {
  ids: string[];
  errors: IdentityBatchCreateError[];
};
export type IdentityBatchCreateRequestUserCreate = {
  items: {
    email: string;
    external_id: string;
    first_name: string;
    last_name: string;
  }[];
};
export type IdentityBatchDeleteRequest = {
  ids: string[];
};
export type GroupGet = {
  id: string;
  external_id: string;
  display_name: string;
};
export type GroupsGetResponse = {
  groups: GroupGet[];
};
export type AccessDurationType = "permanent" | "time_bound";
export type InputPortRequestDecision =
  "pending" | "approved" | "denied" | "cancelled";
export type AccessMode = {
  id: string;
  name: string;
  description: string;
};
export type InputPortConsumerType = "identity" | "abstract_data_product";
export type AbstractDataProductType =
  "unknown" | "data_products" | "explorations";
export type AbstractDataProductInfo = {
  name: string;
  namespace: string;
  abstract_data_product_type: AbstractDataProductType;
  is_redacted: boolean;
};
export type OutputPortStatus = "pending" | "active" | "archived";
export type OutputPortAccessFunction =
  "restricted" | "private" | "unrestricted";
export type OutputPortAccessType = {
  id: string;
  name: string;
  access_function: OutputPortAccessFunction;
};
export type Tag = {
  id: string;
  value: string;
};
export type OutputPort = {
  id: string;
  name: string;
  namespace: string;
  description: string;
  status: OutputPortStatus;
  access_type: OutputPortAccessType;
  data_product_id: string;
  tags: Tag[];
  access_modes: AccessMode[];
};
export type RenewalStatus = "pending" | "denied";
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
export type UserInputPort = {
  id: string;
  consumer_type: InputPortConsumerType;
  consuming_abstract_data_product_id?: string | null;
  consuming_abstract_data_product?: AbstractDataProductInfo | null;
  consuming_identity_id?: string | null;
  consuming_identity?: IdentityGet | null;
  output_port_id: string;
  output_port: OutputPort;
  renewal_status?: RenewalStatus | null;
  current_request: InputPortRequestBase;
};
export type InputPortRequest = {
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
  request_type?: "InputPort";
  input_port: UserInputPort;
};
export type AbstractDataProductStatus =
  "pending" | "active" | "archived" | "deleting";
export type DataProductIconKey =
  | "reporting"
  | "processing"
  | "exploration"
  | "ingestion"
  | "machine_learning"
  | "analytics"
  | "default";
export type DataProductType = {
  id: string;
  name: string;
  description: string;
  icon_key: DataProductIconKey;
};
export type DataProduct = {
  id: string;
  name: string;
  namespace: string;
  description: string;
  status: AbstractDataProductStatus;
  type: DataProductType;
};
export type DataProductRoleAssignmentRequest = {
  id: string;
  data_product: DataProduct;
  identity: IdentityGet;
  role: Role | null;
  decision: DecisionStatus;
  requested_on: string | null;
  requested_by: User | null;
  decided_on: string | null;
  decided_by: User | null;
  request_type?: "DataProductRoleAssignment";
};
export type MyRequestsResponse = {
  my_requests: (InputPortRequest | DataProductRoleAssignmentRequest)[];
};
export type PendingActionResponse = {
  pending_actions: (InputPortRequest | DataProductRoleAssignmentRequest)[];
};
export type InputPortStatus =
  "pending" | "approved" | "denied" | "expired" | "revoked" | "cancelled";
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
export const {
  useGetUsersQuery,
  useLazyGetUsersQuery,
  useCreateUserMutation,
  useCreateUsersBatchMutation,
  useRemoveUsersBatchMutation,
  useGetCurrentUserQuery,
  useLazyGetCurrentUserQuery,
  useGetCurrentUserGroupsQuery,
  useLazyGetCurrentUserGroupsQuery,
  useGetUserRequestsQuery,
  useLazyGetUserRequestsQuery,
  useGetUserPendingActionsQuery,
  useLazyGetUserPendingActionsQuery,
  useMarkTourAsSeenMutation,
  useGetUserGroupsQuery,
  useLazyGetUserGroupsQuery,
  useRemoveUserMutation,
  useReactivateUserMutation,
  useGetInputPortsForUserQuery,
  useLazyGetInputPortsForUserQuery,
  useRequestInputPortsForUserMutation,
  useCancelInputPortForUserMutation,
} = injectedRtkApi;
