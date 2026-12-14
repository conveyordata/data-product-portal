import { api } from "@/store/api/services/generated/configurationAccessDurationsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    isIdentityConsumptionEnabled: build.query<
      IsIdentityConsumptionEnabledApiResponse,
      IsIdentityConsumptionEnabledApiArg
    >({
      query: () => ({
        url: `/api/v2/configuration/technical_asset_sharing/identity_consumption_enabled`,
      }),
    }),
    updateTechnicalAssetSharing: build.mutation<
      UpdateTechnicalAssetSharingApiResponse,
      UpdateTechnicalAssetSharingApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/configuration/technical_asset_sharing/${queryArg.technicalAssetType}`,
        method: "PUT",
        body: queryArg.technicalAssetSharingUpdate,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type IsIdentityConsumptionEnabledApiResponse =
  /** status 200 Successful Response */ IdentityConsumptionEnabledResponse;
export type IsIdentityConsumptionEnabledApiArg = void;
export type UpdateTechnicalAssetSharingApiResponse =
  /** status 200 Successful Response */ TechnicalAssetTypeSharing;
export type UpdateTechnicalAssetSharingApiArg = {
  technicalAssetType: string;
  technicalAssetSharingUpdate: TechnicalAssetSharingUpdate;
};
export type IdentityConsumptionEnabledResponse = {
  enabled: boolean;
};
export type TechnicalAssetTypeSharing = {
  technical_asset_type: string;
  sharing: TechnicalAssetSharing;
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
export type TechnicalAssetSharingUpdate = {
  sharing: TechnicalAssetSharing;
};
export enum TechnicalAssetSharing {
  None = "none",
  DataProductsAndExplorations = "data_products_and_explorations",
  Identities = "identities",
  All = "all",
}
export const {
  useIsIdentityConsumptionEnabledQuery,
  useLazyIsIdentityConsumptionEnabledQuery,
  useUpdateTechnicalAssetSharingMutation,
} = injectedRtkApi;
