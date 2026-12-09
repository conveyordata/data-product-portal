import { api } from "@/store/api/services/baseApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    checkAccess: build.query<CheckAccessApiResponse, CheckAccessApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/authz/access/${queryArg.action}`,
        params: {
          resource: queryArg.resource,
          domain: queryArg.domain,
        },
      }),
    }),
    getAdminElevation: build.query<
      GetAdminElevationApiResponse,
      GetAdminElevationApiArg
    >({
      query: () => ({ url: `/api/v2/authz/admin` }),
    }),
    becomeAdmin: build.mutation<BecomeAdminApiResponse, BecomeAdminApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/authz/admin`,
        method: "POST",
        body: queryArg,
      }),
    }),
    revokeAdmin: build.mutation<RevokeAdminApiResponse, RevokeAdminApiArg>({
      query: () => ({ url: `/api/v2/authz/admin`, method: "DELETE" }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type CheckAccessApiResponse =
  /** status 200 Access check result */ AccessResponse;
export type CheckAccessApiArg = {
  action: AuthorizationAction;
  resource?: string;
  domain?: string;
};
export type GetAdminElevationApiResponse =
  /** status 200 Successful Response */ AdminElevationResponse;
export type GetAdminElevationApiArg = void;
export type BecomeAdminApiResponse = /** status 200 Successful Response */ any;
export type BecomeAdminApiArg = BecomeAdmin;
export type RevokeAdminApiResponse = /** status 200 Successful Response */ any;
export type RevokeAdminApiArg = void;
export type AccessResponse = {
  allowed: boolean;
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
export type ElevationStatus = "none" | "temporary" | "permanent";
export type AdminElevationResponse = {
  elevation: ElevationStatus;
  expiry?: string | null;
};
export type BecomeAdmin = {
  expiry: string;
};
export const {
  useCheckAccessQuery,
  useLazyCheckAccessQuery,
  useGetAdminElevationQuery,
  useLazyGetAdminElevationQuery,
  useBecomeAdminMutation,
  useRevokeAdminMutation,
} = injectedRtkApi;
