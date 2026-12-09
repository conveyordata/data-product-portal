import { api } from "@/store/api/services/generated/authorizationApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    createGlobalRoleAssignment: build.mutation<
      CreateGlobalRoleAssignmentApiResponse,
      CreateGlobalRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/global`,
        method: "POST",
        body: queryArg,
      }),
    }),
    listGlobalRoleAssignments: build.query<
      ListGlobalRoleAssignmentsApiResponse,
      ListGlobalRoleAssignmentsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/global`,
        params: {
          identity_id: queryArg.identityId,
          role_id: queryArg.roleId,
        },
      }),
    }),
    deleteGlobalRoleAssignment: build.mutation<
      DeleteGlobalRoleAssignmentApiResponse,
      DeleteGlobalRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/global/${queryArg}`,
        method: "DELETE",
      }),
    }),
    decideGlobalRoleAssignment: build.mutation<
      DecideGlobalRoleAssignmentApiResponse,
      DecideGlobalRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/global/${queryArg.id}/decide`,
        method: "POST",
        body: queryArg.decideGlobalRoleAssignment,
      }),
    }),
    modifyGlobalRoleAssignment: build.mutation<
      ModifyGlobalRoleAssignmentApiResponse,
      ModifyGlobalRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/global/${queryArg.id}/role`,
        method: "PUT",
        body: queryArg.modifyGlobalRoleAssignment,
      }),
    }),
    listDomainRoleAssignments: build.query<
      ListDomainRoleAssignmentsApiResponse,
      ListDomainRoleAssignmentsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/domain`,
        params: {
          domain_id: queryArg.domainId,
          identity_id: queryArg.identityId,
          role_id: queryArg.roleId,
        },
      }),
    }),
    createDomainRoleAssignment: build.mutation<
      CreateDomainRoleAssignmentApiResponse,
      CreateDomainRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/domain`,
        method: "POST",
        body: queryArg,
      }),
    }),
    modifyDomainRoleAssignment: build.mutation<
      ModifyDomainRoleAssignmentApiResponse,
      ModifyDomainRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/domain/${queryArg.id}`,
        method: "PUT",
        body: queryArg.modifyDomainRoleAssignment,
      }),
    }),
    deleteDomainRoleAssignment: build.mutation<
      DeleteDomainRoleAssignmentApiResponse,
      DeleteDomainRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/domain/${queryArg}`,
        method: "DELETE",
      }),
    }),
    deleteDataProductRoleAssignment: build.mutation<
      DeleteDataProductRoleAssignmentApiResponse,
      DeleteDataProductRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/data_product/${queryArg}`,
        method: "DELETE",
      }),
    }),
    modifyDataProductRoleAssignment: build.mutation<
      ModifyDataProductRoleAssignmentApiResponse,
      ModifyDataProductRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/data_product/${queryArg.id}`,
        method: "PUT",
        body: queryArg.modifyDataProductRoleAssignment,
      }),
    }),
    listDataProductRoleAssignments: build.query<
      ListDataProductRoleAssignmentsApiResponse,
      ListDataProductRoleAssignmentsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/data_product`,
        params: {
          data_product_id: queryArg.dataProductId,
          identity_id: queryArg.identityId,
          role_id: queryArg.roleId,
          decision: queryArg.decision,
        },
      }),
    }),
    createDataProductRoleAssignment: build.mutation<
      CreateDataProductRoleAssignmentApiResponse,
      CreateDataProductRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/data_product`,
        method: "POST",
        body: queryArg,
      }),
    }),
    requestDataProductRoleAssignment: build.mutation<
      RequestDataProductRoleAssignmentApiResponse,
      RequestDataProductRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/data_product/request`,
        method: "POST",
        body: queryArg,
      }),
    }),
    decideDataProductRoleAssignment: build.mutation<
      DecideDataProductRoleAssignmentApiResponse,
      DecideDataProductRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/data_product/${queryArg.id}/decide`,
        method: "POST",
        body: queryArg.decideDataProductRoleAssignment,
      }),
    }),
    deleteOutputPortRoleAssignment: build.mutation<
      DeleteOutputPortRoleAssignmentApiResponse,
      DeleteOutputPortRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/output_port/${queryArg}`,
        method: "DELETE",
      }),
    }),
    modifyOutputPortRoleAssignment: build.mutation<
      ModifyOutputPortRoleAssignmentApiResponse,
      ModifyOutputPortRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/output_port/${queryArg.id}`,
        method: "PUT",
        body: queryArg.modifyOutputPortRoleAssignment,
      }),
    }),
    listOutputPortRoleAssignments: build.query<
      ListOutputPortRoleAssignmentsApiResponse,
      ListOutputPortRoleAssignmentsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/output_port`,
        params: {
          output_port_id: queryArg.outputPortId,
          user_id: queryArg.userId,
          role_id: queryArg.roleId,
          decision: queryArg.decision,
        },
      }),
    }),
    createOutputPortRoleAssignment: build.mutation<
      CreateOutputPortRoleAssignmentApiResponse,
      CreateOutputPortRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/output_port`,
        method: "POST",
        body: queryArg,
      }),
    }),
    requestOutputPortRoleAssignment: build.mutation<
      RequestOutputPortRoleAssignmentApiResponse,
      RequestOutputPortRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/output_port/request`,
        method: "POST",
        body: queryArg,
      }),
    }),
    decideOutputPortRoleAssignment: build.mutation<
      DecideOutputPortRoleAssignmentApiResponse,
      DecideOutputPortRoleAssignmentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/authz/role_assignments/output_port/${queryArg.id}/decide`,
        method: "POST",
        body: queryArg.decideOutputPortRoleAssignment,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type CreateGlobalRoleAssignmentApiResponse =
  /** status 200 Successful Response */ GlobalRoleAssignmentResponse;
export type CreateGlobalRoleAssignmentApiArg = CreateGlobalRoleAssignment;
export type ListGlobalRoleAssignmentsApiResponse =
  /** status 200 Successful Response */ ListGlobalRoleAssignmentsResponse;
export type ListGlobalRoleAssignmentsApiArg = {
  identityId?: string;
  roleId?: string;
};
export type DeleteGlobalRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DeleteGlobalRoleAssignmentResponse;
export type DeleteGlobalRoleAssignmentApiArg = string;
export type DecideGlobalRoleAssignmentApiResponse =
  /** status 200 Successful Response */ GlobalRoleAssignmentResponse;
export type DecideGlobalRoleAssignmentApiArg = {
  id: string;
  decideGlobalRoleAssignment: DecideGlobalRoleAssignment;
};
export type ModifyGlobalRoleAssignmentApiResponse =
  /** status 200 Successful Response */ GlobalRoleAssignmentResponse;
export type ModifyGlobalRoleAssignmentApiArg = {
  id: string;
  modifyGlobalRoleAssignment: ModifyGlobalRoleAssignment;
};
export type ListDomainRoleAssignmentsApiResponse =
  /** status 200 Successful Response */ ListDomainRoleAssignmentsResponse;
export type ListDomainRoleAssignmentsApiArg = {
  domainId?: string;
  identityId?: string;
  roleId?: string;
};
export type CreateDomainRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DomainRoleAssignmentResponse;
export type CreateDomainRoleAssignmentApiArg = CreateDomainRoleAssignment;
export type ModifyDomainRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DomainRoleAssignmentResponse;
export type ModifyDomainRoleAssignmentApiArg = {
  id: string;
  modifyDomainRoleAssignment: ModifyDomainRoleAssignment;
};
export type DeleteDomainRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DeleteDomainRoleAssignmentResponse;
export type DeleteDomainRoleAssignmentApiArg = string;
export type DeleteDataProductRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DeleteDataProductRoleAssignmentResponse;
export type DeleteDataProductRoleAssignmentApiArg = string;
export type ModifyDataProductRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DataProductRoleAssignmentResponse;
export type ModifyDataProductRoleAssignmentApiArg = {
  id: string;
  modifyDataProductRoleAssignment: ModifyDataProductRoleAssignment;
};
export type ListDataProductRoleAssignmentsApiResponse =
  /** status 200 Successful Response */ ListDataProductRoleAssignmentsResponse;
export type ListDataProductRoleAssignmentsApiArg = {
  dataProductId?: string;
  identityId?: string;
  roleId?: string;
  decision?: DecisionStatus;
};
export type CreateDataProductRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DataProductRoleAssignmentResponse;
export type CreateDataProductRoleAssignmentApiArg =
  CreateDataProductRoleAssignment;
export type RequestDataProductRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DataProductRoleAssignmentResponse;
export type RequestDataProductRoleAssignmentApiArg =
  RequestDataProductRoleAssignment;
export type DecideDataProductRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DataProductRoleAssignmentResponse;
export type DecideDataProductRoleAssignmentApiArg = {
  id: string;
  decideDataProductRoleAssignment: DecideDataProductRoleAssignment;
};
export type DeleteOutputPortRoleAssignmentApiResponse =
  /** status 200 Successful Response */ DeleteOutputPortRoleAssignmentResponse;
export type DeleteOutputPortRoleAssignmentApiArg = string;
export type ModifyOutputPortRoleAssignmentApiResponse =
  /** status 200 Successful Response */ OutputPortRoleAssignmentResponse;
export type ModifyOutputPortRoleAssignmentApiArg = {
  id: string;
  modifyOutputPortRoleAssignment: ModifyOutputPortRoleAssignment;
};
export type ListOutputPortRoleAssignmentsApiResponse =
  /** status 200 Successful Response */ ListOutputPortRoleAssignmentsResponse;
export type ListOutputPortRoleAssignmentsApiArg = {
  outputPortId?: string;
  userId?: string;
  roleId?: string;
  decision?: DecisionStatus;
};
export type CreateOutputPortRoleAssignmentApiResponse =
  /** status 200 Successful Response */ OutputPortRoleAssignmentResponse;
export type CreateOutputPortRoleAssignmentApiArg =
  CreateOutputPortRoleAssignment;
export type RequestOutputPortRoleAssignmentApiResponse =
  /** status 200 Successful Response */ OutputPortRoleAssignmentResponse;
export type RequestOutputPortRoleAssignmentApiArg =
  RequestOutputPortRoleAssignment;
export type DecideOutputPortRoleAssignmentApiResponse =
  /** status 200 Successful Response */ OutputPortRoleAssignmentResponse;
export type DecideOutputPortRoleAssignmentApiArg = {
  id: string;
  decideOutputPortRoleAssignment: DecideOutputPortRoleAssignment;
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
  | 102
  | 103
  | 104
  | 105
  | 106
  | 107
  | 108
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
  | 204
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
  | 409
  | 410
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
export type CreateGlobalRoleAssignment = {
  identity_id: string;
  role_id: string;
};
export type ListGlobalRoleAssignmentsResponse = {
  role_assignments: GlobalRoleAssignmentResponse[];
};
export type DeleteGlobalRoleAssignmentResponse = {
  id: string;
};
export type DecideGlobalRoleAssignment = {
  decision: DecisionStatus;
};
export type ModifyGlobalRoleAssignment = {
  role_id: string;
};
export type Domain = {
  id: string;
  name: string;
  namespace: string;
  description: string;
};
export type DomainRoleAssignmentResponse = {
  id: string;
  domain: Domain;
  identity: IdentityGet;
  role: Role;
};
export type ListDomainRoleAssignmentsResponse = {
  role_assignments: DomainRoleAssignmentResponse[];
};
export type CreateDomainRoleAssignment = {
  domain_id: string;
  identity_id: string;
  role_id: string;
};
export type ModifyDomainRoleAssignment = {
  role_id: string;
};
export type DeleteDomainRoleAssignmentResponse = {
  id: string;
  domain_id: string;
};
export type DeleteDataProductRoleAssignmentResponse = {
  id: string;
  data_product_id: string;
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
export type DataProductRoleAssignmentResponse = {
  id: string;
  data_product: DataProduct;
  identity: IdentityGet;
  role: Role | null;
  decision: DecisionStatus;
  requested_on: string | null;
  requested_by: User | null;
  decided_on: string | null;
  decided_by: User | null;
};
export type ModifyDataProductRoleAssignment = {
  role_id: string;
};
export type ListDataProductRoleAssignmentsResponse = {
  role_assignments: DataProductRoleAssignmentResponse[];
};
export type CreateDataProductRoleAssignment = {
  identity_id: string;
  role_id: string;
  data_product_id: string;
};
export type RequestDataProductRoleAssignment = {
  identity_id: string;
  role_id: string;
  data_product_id: string;
};
export type DecideDataProductRoleAssignment = {
  decision: DecisionStatus;
};
export type DeleteOutputPortRoleAssignmentResponse = {
  id: string;
  output_port_id: string;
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
export type AccessMode = {
  id: string;
  name: string;
  description: string;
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
export type OutputPortRoleAssignmentResponse = {
  id: string;
  output_port: OutputPort;
  user: User;
  role: Role | null;
  decision: DecisionStatus;
  requested_on: string | null;
  requested_by: User | null;
  decided_on: string | null;
  decided_by: User | null;
};
export type ModifyOutputPortRoleAssignment = {
  role_id: string;
};
export type ListOutputPortRoleAssignmentsResponse = {
  role_assignments: OutputPortRoleAssignmentResponse[];
};
export type CreateOutputPortRoleAssignment = {
  user_id: string;
  role_id: string;
  output_port_id: string;
};
export type RequestOutputPortRoleAssignment = {
  user_id: string;
  role_id: string;
  output_port_id: string;
};
export type DecideOutputPortRoleAssignment = {
  decision: DecisionStatus;
};
export const {
  useCreateGlobalRoleAssignmentMutation,
  useListGlobalRoleAssignmentsQuery,
  useLazyListGlobalRoleAssignmentsQuery,
  useDeleteGlobalRoleAssignmentMutation,
  useDecideGlobalRoleAssignmentMutation,
  useModifyGlobalRoleAssignmentMutation,
  useListDomainRoleAssignmentsQuery,
  useLazyListDomainRoleAssignmentsQuery,
  useCreateDomainRoleAssignmentMutation,
  useModifyDomainRoleAssignmentMutation,
  useDeleteDomainRoleAssignmentMutation,
  useDeleteDataProductRoleAssignmentMutation,
  useModifyDataProductRoleAssignmentMutation,
  useListDataProductRoleAssignmentsQuery,
  useLazyListDataProductRoleAssignmentsQuery,
  useCreateDataProductRoleAssignmentMutation,
  useRequestDataProductRoleAssignmentMutation,
  useDecideDataProductRoleAssignmentMutation,
  useDeleteOutputPortRoleAssignmentMutation,
  useModifyOutputPortRoleAssignmentMutation,
  useListOutputPortRoleAssignmentsQuery,
  useLazyListOutputPortRoleAssignmentsQuery,
  useCreateOutputPortRoleAssignmentMutation,
  useRequestOutputPortRoleAssignmentMutation,
  useDecideOutputPortRoleAssignmentMutation,
} = injectedRtkApi;
