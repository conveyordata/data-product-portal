import { api } from "@/store/api/services/generated/configurationAccessDurationsApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    updateAllowedConsumers: build.mutation<
      UpdateAllowedConsumersApiResponse,
      UpdateAllowedConsumersApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/configuration/allowed_consumers/${queryArg.technicalAssetType}`,
        method: "PUT",
        body: queryArg.allowedConsumersUpdate,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type UpdateAllowedConsumersApiResponse =
  /** status 200 Successful Response */ TechnicalAssetTypeAllowedConsumers;
export type UpdateAllowedConsumersApiArg = {
  technicalAssetType: string;
  allowedConsumersUpdate: AllowedConsumersUpdate;
};
export type TechnicalAssetTypeAllowedConsumers = {
  technical_asset_type: string;
  allowed_consumers: AllowedConsumers;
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
export type AllowedConsumersUpdate = {
  allowed_consumers: AllowedConsumers;
};
export enum AllowedConsumers {
  None = "none",
  DataProductsAndExplorations = "data_products_and_explorations",
  Identities = "identities",
  All = "all",
}
export const { useUpdateAllowedConsumersMutation } = injectedRtkApi;
