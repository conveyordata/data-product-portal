import { api } from "@/store/api/services/generated/configurationOutputPortAccessTypesApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    createDomain: build.mutation<CreateDomainApiResponse, CreateDomainApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains`,
        method: "POST",
        body: queryArg,
      }),
    }),
    getDomains: build.query<GetDomainsApiResponse, GetDomainsApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains`,
        params: {
          action: queryArg,
        },
      }),
    }),
    updateDomain: build.mutation<UpdateDomainApiResponse, UpdateDomainApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains/${queryArg.id}`,
        method: "PUT",
        body: queryArg.domainUpdate,
      }),
    }),
    removeDomain: build.mutation<RemoveDomainApiResponse, RemoveDomainApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains/${queryArg}`,
        method: "DELETE",
      }),
    }),
    getDomain: build.query<GetDomainApiResponse, GetDomainApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains/${queryArg}`,
      }),
    }),
    addDomainFinalizer: build.mutation<
      AddDomainFinalizerApiResponse,
      AddDomainFinalizerApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains/${queryArg.id}/finalizers`,
        method: "POST",
        body: queryArg.finalizerRequest,
      }),
    }),
    removeDomainFinalizer: build.mutation<
      RemoveDomainFinalizerApiResponse,
      RemoveDomainFinalizerApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains/${queryArg.id}/finalizers/${queryArg.finalizer}`,
        method: "DELETE",
      }),
    }),
    migrateDomain: build.mutation<
      MigrateDomainApiResponse,
      MigrateDomainApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/configuration/domains/migrate/${queryArg.fromId}/${queryArg.toId}`,
        method: "PUT",
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type CreateDomainApiResponse =
  /** status 200 Domain successfully created */ CreateDomainResponse;
export type CreateDomainApiArg = DomainCreate;
export type GetDomainsApiResponse =
  /** status 200 Successful Response */ GetDomainsResponse;
export type GetDomainsApiArg =
  | /** Only return the Domains where the current user may perform this Domain action now, which excludes Domains pending deletion */ AuthorizationAction
  | undefined;
export type UpdateDomainApiResponse =
  /** status 200 Successful Response */ UpdateDomainResponse;
export type UpdateDomainApiArg = {
  id: string;
  domainUpdate: DomainUpdate;
};
export type RemoveDomainApiResponse = /** status 200 Domain deleted */ any;
export type RemoveDomainApiArg = string;
export type GetDomainApiResponse =
  /** status 200 Successful Response */ GetDomainResponse;
export type GetDomainApiArg = string;
export type AddDomainFinalizerApiResponse =
  /** status 200 Successful Response */ any;
export type AddDomainFinalizerApiArg = {
  id: string;
  finalizerRequest: FinalizerRequest;
};
export type RemoveDomainFinalizerApiResponse =
  /** status 200 Successful Response */ any;
export type RemoveDomainFinalizerApiArg = {
  id: string;
  finalizer: string;
};
export type MigrateDomainApiResponse =
  /** status 200 Successful Response */ any;
export type MigrateDomainApiArg = {
  fromId: string;
  toId: string;
};
export type CreateDomainResponse = {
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
export type DomainCreate = {
  name: string;
  description: string;
  namespace: string;
};
export type GetDomainsItem = {
  id: string;
  name: string;
  namespace: string;
  description: string;
  status: DomainStatus;
  finalizers: string[];
  abstract_data_product_count: number;
};
export type GetDomainsResponse = {
  domains: GetDomainsItem[];
};
export type UpdateDomainResponse = {
  id: string;
};
export type DomainUpdate = {
  name: string;
  description: string;
};
export type GetDomainResponse = {
  id: string;
  name: string;
  namespace: string;
  description: string;
  status: DomainStatus;
  finalizers: string[];
};
export type FinalizerRequest = {
  finalizer: string;
};
export enum DomainStatus {
  Active = "active",
  Deleting = "deleting",
}
export enum AuthorizationAction {
  $101 = 101,
  $103 = 103,
  $104 = 104,
  $105 = 105,
  $106 = 106,
  $107 = 107,
  $109 = 109,
  $110 = 110,
  $111 = 111,
  $112 = 112,
  $113 = 113,
  $114 = 114,
  $115 = 115,
  $116 = 116,
  $201 = 201,
  $202 = 202,
  $203 = 203,
  $102 = 102,
  $108 = 108,
  $301 = 301,
  $302 = 302,
  $303 = 303,
  $304 = 304,
  $305 = 305,
  $306 = 306,
  $307 = 307,
  $308 = 308,
  $309 = 309,
  $310 = 310,
  $311 = 311,
  $312 = 312,
  $313 = 313,
  $314 = 314,
  $315 = 315,
  $316 = 316,
  $317 = 317,
  $401 = 401,
  $402 = 402,
  $403 = 403,
  $404 = 404,
  $405 = 405,
  $406 = 406,
  $407 = 407,
  $408 = 408,
  $409 = 409,
  $410 = 410,
  $411 = 411,
  $412 = 412,
  $413 = 413,
  $414 = 414,
  $415 = 415,
  $416 = 416,
  $901 = 901,
  $902 = 902,
}
export const {
  useCreateDomainMutation,
  useGetDomainsQuery,
  useLazyGetDomainsQuery,
  useUpdateDomainMutation,
  useRemoveDomainMutation,
  useGetDomainQuery,
  useLazyGetDomainQuery,
  useAddDomainFinalizerMutation,
  useRemoveDomainFinalizerMutation,
  useMigrateDomainMutation,
} = injectedRtkApi;
