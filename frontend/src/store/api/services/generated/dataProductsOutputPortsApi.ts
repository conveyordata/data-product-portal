import { api } from "@/store/api/services/generated/dataProductsTechnicalAssetsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    getOutputPorts: build.query<
      GetOutputPortsApiResponse,
      GetOutputPortsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/output_ports`,
        params: {
          assignment_filter: queryArg,
        },
      }),
    }),
    getOutputPortQueryStats: build.query<
      GetOutputPortQueryStatsApiResponse,
      GetOutputPortQueryStatsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/query_stats`,
        params: {
          granularity: queryArg.granularity,
          day_range: queryArg.dayRange,
        },
      }),
    }),
    updateOutputPortQueryStats: build.mutation<
      UpdateOutputPortQueryStatsApiResponse,
      UpdateOutputPortQueryStatsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/query_stats`,
        method: "PATCH",
        body: queryArg.updateOutputPortQueryStatus,
      }),
    }),
    deleteOutputPortQueryStat: build.mutation<
      DeleteOutputPortQueryStatApiResponse,
      DeleteOutputPortQueryStatApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/query_stats`,
        method: "DELETE",
        body: queryArg.outputPortQueryStatsDelete,
      }),
    }),
    getOutputPortCuratedQueries: build.query<
      GetOutputPortCuratedQueriesApiResponse,
      GetOutputPortCuratedQueriesApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/curated_queries`,
      }),
    }),
    replaceOutputPortCuratedQueries: build.mutation<
      ReplaceOutputPortCuratedQueriesApiResponse,
      ReplaceOutputPortCuratedQueriesApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/curated_queries`,
        method: "PUT",
        body: queryArg.outputPortCuratedQueriesUpdate,
      }),
    }),
    getLatestDataQualitySummaryForOutputPort: build.query<
      GetLatestDataQualitySummaryForOutputPortApiResponse,
      GetLatestDataQualitySummaryForOutputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/data_quality_summary`,
      }),
    }),
    addOutputPortDataQualityRun: build.mutation<
      AddOutputPortDataQualityRunApiResponse,
      AddOutputPortDataQualityRunApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/data_quality_summary`,
        method: "POST",
        body: queryArg.outputPortDataQualitySummary,
      }),
    }),
    overwriteOutputPortDataQualitySummary: build.mutation<
      OverwriteOutputPortDataQualitySummaryApiResponse,
      OverwriteOutputPortDataQualitySummaryApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/data_quality_summary/${queryArg.summaryId}`,
        method: "PUT",
        body: queryArg.outputPortDataQualitySummary,
      }),
    }),
    getOutputPortSchema: build.query<
      GetOutputPortSchemaApiResponse,
      GetOutputPortSchemaApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/data_contract`,
      }),
    }),
    ingestOutputPortContract: build.mutation<
      IngestOutputPortContractApiResponse,
      IngestOutputPortContractApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/data_contract`,
        method: "POST",
        body: queryArg.bitolContractRequest,
      }),
    }),
    ingestOutputPortContractYaml: build.mutation<
      IngestOutputPortContractYamlApiResponse,
      IngestOutputPortContractYamlApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/data_contract/upload`,
        method: "POST",
        body: queryArg.body,
      }),
    }),
    getOutputPortAnnouncements: build.query<
      GetOutputPortAnnouncementsApiResponse,
      GetOutputPortAnnouncementsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/announcements`,
      }),
    }),
    createOutputPortAnnouncement: build.mutation<
      CreateOutputPortAnnouncementApiResponse,
      CreateOutputPortAnnouncementApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/announcements`,
        method: "POST",
        body: queryArg.createAnnouncement,
      }),
    }),
    removeOutputPortAnnouncement: build.mutation<
      RemoveOutputPortAnnouncementApiResponse,
      RemoveOutputPortAnnouncementApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/announcements/${queryArg.announcementId}`,
        method: "DELETE",
      }),
    }),
    getDataProductOutputPorts: build.query<
      GetDataProductOutputPortsApiResponse,
      GetDataProductOutputPortsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg}/output_ports`,
      }),
    }),
    createOutputPort: build.mutation<
      CreateOutputPortApiResponse,
      CreateOutputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports`,
        method: "POST",
        body: queryArg.createOutputPortRequest,
      }),
    }),
    getOutputPort: build.query<GetOutputPortApiResponse, GetOutputPortApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}`,
      }),
    }),
    removeOutputPort: build.mutation<
      RemoveOutputPortApiResponse,
      RemoveOutputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}`,
        method: "DELETE",
      }),
    }),
    updateOutputPort: build.mutation<
      UpdateOutputPortApiResponse,
      UpdateOutputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}`,
        method: "PUT",
        body: queryArg.outputPortUpdate,
      }),
    }),
    getOutputPortsEventHistory: build.query<
      GetOutputPortsEventHistoryApiResponse,
      GetOutputPortsEventHistoryApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/history`,
      }),
    }),
    updateOutputPortAbout: build.mutation<
      UpdateOutputPortAboutApiResponse,
      UpdateOutputPortAboutApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/about`,
        method: "PUT",
        body: queryArg.outputPortAboutUpdate,
      }),
    }),
    updateOutputPortStatus: build.mutation<
      UpdateOutputPortStatusApiResponse,
      UpdateOutputPortStatusApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/status`,
        method: "PUT",
        body: queryArg.outputPortStatusUpdate,
      }),
    }),
    getOutputPortGraphData: build.query<
      GetOutputPortGraphDataApiResponse,
      GetOutputPortGraphDataApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/graph`,
        params: {
          level: queryArg.level,
        },
      }),
    }),
    setValueForOutputPort: build.mutation<
      SetValueForOutputPortApiResponse,
      SetValueForOutputPortApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/settings/${queryArg.settingId}`,
        method: "POST",
        params: {
          value: queryArg.value,
        },
      }),
    }),
    getOutputPortAccessDurations: build.query<
      GetOutputPortAccessDurationsApiResponse,
      GetOutputPortAccessDurationsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/data_products/${queryArg.dataProductId}/output_ports/${queryArg.id}/access_durations`,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type GetOutputPortsApiResponse =
  /** status 200 Successful Response */ GetOutputPortsResponse;
export type GetOutputPortsApiArg = AssignmentFilter | undefined;
export type GetOutputPortQueryStatsApiResponse =
  /** status 200 Successful Response */ OutputPortQueryStatsResponses;
export type GetOutputPortQueryStatsApiArg = {
  dataProductId: string;
  id: string;
  granularity?: QueryStatsGranularity;
  dayRange?: number;
};
export type UpdateOutputPortQueryStatsApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateOutputPortQueryStatsApiArg = {
  dataProductId: string;
  id: string;
  updateOutputPortQueryStatus: UpdateOutputPortQueryStatus;
};
export type DeleteOutputPortQueryStatApiResponse =
  /** status 200 Successful Response */ any;
export type DeleteOutputPortQueryStatApiArg = {
  dataProductId: string;
  id: string;
  outputPortQueryStatsDelete: OutputPortQueryStatsDelete;
};
export type GetOutputPortCuratedQueriesApiResponse =
  /** status 200 Successful Response */ OutputPortCuratedQueries;
export type GetOutputPortCuratedQueriesApiArg = {
  dataProductId: string;
  id: string;
};
export type ReplaceOutputPortCuratedQueriesApiResponse =
  /** status 200 Successful Response */ OutputPortCuratedQueries;
export type ReplaceOutputPortCuratedQueriesApiArg = {
  dataProductId: string;
  id: string;
  outputPortCuratedQueriesUpdate: OutputPortCuratedQueriesUpdate;
};
export type GetLatestDataQualitySummaryForOutputPortApiResponse =
  /** status 200 Successful Response */ OutputPortDataQualitySummaryResponse;
export type GetLatestDataQualitySummaryForOutputPortApiArg = {
  dataProductId: string;
  id: string;
};
export type AddOutputPortDataQualityRunApiResponse =
  /** status 200 Successful Response */ OutputPortDataQualitySummaryResponse;
export type AddOutputPortDataQualityRunApiArg = {
  dataProductId: string;
  id: string;
  outputPortDataQualitySummary: OutputPortDataQualitySummary;
};
export type OverwriteOutputPortDataQualitySummaryApiResponse =
  /** status 200 Successful Response */ OutputPortDataQualitySummaryResponse;
export type OverwriteOutputPortDataQualitySummaryApiArg = {
  dataProductId: string;
  id: string;
  summaryId: string;
  outputPortDataQualitySummary: OutputPortDataQualitySummary;
};
export type GetOutputPortSchemaApiResponse =
  /** status 200 Successful Response */ OutputPortSchemaResponse;
export type GetOutputPortSchemaApiArg = {
  dataProductId: string;
  id: string;
};
export type IngestOutputPortContractApiResponse =
  /** status 200 Successful Response */ OutputPortSchemaResponse;
export type IngestOutputPortContractApiArg = {
  dataProductId: string;
  id: string;
  bitolContractRequest: BitolContractRequest;
};
export type IngestOutputPortContractYamlApiResponse =
  /** status 200 Successful Response */ OutputPortSchemaResponse;
export type IngestOutputPortContractYamlApiArg = {
  dataProductId: string;
  id: string;
  body: {
    file: Blob;
  };
};
export type GetOutputPortAnnouncementsApiResponse =
  /** status 200 Successful Response */ GetAnnouncementsResponse;
export type GetOutputPortAnnouncementsApiArg = {
  dataProductId: string;
  id: string;
};
export type CreateOutputPortAnnouncementApiResponse =
  /** status 200 Successful Response */ CreateAnnouncementResponse;
export type CreateOutputPortAnnouncementApiArg = {
  dataProductId: string;
  id: string;
  createAnnouncement: CreateAnnouncement;
};
export type RemoveOutputPortAnnouncementApiResponse =
  /** status 200 Successful Response */ any;
export type RemoveOutputPortAnnouncementApiArg = {
  dataProductId: string;
  id: string;
  announcementId: string;
};
export type GetDataProductOutputPortsApiResponse =
  /** status 200 Successful Response */ GetDataProductOutputPortsResponse;
export type GetDataProductOutputPortsApiArg = string;
export type CreateOutputPortApiResponse =
  /** status 200 Successful Response */ CreateOutputPortResponse;
export type CreateOutputPortApiArg = {
  dataProductId: string;
  createOutputPortRequest: CreateOutputPortRequest;
};
export type GetOutputPortApiResponse =
  /** status 200 Successful Response */ GetOutputPortResponse;
export type GetOutputPortApiArg = {
  dataProductId: string;
  id: string;
};
export type RemoveOutputPortApiResponse =
  /** status 200 Successful Response */ any;
export type RemoveOutputPortApiArg = {
  dataProductId: string;
  id: string;
};
export type UpdateOutputPortApiResponse =
  /** status 200 Successful Response */ UpdateOutputPortResponse;
export type UpdateOutputPortApiArg = {
  dataProductId: string;
  id: string;
  outputPortUpdate: OutputPortUpdate;
};
export type GetOutputPortsEventHistoryApiResponse =
  /** status 200 Successful Response */ GetEventHistoryResponse;
export type GetOutputPortsEventHistoryApiArg = {
  dataProductId: string;
  id: string;
};
export type UpdateOutputPortAboutApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateOutputPortAboutApiArg = {
  dataProductId: string;
  id: string;
  outputPortAboutUpdate: OutputPortAboutUpdate;
};
export type UpdateOutputPortStatusApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateOutputPortStatusApiArg = {
  dataProductId: string;
  id: string;
  outputPortStatusUpdate: OutputPortStatusUpdate;
};
export type GetOutputPortGraphDataApiResponse =
  /** status 200 Successful Response */ Graph;
export type GetOutputPortGraphDataApiArg = {
  dataProductId: string;
  id: string;
  level?: number;
};
export type SetValueForOutputPortApiResponse =
  /** status 200 Successful Response */ any;
export type SetValueForOutputPortApiArg = {
  dataProductId: string;
  id: string;
  settingId: string;
  value: string;
};
export type GetOutputPortAccessDurationsApiResponse =
  /** status 200 Successful Response */ GetOutputPortAccessDurationsResponse;
export type GetOutputPortAccessDurationsApiArg = {
  dataProductId: string;
  id: string;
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
export type Domain = {
  id: string;
  name: string;
  namespace: string;
  description: string;
};
export type DataProductLifeCycle = {
  id: string;
  name: string;
  value: number;
  color: string;
  is_default: boolean;
};
export type AccessMode = {
  id: string;
  name: string;
  description: string;
};
export type GetOutputPortsResponseItem = {
  id: string;
  namespace: string;
  name: string;
  description: string;
  status: OutputPortStatus;
  usage: string | null;
  access_type: OutputPortAccessType;
  data_product_access_duration_type: AccessDurationType;
  exploration_access_duration_type: AccessDurationType;
  identity_access_duration_type: AccessDurationType;
  data_product_id: string;
  tags: Tag[];
  domain: Domain;
  lifecycle: DataProductLifeCycle | null;
  access_modes: AccessMode[];
  abstract_data_product_count: number;
  technical_assets_count: number;
  data_product_name: string;
  data_quality_status?: DataQualityStatus | null;
  allowed_consumers: AllowedConsumers;
};
export type GetOutputPortsResponse = {
  output_ports: GetOutputPortsResponseItem[];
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
export type OutputPortQueryStatsResponse = {
  date: string;
  consumer_data_product_id: string;
  query_count: number;
  consumer_data_product_name?: string | null;
};
export type OutputPortQueryStatsResponses = {
  output_port_query_stats_responses: OutputPortQueryStatsResponse[];
};
export type OutputPortQueryStatsUpdate = {
  /** Day the queries were executed, in ISO 8601 format (YYYY-MM-DD) */
  date: string;
  /** ID of the data product that queried the output port */
  consumer_data_product_id: string;
  /** Number of queries the consuming data product ran against the output port on this day. Overwrites any count previously sent for the same day and consuming data product. */
  query_count: number;
};
export type UpdateOutputPortQueryStatus = {
  /** Daily query counts per consuming data product */
  output_port_query_stats_updates: OutputPortQueryStatsUpdate[];
};
export type OutputPortQueryStatsDelete = {
  /** Day to delete, in ISO 8601 format (YYYY-MM-DD) */
  date: string;
  /** ID of the consuming data product whose count to delete */
  consumer_data_product_id: string;
};
export type OutputPortCuratedQuery = {
  output_port_id: string;
  sort_order: number;
  title: string;
  description: string | null;
  query_text: string;
  created_at: string;
  updated_at: string | null;
};
export type OutputPortCuratedQueries = {
  output_port_curated_queries: OutputPortCuratedQuery[];
};
export type OutputPortCuratedQueryInput = {
  title: string;
  description?: string | null;
  query_text: string;
};
export type OutputPortCuratedQueriesUpdate = {
  curated_queries: OutputPortCuratedQueryInput[];
};
export type DataQualityTechnicalAsset = {
  name: string;
  status: DataQualityStatus;
};
export type OutputPortDataQualitySummaryResponse = {
  created_at: string;
  overall_status: DataQualityStatus;
  description?: string | null;
  details_url?: string | null;
  technical_assets: DataQualityTechnicalAsset[];
  dimensions?: {
    [key: string]: DataQualityStatus;
  } | null;
  id: string;
  output_port_id: string;
};
export type OutputPortDataQualitySummary = {
  created_at: string;
  overall_status: DataQualityStatus;
  description?: string | null;
  details_url?: string | null;
  technical_assets: DataQualityTechnicalAsset[];
  dimensions?: {
    [key: string]: DataQualityStatus;
  } | null;
};
export type SchemaPropertyResponse = {
  id: string;
  name: string;
  business_name?: string | null;
  logical_type?: string | null;
  physical_type?: string | null;
  description?: string | null;
  examples?: any[] | null;
  primary_key?: boolean;
  primary_key_position?: number | null;
  unique?: boolean;
  required?: boolean;
  partitioned?: boolean;
  partition_key_position?: number | null;
  position: number;
  properties?: SchemaPropertyResponse[] | null;
};
export type SchemaObjectResponse = {
  id: string;
  name: string;
  logical_type?: string | null;
  physical_type?: string | null;
  physical_name?: string | null;
  description?: string | null;
  position: number;
  properties?: SchemaPropertyResponse[];
};
export type OutputPortSchemaResponse = {
  output_port_id: string;
  schema_objects?: SchemaObjectResponse[];
};
export type SchemaPropertyRequest = {
  name: string;
  businessName?: string | null;
  logicalType?: string | null;
  physicalType?: string | null;
  description?: string | null;
  examples?: any[] | null;
  primaryKey?: boolean;
  primaryKeyPosition?: number | null;
  unique?: boolean;
  required?: boolean;
  partitioned?: boolean;
  partitionKeyPosition?: number | null;
  properties?: SchemaPropertyRequest[];
};
export type SchemaObjectRequest = {
  name: string;
  logicalType?: string | null;
  physicalType?: string | null;
  physicalName?: string | null;
  description?: string | null;
  properties?: SchemaPropertyRequest[];
};
export type BitolContractRequest = {
  apiVersion: string;
  kind: "DataContract";
  schema?: SchemaObjectRequest[];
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
export type Announcement = {
  id: string;
  output_port_id: string;
  type: AnnouncementType;
  title: string;
  message: string;
  author: User | null;
  created_at: string;
};
export type GetAnnouncementsResponse = {
  announcements: Announcement[];
};
export type CreateAnnouncementResponse = {
  id: string;
};
export type AppSharedSchemaNonEmptyStr1 = string;
export type AppSharedSchemaNonEmptyStr2 = string;
export type CreateAnnouncement = {
  type: AnnouncementType;
  title: AppSharedSchemaNonEmptyStr1;
  message: AppSharedSchemaNonEmptyStr2;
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
export type GetDataProductOutputPortsResponse = {
  output_ports: OutputPort[];
};
export type CreateOutputPortResponse = {
  id: string;
};
export type AppSharedSchemaNonEmptyStr3 = string;
export type CreateOutputPortRequest = {
  name: AppSharedSchemaNonEmptyStr3;
  namespace: string;
  description: string;
  access_type_id: string;
  data_product_access_duration_type: AccessDurationType;
  exploration_access_duration_type: AccessDurationType;
  identity_access_duration_type: AccessDurationType;
  about?: string | null;
  lifecycle_id?: string | null;
  tag_ids: string[];
  owners: string[];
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
export type OutputPortSettingValue = {
  id: string;
  data_product_setting_id: string;
  value: string;
  data_product_setting: DataProductSetting;
  output_port_id: string;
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
export type TechnicalAssetLink = {
  id: string;
  output_port_id: string;
  technical_asset_id: string;
  technical_asset: TechnicalAsset;
};
export type GetOutputPortResponse = {
  id: string;
  namespace: string;
  name: string;
  description: string;
  status: OutputPortStatus;
  usage: string | null;
  access_type: OutputPortAccessType;
  data_product_access_duration_type: AccessDurationType;
  exploration_access_duration_type: AccessDurationType;
  identity_access_duration_type: AccessDurationType;
  data_product_id: string;
  tags: Tag[];
  domain: Domain;
  lifecycle: DataProductLifeCycle | null;
  access_modes: AccessMode[];
  about: string | null;
  rolled_up_tags: Tag[];
  data_product_settings: OutputPortSettingValue[];
  technical_asset_links: TechnicalAssetLink[];
  allowed_consumers: AllowedConsumers;
};
export type UpdateOutputPortResponse = {
  id: string;
};
export type OutputPortUpdate = {
  name: AppSharedSchemaNonEmptyStr3;
  namespace: string;
  description: string;
  access_type_id: string;
  data_product_access_duration_type: AccessDurationType;
  exploration_access_duration_type: AccessDurationType;
  identity_access_duration_type: AccessDurationType;
  about?: string | null;
  lifecycle_id?: string | null;
  tag_ids: string[];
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
export type OutputPortAboutUpdate = {
  about: string;
};
export type OutputPortStatusUpdate = {
  status: OutputPortStatus;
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
export type OutputPortAccessDuration = {
  access_duration_type: AccessDurationType;
  days: number;
};
export type GetOutputPortAccessDurationsResponse = {
  id: string;
  data_product_access_duration: OutputPortAccessDuration;
  exploration_access_duration: OutputPortAccessDuration;
  identity_access_duration: OutputPortAccessDuration;
};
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
export enum AccessDurationType {
  Permanent = "permanent",
  TimeBound = "time_bound",
}
export enum DataQualityStatus {
  Success = "success",
  Failure = "failure",
  Warning = "warning",
  Error = "error",
  Unknown = "unknown",
}
export enum AllowedConsumers {
  None = "none",
  DataProductsAndExplorations = "data_products_and_explorations",
  Identities = "identities",
  All = "all",
}
export enum AssignmentFilter {
  All = "all",
  OnlyAssigned = "only_assigned",
}
export enum QueryStatsGranularity {
  Day = "day",
  Week = "week",
  Month = "month",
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
export enum TechnicalAssetStatus {
  Pending = "pending",
  Active = "active",
  Archived = "archived",
}
export enum TechnicalMapping {
  Default = "default",
  Custom = "custom",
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
export enum NodeType {
  DataProductNode = "dataProductNode",
  ExplorationNode = "explorationNode",
  TechnicalAssetNode = "technicalAssetNode",
  OutputPortNode = "outputPortNode",
}
export const {
  useGetOutputPortsQuery,
  useLazyGetOutputPortsQuery,
  useGetOutputPortQueryStatsQuery,
  useLazyGetOutputPortQueryStatsQuery,
  useUpdateOutputPortQueryStatsMutation,
  useDeleteOutputPortQueryStatMutation,
  useGetOutputPortCuratedQueriesQuery,
  useLazyGetOutputPortCuratedQueriesQuery,
  useReplaceOutputPortCuratedQueriesMutation,
  useGetLatestDataQualitySummaryForOutputPortQuery,
  useLazyGetLatestDataQualitySummaryForOutputPortQuery,
  useAddOutputPortDataQualityRunMutation,
  useOverwriteOutputPortDataQualitySummaryMutation,
  useGetOutputPortSchemaQuery,
  useLazyGetOutputPortSchemaQuery,
  useIngestOutputPortContractMutation,
  useIngestOutputPortContractYamlMutation,
  useGetOutputPortAnnouncementsQuery,
  useLazyGetOutputPortAnnouncementsQuery,
  useCreateOutputPortAnnouncementMutation,
  useRemoveOutputPortAnnouncementMutation,
  useGetDataProductOutputPortsQuery,
  useLazyGetDataProductOutputPortsQuery,
  useCreateOutputPortMutation,
  useGetOutputPortQuery,
  useLazyGetOutputPortQuery,
  useRemoveOutputPortMutation,
  useUpdateOutputPortMutation,
  useGetOutputPortsEventHistoryQuery,
  useLazyGetOutputPortsEventHistoryQuery,
  useUpdateOutputPortAboutMutation,
  useUpdateOutputPortStatusMutation,
  useGetOutputPortGraphDataQuery,
  useLazyGetOutputPortGraphDataQuery,
  useSetValueForOutputPortMutation,
  useGetOutputPortAccessDurationsQuery,
  useLazyGetOutputPortAccessDurationsQuery,
} = injectedRtkApi;
