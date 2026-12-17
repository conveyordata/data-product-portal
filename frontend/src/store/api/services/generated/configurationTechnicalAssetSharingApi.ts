import { api } from "@/store/api/services/generated/configurationAccessDurationsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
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
export type UpdateTechnicalAssetSharingApiResponse =
  /** status 200 Successful Response */ TechnicalAssetTypeSharing;
export type UpdateTechnicalAssetSharingApiArg = {
  technicalAssetType: string;
  technicalAssetSharingUpdate: TechnicalAssetSharingUpdate;
};
export type TechnicalAssetTypeSharing = {
  technical_asset_type: string;
  shareable_with: TechnicalAssetSharing;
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
  shareable_with: TechnicalAssetSharing;
};
export enum TechnicalAssetSharing {
  None = "none",
  DataProductsAndExplorations = "data_products_and_explorations",
  Identities = "identities",
  All = "all",
}
export const { useUpdateTechnicalAssetSharingMutation } = injectedRtkApi;
