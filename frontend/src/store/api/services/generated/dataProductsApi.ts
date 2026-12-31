import { api } from "@/store/api/services/generated/pluginsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    createDataProduct: build.mutation<
      CreateDataProductApiResponse,
      CreateDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products`,
        method: "POST",
        body: queryArg,
      }),
    }),
    getDataProducts: build.query<
      GetDataProductsApiResponse,
      GetDataProductsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products`,
        params: {
          assignment_filter: queryArg,
        },
      }),
    }),
    removeDataProduct: build.mutation<
      RemoveDataProductApiResponse,
      RemoveDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}`,
        method: "DELETE",
      }),
    }),
    updateDataProduct: build.mutation<
      UpdateDataProductApiResponse,
      UpdateDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}`,
        method: "PUT",
        body: queryArg.dataProductUpdate,
      }),
    }),
    getDataProduct: build.query<
      GetDataProductApiResponse,
      GetDataProductApiArg
    >({
      query: (queryArg) => ({ url: `/api/v2/data_products/${queryArg}` }),
    }),
    addDataProductFinalizer: build.mutation<
      AddDataProductFinalizerApiResponse,
      AddDataProductFinalizerApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/finalizers`,
        method: "POST",
        body: queryArg.finalizerRequest,
      }),
    }),
    removeDataProductFinalizer: build.mutation<
      RemoveDataProductFinalizerApiResponse,
      RemoveDataProductFinalizerApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/finalizers/${queryArg.finalizer}`,
        method: "DELETE",
      }),
    }),
    updateDataProductDomain: build.mutation<
      UpdateDataProductDomainApiResponse,
      UpdateDataProductDomainApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/domain`,
        method: "PUT",
        body: queryArg.dataProductDomainUpdate,
      }),
    }),
    updateDataProductAbout: build.mutation<
      UpdateDataProductAboutApiResponse,
      UpdateDataProductAboutApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/about`,
        method: "PUT",
        body: queryArg.dataProductAboutUpdate,
      }),
    }),
    updateDataProductStatus: build.mutation<
      UpdateDataProductStatusApiResponse,
      UpdateDataProductStatusApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/status`,
        method: "PUT",
        body: queryArg.dataProductStatusUpdate,
      }),
    }),
    updateDataProductUsage: build.mutation<
      UpdateDataProductUsageApiResponse,
      UpdateDataProductUsageApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/usage`,
        method: "PUT",
        body: queryArg.dataProductUsageUpdate,
      }),
    }),
    getDataProductGraphData: build.query<
      GetDataProductGraphDataApiResponse,
      GetDataProductGraphDataApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/graph`,
        params: {
          level: queryArg.level,
        },
      }),
    }),
    setValueForDataProduct: build.mutation<
      SetValueForDataProductApiResponse,
      SetValueForDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/settings/${queryArg.settingId}`,
        method: "POST",
        params: {
          value: queryArg.value,
        },
      }),
    }),
    requestInputPortsForDataProduct: build.mutation<
      RequestInputPortsForDataProductApiResponse,
      RequestInputPortsForDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/input_ports`,
        method: "POST",
        body: queryArg.requestInputPortsForDataProductRequest,
      }),
    }),
    getDataProductInputPorts: build.query<
      GetDataProductInputPortsApiResponse,
      GetDataProductInputPortsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}/input_ports`,
      }),
    }),
    renewInputPortForDataProduct: build.mutation<
      RenewInputPortForDataProductApiResponse,
      RenewInputPortForDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/input_ports/${queryArg.outputPortId}/renew`,
        method: "POST",
      }),
    }),
    revokeInputPortForDataProduct: build.mutation<
      RevokeInputPortForDataProductApiResponse,
      RevokeInputPortForDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/input_ports/${queryArg.outputPortId}/revoke`,
        method: "POST",
      }),
    }),
    getDataProductEventHistory: build.query<
      GetDataProductEventHistoryApiResponse,
      GetDataProductEventHistoryApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}/history`,
      }),
    }),
    getDataProductRolledUpTags: build.query<
      GetDataProductRolledUpTagsApiResponse,
      GetDataProductRolledUpTagsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}/rolled_up_tags`,
      }),
    }),
    cancelInputPortForDataProduct: build.mutation<
      CancelInputPortForDataProductApiResponse,
      CancelInputPortForDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/input_ports/${queryArg.outputPortId}/cancel`,
        method: "POST",
      }),
    }),
    removeInputPortForDataProduct: build.mutation<
      RemoveInputPortForDataProductApiResponse,
      RemoveInputPortForDataProductApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/input_ports/${queryArg.outputPortId}`,
        method: "DELETE",
      }),
    }),
    getDataProductSettings: build.query<
      GetDataProductSettingsApiResponse,
      GetDataProductSettingsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}/settings`,
      }),
    }),
    getGovernance: build.query<GetGovernanceApiResponse, GetGovernanceApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}/computational_governance`,
      }),
    }),
    getGovernanceHistory: build.query<
      GetGovernanceHistoryApiResponse,
      GetGovernanceHistoryApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.id}/computational_governance/history`,
        params: {
          since: queryArg.since,
          until: queryArg.until,
        },
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type CreateDataProductApiResponse =
  /** status 200 Successful Response */ CreateDataProductResponse;
export type CreateDataProductApiArg = DataProductCreate;
export type GetDataProductsApiResponse =
  /** status 200 Successful Response */ GetDataProductsResponse;
export type GetDataProductsApiArg = AssignmentFilter | undefined;
export type RemoveDataProductApiResponse =
  /** status 200 Data Product deleted */ any;
export type RemoveDataProductApiArg = string;
export type UpdateDataProductApiResponse =
  /** status 200 Successful Response */ UpdateDataProductResponse;
export type UpdateDataProductApiArg = {
  id: string;
  dataProductUpdate: DataProductUpdate;
};
export type GetDataProductApiResponse =
  /** status 200 Successful Response */ GetDataProductResponse;
export type GetDataProductApiArg = string;
export type AddDataProductFinalizerApiResponse =
  /** status 200 Successful Response */ any;
export type AddDataProductFinalizerApiArg = {
  id: string;
  finalizerRequest: FinalizerRequest;
};
export type RemoveDataProductFinalizerApiResponse =
  /** status 200 Successful Response */ any;
export type RemoveDataProductFinalizerApiArg = {
  id: string;
  finalizer: string;
};
export type UpdateDataProductDomainApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateDataProductDomainApiArg = {
  id: string;
  dataProductDomainUpdate: DataProductDomainUpdate;
};
export type UpdateDataProductAboutApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateDataProductAboutApiArg = {
  id: string;
  dataProductAboutUpdate: DataProductAboutUpdate;
};
export type UpdateDataProductStatusApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateDataProductStatusApiArg = {
  id: string;
  dataProductStatusUpdate: DataProductStatusUpdate;
};
export type UpdateDataProductUsageApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateDataProductUsageApiArg = {
  id: string;
  dataProductUsageUpdate: DataProductUsageUpdate;
};
export type GetDataProductGraphDataApiResponse =
  /** status 200 Successful Response */ Graph;
export type GetDataProductGraphDataApiArg = {
  id: string;
  level?: number;
};
export type SetValueForDataProductApiResponse =
  /** status 200 Successful Response */ any;
export type SetValueForDataProductApiArg = {
  id: string;
  settingId: string;
  value: string;
};
export type RequestInputPortsForDataProductApiResponse =
  /** status 200 Successful Response */ RequestInputPortsForDataProductResponse;
export type RequestInputPortsForDataProductApiArg = {
  id: string;
  requestInputPortsForDataProductRequest: RequestInputPortsForDataProductRequest;
};
export type GetDataProductInputPortsApiResponse =
  /** status 200 Successful Response */ GetDataProductInputPortsResponse;
export type GetDataProductInputPortsApiArg = string;
export type RenewInputPortForDataProductApiResponse =
  /** status 200 Successful Response */ RenewInputPortForDataProductResponse;
export type RenewInputPortForDataProductApiArg = {
  id: string;
  outputPortId: string;
};
export type RevokeInputPortForDataProductApiResponse =
  /** status 200 Successful Response */ RevokeInputPortForDataProductResponse;
export type RevokeInputPortForDataProductApiArg = {
  id: string;
  outputPortId: string;
};
export type GetDataProductEventHistoryApiResponse =
  /** status 200 Successful Response */ GetEventHistoryResponse;
export type GetDataProductEventHistoryApiArg = string;
export type GetDataProductRolledUpTagsApiResponse =
  /** status 200 Successful Response */ GetDataProductRolledUpTagsResponse;
export type GetDataProductRolledUpTagsApiArg = string;
export type CancelInputPortForDataProductApiResponse =
  /** status 200 Successful Response */ CancelInputPortForDataProductResponse;
export type CancelInputPortForDataProductApiArg = {
  id: string;
  outputPortId: string;
};
export type RemoveInputPortForDataProductApiResponse =
  /** status 200 Successful Response */ any;
export type RemoveInputPortForDataProductApiArg = {
  id: string;
  outputPortId: string;
};
export type GetDataProductSettingsApiResponse =
  /** status 200 Successful Response */ GetDataProductSettingsResponse;
export type GetDataProductSettingsApiArg = string;
export type GetGovernanceApiResponse =
  /** status 200 Successful Response */ GovernanceCurrentResponse;
export type GetGovernanceApiArg = string;
export type GetGovernanceHistoryApiResponse =
  /** status 200 Successful Response */ GovernanceHistoryResponse;
export type GetGovernanceHistoryApiArg = {
  id: string;
  since?: string | null;
  until?: string | null;
};
export type CreateDataProductResponse = {
  id: string;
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
export type AppSharedSchemaNonEmptyStr3 = string;
export type RequestInputPortsForAbstractDataProductRequestItem = {
  output_port_id: string;
  access_mode_id?: string | null;
};
export type RequestInputPortsForDataProductRequest = {
  output_ports: RequestInputPortsForAbstractDataProductRequestItem[];
  justification: string;
};
export type DataProductCreate = {
  name: AppSharedSchemaNonEmptyStr3;
  namespace: string;
  description: string;
  type_id: string;
  about?: string | null;
  tag_ids?: string[];
  lifecycle_id: string;
  environment_ids?: string[] | null;
  domain_id: string;
  visibility?: DataProductVisibility;
  owners: string[];
  input_ports?: RequestInputPortsForDataProductRequest | null;
};
export type Tag = {
  id: string;
  value: string;
};
export type Domain = {
  id: string;
  name: string;
  namespace: string;
  description: string;
};
export type DataProductType = {
  id: string;
  name: string;
  description: string;
  icon_key: DataProductIconKey;
};
export type DataProductLifeCycle = {
  id: string;
  name: string;
  value: number;
  color: string;
  is_default: boolean;
};
export type EnvironmentGetItem = {
  id: string;
  name: string;
  acronym: string;
  context: string;
  is_default?: boolean;
  is_global?: boolean;
  position?: number | null;
};
export type DataProductEnvironment = {
  environment_id: string;
  environment: EnvironmentGetItem;
  creation_date: string;
};
export type GetDataProductsResponseItem = {
  id: string;
  name: string;
  description: string;
  namespace: string;
  status: AbstractDataProductStatus;
  finalizers: string[];
  tags: Tag[];
  usage: string | null;
  domain: Domain;
  type: DataProductType;
  lifecycle: DataProductLifeCycle | null;
  visibility: DataProductVisibility;
  environments: DataProductEnvironment[];
  user_count: number;
  input_port_count: number;
  technical_asset_count: number;
};
export type GetDataProductsResponse = {
  data_products: GetDataProductsResponseItem[];
};
export type UpdateDataProductResponse = {
  id: string;
};
export type EnvironmentFieldError = {
  environment_id: string;
  field?: string | null;
  message: string;
};
export type InvalidEnvironmentConfigurationResponse = {
  detail: string | EnvironmentFieldError[];
};
export type DataProductUpdate = {
  name: AppSharedSchemaNonEmptyStr3;
  namespace: string;
  description: string;
  type_id: string;
  about?: string | null;
  tag_ids?: string[];
  lifecycle_id: string;
  environment_ids?: string[] | null;
  /** DEPRECATED: Use 'PUT /api/v2/data_products/{id}/domain' instead. Rejected when it differs from the current Domain. */
  domain_id?: string | null;
};
export type GetDataProductResponse = {
  id: string;
  name: string;
  description: string;
  namespace: string;
  status: AbstractDataProductStatus;
  finalizers: string[];
  tags: Tag[];
  usage: string | null;
  domain: Domain;
  type: DataProductType;
  lifecycle: DataProductLifeCycle | null;
  visibility: DataProductVisibility;
  environments: DataProductEnvironment[];
  about: string | null;
};
export type FinalizerRequest = {
  finalizer: string;
};
export type DataProductDomainUpdate = {
  domain_id: string;
};
export type DataProductAboutUpdate = {
  about: string;
};
export type DataProductStatusUpdate = {
  status: AbstractDataProductStatus;
};
export type DataProductUsageUpdate = {
  usage: string;
};
export type Edge = {
  id: string;
  source: string;
  target: string;
  animated: boolean;
  sourceHandle?: string;
  targetHandle?: string;
};
export type NodeData = {
  id: string;
  name: string;
  link_to_id?: string | null;
  icon_key?: string | null;
  domain?: string | null;
  domain_id?: string | null;
  description?: string | null;
};
export type Node = {
  id: string;
  data: NodeData;
  type: NodeType;
  isMain?: boolean;
};
export type Graph = {
  edges: Edge[];
  nodes: Node[];
};
export type RequestInputPortsForDataProductResponse = {
  input_port_links: string[];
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
export type OutputPortAccessType = {
  id: string;
  name: string;
  access_function: OutputPortAccessFunction;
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
export type AbstractDataProductInputPort = {
  id: string;
  status: InputPortStatus;
  current_request: InputPortRequestBase;
  renewal_status?: RenewalStatus | null;
  output_port_id: string;
  output_port: OutputPort;
  pending_requested_by_id?: string | null;
};
export type GetDataProductInputPortsResponse = {
  input_ports: AbstractDataProductInputPort[];
};
export type RenewInputPortForDataProductResponse = {
  input_port_link: string;
};
export type RevokeInputPortForDataProductResponse = {
  input_port_link: string;
};
export type DataProduct = {
  id: string;
  name: string;
  namespace: string;
  description: string;
  status: AbstractDataProductStatus;
  type: DataProductType;
};
export type TechnicalAsset = {
  id: string;
  name: string;
  namespace: string;
  description: string;
  status: TechnicalAssetStatus;
  technical_mapping: TechnicalMapping;
  owner_id: string;
  platform_id?: string | null;
  service_id?: string | null;
  /** Configuration of the technical asset. The available fields depend on `name`; retrieve them from /v2/plugins/{name}/form. */
  configuration: {
    name: string;
    [key: string]: any;
  };
};
export type Exploration = {
  id: string;
  name: string;
  namespace: string;
  description: string;
  domain: Domain;
  status: AbstractDataProductStatus;
  finalizers: string[];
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
export type Announcement = {
  id: string;
  output_port_id: string;
  type: AnnouncementType;
  title: string;
  message: string;
  author: User | null;
  created_at: string;
};
export type GetEventHistoryResponseItem = {
  id: string;
  name: string;
  subject_id: string;
  target_id?: string | null;
  subject_type: EventEntityType;
  target_type?: EventEntityType | null;
  actor_id: string;
  created_on: string;
  deleted_subject_identifier?: string | null;
  deleted_target_identifier?: string | null;
  deleted_actor_identifier?: string | null;
  actor?: User | null;
  data_product?: DataProduct | null;
  user?: User | null;
  output_port?: OutputPort | null;
  technical_asset?: TechnicalAsset | null;
  exploration?: Exploration | null;
  identity?: IdentityGet | null;
  announcement?: Announcement | null;
};
export type GetEventHistoryResponse = {
  events: GetEventHistoryResponseItem[];
};
export type GetDataProductRolledUpTagsResponse = {
  rolled_up_tags: Tag[];
};
export type CancelInputPortForDataProductResponse = {
  input_port_link: string;
};
export type DataProductSetting = {
  id: string;
  category: string;
  type: DataProductSettingType;
  tooltip: string;
  namespace: string;
  name: string;
  default: string;
  order?: number;
  scope: DataProductSettingScope;
};
export type DataProductSettingValue = {
  id: string;
  data_product_setting_id: string;
  value: string;
  data_product_setting: DataProductSetting;
  data_product_id: string;
};
export type GetDataProductSettingsResponse = {
  data_product_settings: DataProductSettingValue[];
};
export type GovernanceQualityObservation = {
  output_port_id: string;
  summary_id: string | null;
  reported_at: string | null;
  overall_status: DataQualityStatus | null;
};
export type GovernanceCheckResponse = {
  key: CheckKey;
  redacted: boolean;
  earned_fraction?: number | null;
  reason?: CheckReason | null;
  observed_at?: string | null;
  observed_count?: number | null;
  eligible_count?: number | null;
  output_port_ids?: string[] | null;
  quality_observations?: GovernanceQualityObservation[] | null;
};
export type GovernanceAssessmentResponse = {
  evaluated_at: string;
  score: number | null;
  assessment_revision: number;
  checks: GovernanceCheckResponse[];
};
export type GovernanceCurrentResponse = {
  assessment: GovernanceAssessmentResponse | null;
  stale: boolean;
  last_failure_at: string | null;
  interrupted: boolean;
};
export type GovernanceHistoryResponse = {
  assessments: GovernanceAssessmentResponse[];
};
export enum DataProductVisibility {
  Hidden = "hidden",
  Discoverable = "discoverable",
}
export enum AbstractDataProductStatus {
  Pending = "pending",
  Active = "active",
  Archived = "archived",
  Deleting = "deleting",
}
export enum DataProductIconKey {
  Reporting = "reporting",
  Processing = "processing",
  Exploration = "exploration",
  Ingestion = "ingestion",
  MachineLearning = "machine_learning",
  Analytics = "analytics",
  Default = "default",
}
export enum AssignmentFilter {
  All = "all",
  OnlyAssigned = "only_assigned",
}
export enum NodeType {
  DataProductNode = "dataProductNode",
  ExplorationNode = "explorationNode",
  TechnicalAssetNode = "technicalAssetNode",
  OutputPortNode = "outputPortNode",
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
export enum OutputPortStatus {
  Pending = "pending",
  Active = "active",
  Archived = "archived",
}
export enum OutputPortAccessFunction {
  Restricted = "restricted",
  Private = "private",
  Unrestricted = "unrestricted",
}
export enum EventEntityType {
  DataProduct = "data_product",
  OutputPort = "output_port",
  TechnicalAsset = "technical_asset",
  User = "user",
  Identity = "identity",
  Exploration = "exploration",
  Announcement = "announcement",
}
export enum TechnicalAssetStatus {
  Pending = "pending",
  Active = "active",
  Archived = "archived",
}
export enum TechnicalMapping {
  Default = "default",
  Custom = "custom",
}
export enum AnnouncementType {
  ActionNeeded = "action_needed",
  Warning = "warning",
  Info = "info",
}
export enum DataProductSettingType {
  Checkbox = "checkbox",
  Tags = "tags",
  Input = "input",
}
export enum DataProductSettingScope {
  Dataproduct = "dataproduct",
  Dataset = "dataset",
}
export enum CheckKey {
  Description = "description",
  DataProductAbout = "data_product_about",
  PublishedOutputPort = "published_output_port",
  ReportedQuality = "reported_quality",
}
export enum CheckReason {
  Inapplicable = "inapplicable",
}
export enum DataQualityStatus {
  Success = "success",
  Failure = "failure",
  Warning = "warning",
  Error = "error",
  Unknown = "unknown",
}
export const {
  useCreateDataProductMutation,
  useGetDataProductsQuery,
  useLazyGetDataProductsQuery,
  useRemoveDataProductMutation,
  useUpdateDataProductMutation,
  useGetDataProductQuery,
  useLazyGetDataProductQuery,
  useAddDataProductFinalizerMutation,
  useRemoveDataProductFinalizerMutation,
  useUpdateDataProductDomainMutation,
  useUpdateDataProductAboutMutation,
  useUpdateDataProductStatusMutation,
  useUpdateDataProductUsageMutation,
  useGetDataProductGraphDataQuery,
  useLazyGetDataProductGraphDataQuery,
  useSetValueForDataProductMutation,
  useRequestInputPortsForDataProductMutation,
  useGetDataProductInputPortsQuery,
  useLazyGetDataProductInputPortsQuery,
  useRenewInputPortForDataProductMutation,
  useRevokeInputPortForDataProductMutation,
  useGetDataProductEventHistoryQuery,
  useLazyGetDataProductEventHistoryQuery,
  useGetDataProductRolledUpTagsQuery,
  useLazyGetDataProductRolledUpTagsQuery,
  useCancelInputPortForDataProductMutation,
  useRemoveInputPortForDataProductMutation,
  useGetDataProductSettingsQuery,
  useLazyGetDataProductSettingsQuery,
  useGetGovernanceQuery,
  useLazyGetGovernanceQuery,
  useGetGovernanceHistoryQuery,
  useLazyGetGovernanceHistoryQuery,
} = injectedRtkApi;
