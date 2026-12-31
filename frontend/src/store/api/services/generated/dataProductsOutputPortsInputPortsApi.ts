import { api } from "@/store/api/services/generated/dataProductsOutputPortsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    grantOutputPortAccess: build.mutation<
      GrantOutputPortAccessApiResponse,
      GrantOutputPortAccessApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/input_ports/grant`,
        method: "POST",
        body: queryArg.grantOutputPortAccessRequest,
      }),
    }),
    getInputPortsForOutputPort: build.query<
      GetInputPortsForOutputPortApiResponse,
      GetInputPortsForOutputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/input_ports/`,
      }),
    }),
    approveOutputPortAsInputPort: build.mutation<
      ApproveOutputPortAsInputPortApiResponse,
      ApproveOutputPortAsInputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/input_ports/approve`,
        method: "POST",
        body: queryArg.approveOutputPortAsInputPortRequest,
      }),
    }),
    denyOutputPortAsInputPort: build.mutation<
      DenyOutputPortAsInputPortApiResponse,
      DenyOutputPortAsInputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/input_ports/deny`,
        method: "POST",
        body: queryArg.denyOutputPortAsInputPortRequest,
      }),
    }),
    renewOutputPortAsInputPort: build.mutation<
      RenewOutputPortAsInputPortApiResponse,
      RenewOutputPortAsInputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/input_ports/renew`,
        method: "POST",
        body: queryArg.renewOutputPortAsInputPortRequest,
      }),
    }),
    revokeOutputPortAsInputPort: build.mutation<
      RevokeOutputPortAsInputPortApiResponse,
      RevokeOutputPortAsInputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/input_ports/revoke`,
        method: "POST",
        body: queryArg.revokeOutputPortAsInputPortRequest,
      }),
    }),
    removeOutputPortAsInputPort: build.mutation<
      RemoveOutputPortAsInputPortApiResponse,
      RemoveOutputPortAsInputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/input_ports/remove`,
        method: "POST",
        body: queryArg.removeOutputPortAsInputPortRequest,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type GrantOutputPortAccessApiResponse =
  /** status 200 Successful Response */ any;
export type GrantOutputPortAccessApiArg = {
  dataProductId: string;
  outputPortId: string;
  grantOutputPortAccessRequest: GrantOutputPortAccessRequest;
};
export type GetInputPortsForOutputPortApiResponse =
  /** status 200 Successful Response */ GetInputPortsForOutputPortResponse;
export type GetInputPortsForOutputPortApiArg = {
  dataProductId: string;
  outputPortId: string;
};
export type ApproveOutputPortAsInputPortApiResponse =
  /** status 200 Successful Response */ any;
export type ApproveOutputPortAsInputPortApiArg = {
  dataProductId: string;
  outputPortId: string;
  approveOutputPortAsInputPortRequest: ApproveOutputPortAsInputPortRequest;
};
export type DenyOutputPortAsInputPortApiResponse =
  /** status 200 Successful Response */ any;
export type DenyOutputPortAsInputPortApiArg = {
  dataProductId: string;
  outputPortId: string;
  denyOutputPortAsInputPortRequest: DenyOutputPortAsInputPortRequest;
};
export type RenewOutputPortAsInputPortApiResponse =
  /** status 200 Successful Response */ any;
export type RenewOutputPortAsInputPortApiArg = {
  dataProductId: string;
  outputPortId: string;
  renewOutputPortAsInputPortRequest: RenewOutputPortAsInputPortRequest;
};
export type RevokeOutputPortAsInputPortApiResponse =
  /** status 200 Successful Response */ any;
export type RevokeOutputPortAsInputPortApiArg = {
  dataProductId: string;
  outputPortId: string;
  revokeOutputPortAsInputPortRequest: RevokeOutputPortAsInputPortRequest;
};
export type RemoveOutputPortAsInputPortApiResponse =
  /** status 200 Successful Response */ any;
export type RemoveOutputPortAsInputPortApiArg = {
  dataProductId: string;
  outputPortId: string;
  removeOutputPortAsInputPortRequest: RemoveOutputPortAsInputPortRequest;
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
export type GrantOutputPortAccessRequest = {
  consuming_abstract_data_product_id?: string | null;
  consuming_identity_id?: string | null;
  justification: string;
  access_mode_id?: string | null;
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
export type AbstractDataProductInfo = {
  name: string;
  namespace: string;
  abstract_data_product_type: AbstractDataProductType;
  is_redacted: boolean;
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
export type OutputPortInputPort = {
  id: string;
  status: InputPortStatus;
  current_request: InputPortRequestBase;
  renewal_status?: RenewalStatus | null;
  consumer_type: InputPortConsumerType;
  consuming_abstract_data_product_id?: string | null;
  consuming_abstract_data_product?: AbstractDataProductInfo | null;
  consuming_identity_id?: string | null;
  consuming_identity?: IdentityGet | null;
};
export type GetInputPortsForOutputPortResponse = {
  input_ports: OutputPortInputPort[];
};
export type ApproveOutputPortAsInputPortRequest = {
  consuming_data_product_id?: string | null;
  consuming_identity_id?: string | null;
  decision_note?: string | null;
};
export type DenyOutputPortAsInputPortRequest = {
  consuming_data_product_id?: string | null;
  consuming_identity_id?: string | null;
  decision_note: string;
};
export type RenewOutputPortAsInputPortRequest = {
  consuming_data_product_id?: string | null;
  consuming_identity_id?: string | null;
};
export type RevokeOutputPortAsInputPortRequest = {
  consuming_data_product_id?: string | null;
  consuming_identity_id?: string | null;
};
export type RemoveOutputPortAsInputPortRequest = {
  consuming_data_product_id: string;
};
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
export enum InputPortConsumerType {
  Identity = "identity",
  AbstractDataProduct = "abstract_data_product",
}
export enum AbstractDataProductType {
  Unknown = "unknown",
  DataProducts = "data_products",
  Explorations = "explorations",
}
export const {
  useGrantOutputPortAccessMutation,
  useGetInputPortsForOutputPortQuery,
  useLazyGetInputPortsForOutputPortQuery,
  useApproveOutputPortAsInputPortMutation,
  useDenyOutputPortAsInputPortMutation,
  useRenewOutputPortAsInputPortMutation,
  useRevokeOutputPortAsInputPortMutation,
  useRemoveOutputPortAsInputPortMutation,
} = injectedRtkApi;
