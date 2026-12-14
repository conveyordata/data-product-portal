import { api } from "@/store/api/services/generated/dataProductsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    approveOutputPortTechnicalAssetLink: build.mutation<
      ApproveOutputPortTechnicalAssetLinkApiResponse,
      ApproveOutputPortTechnicalAssetLinkApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/technical_assets/approve_link_request`,
        method: "POST",
        body: queryArg.approveLinkBetweenTechnicalAssetAndOutputPortRequest,
      }),
    }),
    denyOutputPortTechnicalAssetLink: build.mutation<
      DenyOutputPortTechnicalAssetLinkApiResponse,
      DenyOutputPortTechnicalAssetLinkApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/technical_assets/deny_link_request`,
        method: "POST",
        body: queryArg.denyLinkBetweenTechnicalAssetAndOutputPortRequest,
      }),
    }),
    linkOutputPortToTechnicalAsset: build.mutation<
      LinkOutputPortToTechnicalAssetApiResponse,
      LinkOutputPortToTechnicalAssetApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/technical_assets/add`,
        method: "POST",
        body: queryArg.linkTechnicalAssetToOutputPortRequest,
      }),
    }),
    unlinkOutputPortFromTechnicalAsset: build.mutation<
      UnlinkOutputPortFromTechnicalAssetApiResponse,
      UnlinkOutputPortFromTechnicalAssetApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.outputPortId}/technical_assets/remove`,
        method: "DELETE",
        body: queryArg.unLinkTechnicalAssetToOutputPortRequest,
      }),
    }),
    getDataProductTechnicalAssets: build.query<
      GetDataProductTechnicalAssetsApiResponse,
      GetDataProductTechnicalAssetsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}/technical_assets/`,
      }),
    }),
    createTechnicalAsset: build.mutation<
      CreateTechnicalAssetApiResponse,
      CreateTechnicalAssetApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/`,
        method: "POST",
        body: queryArg.createTechnicalAssetRequest,
      }),
    }),
    getTechnicalAsset: build.query<
      GetTechnicalAssetApiResponse,
      GetTechnicalAssetApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}`,
      }),
    }),
    removeTechnicalAsset: build.mutation<
      RemoveTechnicalAssetApiResponse,
      RemoveTechnicalAssetApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}`,
        method: "DELETE",
      }),
    }),
    updateTechnicalAsset: build.mutation<
      UpdateTechnicalAssetApiResponse,
      UpdateTechnicalAssetApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}`,
        method: "PUT",
        body: queryArg.technicalAssetUpdate,
      }),
    }),
    getTechnicalAssetEventHistory: build.query<
      GetTechnicalAssetEventHistoryApiResponse,
      GetTechnicalAssetEventHistoryApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}/history`,
      }),
    }),
    updateTechnicalAssetEnvironmentConfiguration: build.mutation<
      UpdateTechnicalAssetEnvironmentConfigurationApiResponse,
      UpdateTechnicalAssetEnvironmentConfigurationApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}/environment_configuration`,
        method: "PUT",
        body: queryArg.technicalAssetEnvironmentConfigurationUpdate,
      }),
    }),
    validateTechnicalAssetEnvironmentConfiguration: build.mutation<
      ValidateTechnicalAssetEnvironmentConfigurationApiResponse,
      ValidateTechnicalAssetEnvironmentConfigurationApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}/environment_configuration/validate`,
        method: "POST",
        body: queryArg.technicalAssetEnvironmentConfigurationUpdate,
      }),
    }),
    updateTechnicalAssetStatus: build.mutation<
      UpdateTechnicalAssetStatusApiResponse,
      UpdateTechnicalAssetStatusApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}/status`,
        method: "PUT",
        body: queryArg.technicalAssetStatusUpdate,
      }),
    }),
    getTechnicalAssetGraphData: build.query<
      GetTechnicalAssetGraphDataApiResponse,
      GetTechnicalAssetGraphDataApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/${queryArg.id}/graph`,
        params: {
          level: queryArg.level,
        },
      }),
    }),
    validateNewTechnicalAssetEnvironmentConfiguration: build.mutation<
      ValidateNewTechnicalAssetEnvironmentConfigurationApiResponse,
      ValidateNewTechnicalAssetEnvironmentConfigurationApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/technical_assets/environment_configuration/validate`,
        method: "POST",
        body: queryArg.newTechnicalAssetEnvironmentConfigurationValidation,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type ApproveOutputPortTechnicalAssetLinkApiResponse =
  /** status 200 Successful Response */ any;
export type ApproveOutputPortTechnicalAssetLinkApiArg = {
  dataProductId: string;
  outputPortId: string;
  approveLinkBetweenTechnicalAssetAndOutputPortRequest: ApproveLinkBetweenTechnicalAssetAndOutputPortRequest;
};
export type DenyOutputPortTechnicalAssetLinkApiResponse =
  /** status 200 Successful Response */ any;
export type DenyOutputPortTechnicalAssetLinkApiArg = {
  dataProductId: string;
  outputPortId: string;
  denyLinkBetweenTechnicalAssetAndOutputPortRequest: DenyLinkBetweenTechnicalAssetAndOutputPortRequest;
};
export type LinkOutputPortToTechnicalAssetApiResponse =
  /** status 200 Successful Response */ LinkTechnicalAssetsToOutputPortResponse;
export type LinkOutputPortToTechnicalAssetApiArg = {
  dataProductId: string;
  outputPortId: string;
  linkTechnicalAssetToOutputPortRequest: LinkTechnicalAssetToOutputPortRequest;
};
export type UnlinkOutputPortFromTechnicalAssetApiResponse =
  /** status 200 Successful Response */ any;
export type UnlinkOutputPortFromTechnicalAssetApiArg = {
  dataProductId: string;
  outputPortId: string;
  unLinkTechnicalAssetToOutputPortRequest: UnLinkTechnicalAssetToOutputPortRequest;
};
export type GetDataProductTechnicalAssetsApiResponse =
  /** status 200 Successful Response */ GetTechnicalAssetsResponse;
export type GetDataProductTechnicalAssetsApiArg = string;
export type CreateTechnicalAssetApiResponse =
  /** status 200 Technical asset successfully created */ CreateTechnicalAssetResponse;
export type CreateTechnicalAssetApiArg = {
  dataProductId: string;
  createTechnicalAssetRequest: CreateTechnicalAssetRequest;
};
export type GetTechnicalAssetApiResponse =
  /** status 200 Successful Response */ GetTechnicalAssetResponse;
export type GetTechnicalAssetApiArg = {
  dataProductId: string;
  id: string;
};
export type RemoveTechnicalAssetApiResponse =
  /** status 200 Successful Response */ any;
export type RemoveTechnicalAssetApiArg = {
  dataProductId: string;
  id: string;
};
export type UpdateTechnicalAssetApiResponse =
  /** status 200 Successful Response */ UpdateTechnicalAssetResponse;
export type UpdateTechnicalAssetApiArg = {
  dataProductId: string;
  id: string;
  technicalAssetUpdate: TechnicalAssetUpdate;
};
export type GetTechnicalAssetEventHistoryApiResponse =
  /** status 200 Successful Response */ GetEventHistoryResponse;
export type GetTechnicalAssetEventHistoryApiArg = {
  dataProductId: string;
  id: string;
};
export type UpdateTechnicalAssetEnvironmentConfigurationApiResponse =
  /** status 200 Successful Response */ UpdateTechnicalAssetResponse;
export type UpdateTechnicalAssetEnvironmentConfigurationApiArg = {
  dataProductId: string;
  id: string;
  technicalAssetEnvironmentConfigurationUpdate: TechnicalAssetEnvironmentConfigurationUpdate;
};
export type ValidateTechnicalAssetEnvironmentConfigurationApiResponse =
  /** status 200 Successful Response */ any;
export type ValidateTechnicalAssetEnvironmentConfigurationApiArg = {
  dataProductId: string;
  id: string;
  technicalAssetEnvironmentConfigurationUpdate: TechnicalAssetEnvironmentConfigurationUpdate;
};
export type UpdateTechnicalAssetStatusApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateTechnicalAssetStatusApiArg = {
  dataProductId: string;
  id: string;
  technicalAssetStatusUpdate: TechnicalAssetStatusUpdate;
};
export type GetTechnicalAssetGraphDataApiResponse =
  /** status 200 Successful Response */ Graph;
export type GetTechnicalAssetGraphDataApiArg = {
  dataProductId: string;
  id: string;
  level?: number;
};
export type ValidateNewTechnicalAssetEnvironmentConfigurationApiResponse =
  /** status 200 Successful Response */ any;
export type ValidateNewTechnicalAssetEnvironmentConfigurationApiArg = {
  dataProductId: string;
  newTechnicalAssetEnvironmentConfigurationValidation: NewTechnicalAssetEnvironmentConfigurationValidation;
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
export type ApproveLinkBetweenTechnicalAssetAndOutputPortRequest = {
  technical_asset_id: string;
};
export type DenyLinkBetweenTechnicalAssetAndOutputPortRequest = {
  technical_asset_id: string;
};
export type LinkTechnicalAssetsToOutputPortResponse = {
  link_id: string;
  status: DecisionStatus;
};
export type LinkTechnicalAssetToOutputPortRequest = {
  technical_asset_id: string;
};
export type UnLinkTechnicalAssetToOutputPortRequest = {
  technical_asset_id: string;
};
export type AccessMode = {
  id: string;
  name: string;
  description: string;
};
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
export type OutputPortLink = {
  id: string;
  output_port_id: string;
  technical_asset_id: string;
  status: DecisionStatus;
  output_port: OutputPort;
};
export type TechnicalInfo = {
  environment_id: string;
  environment: string;
  info: string | null;
};
export type GetTechnicalAssetsResponseItem = {
  id: string;
  name: string;
  description: string;
  namespace: string;
  owner_id: string;
  platform_id?: string | null;
  service_id?: string | null;
  status: TechnicalAssetStatus;
  technical_mapping: TechnicalMapping;
  access_modes: AccessMode[];
  /** Configuration of the technical asset. The available fields depend on `name`; retrieve them from /v2/plugins/{name}/form. */
  configuration: {
    name: string;
    [key: string]: any;
  };
  owner: DataProduct;
  environments: DataProductEnvironment[];
  output_port_links: OutputPortLink[];
  tags: Tag[];
  /** DEPRECATED: Use 'technical_mapping' instead. This field will be removed in a future version. */
  sourceAligned: boolean;
  result_string: string;
  technical_info: TechnicalInfo[];
};
export type GetTechnicalAssetsResponse = {
  technical_assets: GetTechnicalAssetsResponseItem[];
};
export type CreateTechnicalAssetResponse = {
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
export type CreateTechnicalAssetRequest = {
  name: string;
  description: string;
  namespace: string;
  platform_id?: string | null;
  service_id?: string | null;
  /** Configuration of the technical asset. The available fields depend on `name`; retrieve them from /v2/plugins/{name}/form. */
  configuration: {
    name: string;
    [key: string]: any;
  };
  /** DEPRECATED: Use 'technical_mapping' instead. This field will be removed in a future version. */
  sourceAligned?: boolean | null;
  technical_mapping?: TechnicalMapping | null;
  access_mode_ids?: string[];
  tag_ids: string[];
  environment_values?: {
    [key: string]: {
      [key: string]: any;
    };
  };
};
export type GetTechnicalAssetResponse = {
  id: string;
  name: string;
  description: string;
  namespace: string;
  owner_id: string;
  platform_id?: string | null;
  service_id?: string | null;
  status: TechnicalAssetStatus;
  technical_mapping: TechnicalMapping;
  access_modes: AccessMode[];
  /** Configuration of the technical asset. The available fields depend on `name`; retrieve them from /v2/plugins/{name}/form. */
  configuration: {
    name: string;
    [key: string]: any;
  };
  owner: DataProduct;
  environments: DataProductEnvironment[];
  output_port_links: OutputPortLink[];
  tags: Tag[];
  environment_values: {
    [key: string]: {
      [key: string]: any;
    };
  };
  /** DEPRECATED: Use 'technical_mapping' instead. This field will be removed in a future version. */
  sourceAligned: boolean;
  result_string: string;
  technical_info: TechnicalInfo[];
};
export type UpdateTechnicalAssetResponse = {
  id: string;
};
export type TechnicalAssetUpdate = {
  name: string;
  description: string;
  tag_ids: string[];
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
export type Domain = {
  id: string;
  name: string;
  namespace: string;
  description: string;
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
export type TechnicalAssetEnvironmentConfigurationUpdate = {
  environment_values: {
    [key: string]: {
      [key: string]: any;
    };
  };
};
export type TechnicalAssetStatusUpdate = {
  status: TechnicalAssetStatus;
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
export type NewTechnicalAssetEnvironmentConfigurationValidation = {
  namespace: string;
  /** Configuration of the technical asset. The available fields depend on `name`; retrieve them from /v2/plugins/{name}/form. */
  configuration: {
    name: string;
    [key: string]: any;
  };
  technical_mapping?: TechnicalMapping;
  environment_values?: {
    [key: string]: {
      [key: string]: any;
    };
  };
};
export enum DecisionStatus {
  Approved = "approved",
  Pending = "pending",
  Denied = "denied",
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
export enum AnnouncementType {
  ActionNeeded = "action_needed",
  Warning = "warning",
  Info = "info",
}
export enum NodeType {
  DataProductNode = "dataProductNode",
  ExplorationNode = "explorationNode",
  TechnicalAssetNode = "technicalAssetNode",
  OutputPortNode = "outputPortNode",
}
export const {
  useApproveOutputPortTechnicalAssetLinkMutation,
  useDenyOutputPortTechnicalAssetLinkMutation,
  useLinkOutputPortToTechnicalAssetMutation,
  useUnlinkOutputPortFromTechnicalAssetMutation,
  useGetDataProductTechnicalAssetsQuery,
  useLazyGetDataProductTechnicalAssetsQuery,
  useCreateTechnicalAssetMutation,
  useGetTechnicalAssetQuery,
  useLazyGetTechnicalAssetQuery,
  useRemoveTechnicalAssetMutation,
  useUpdateTechnicalAssetMutation,
  useGetTechnicalAssetEventHistoryQuery,
  useLazyGetTechnicalAssetEventHistoryQuery,
  useUpdateTechnicalAssetEnvironmentConfigurationMutation,
  useValidateTechnicalAssetEnvironmentConfigurationMutation,
  useUpdateTechnicalAssetStatusMutation,
  useGetTechnicalAssetGraphDataQuery,
  useLazyGetTechnicalAssetGraphDataQuery,
  useValidateNewTechnicalAssetEnvironmentConfigurationMutation,
} = injectedRtkApi;
