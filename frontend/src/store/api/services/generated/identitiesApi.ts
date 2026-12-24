import { api } from "@/store/api/services/generated/machineUsersApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    requestInputPortsForIdentities: build.mutation<
      RequestInputPortsForIdentitiesApiResponse,
      RequestInputPortsForIdentitiesApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/identities/input_ports`,
        method: "POST",
        body: queryArg,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type RequestInputPortsForIdentitiesApiResponse =
  /** status 200 Successful Response */ RequestInputPortsForIdentitiesResponse;
export type RequestInputPortsForIdentitiesApiArg =
  RequestInputPortsForIdentitiesRequest;
export type RequestInputPortsForIdentitiesResponse = {
  input_port_ids: string[];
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
export type RequestInputPortsForAbstractDataProductRequestItem = {
  output_port_id: string;
  access_mode_id?: string | null;
};
export type RequestInputPortsForIdentitiesRequest = {
  consuming_identity_ids: string[];
  output_ports: RequestInputPortsForAbstractDataProductRequestItem[];
  justification: string;
};
export const { useRequestInputPortsForIdentitiesMutation } = injectedRtkApi;
