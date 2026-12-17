import { api } from "@/store/api/services/generated/graphApi";
const injectedRtkApi = api.injectEndpoints({
  endpoints: (build) => ({
    getAssistantStatus: build.query<
      GetAssistantStatusApiResponse,
      GetAssistantStatusApiArg
    >({
      query: () => ({ url: `/api/v2/assistant` }),
    }),
    askAssistant: build.mutation<AskAssistantApiResponse, AskAssistantApiArg>({
      query: (queryArg) => ({
        url: `/api/v2/assistant`,
        method: "POST",
        body: queryArg,
      }),
    }),
    getAssistantSettings: build.query<
      GetAssistantSettingsApiResponse,
      GetAssistantSettingsApiArg
    >({
      query: () => ({ url: `/api/v2/assistant/settings` }),
    }),
    updateAssistantSettings: build.mutation<
      UpdateAssistantSettingsApiResponse,
      UpdateAssistantSettingsApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/assistant/settings`,
        method: "PUT",
        body: queryArg,
      }),
    }),
    askAssistantStream: build.mutation<
      AskAssistantStreamApiResponse,
      AskAssistantStreamApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/assistant/stream`,
        method: "POST",
        body: queryArg,
      }),
    }),
    giveAssistantConsent: build.mutation<
      GiveAssistantConsentApiResponse,
      GiveAssistantConsentApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/assistant/consent`,
        method: "POST",
        body: queryArg,
      }),
    }),
    getAssistantChats: build.query<
      GetAssistantChatsApiResponse,
      GetAssistantChatsApiArg
    >({
      query: () => ({ url: `/api/v2/assistant/chats` }),
    }),
    getAssistantChat: build.query<
      GetAssistantChatApiResponse,
      GetAssistantChatApiArg
    >({
      query: (queryArg) => ({ url: `/api/v2/assistant/chats/${queryArg}` }),
    }),
    saveAssistantChat: build.mutation<
      SaveAssistantChatApiResponse,
      SaveAssistantChatApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/assistant/chats/${queryArg.id}`,
        method: "PUT",
        body: queryArg.saveAssistantChatRequest,
      }),
    }),
    rateAssistantAnswer: build.mutation<
      RateAssistantAnswerApiResponse,
      RateAssistantAnswerApiArg
    >({
      query: (queryArg) => ({
        url: `/api/v2/assistant/questions/${queryArg.id}/rating`,
        method: "PUT",
        body: queryArg.rateAssistantAnswerRequest,
      }),
    }),
  }),
  overrideExisting: false,
});
export { injectedRtkApi as api };
export type GetAssistantStatusApiResponse =
  /** status 200 Successful Response */ AssistantStatusResponse;
export type GetAssistantStatusApiArg = void;
export type AskAssistantApiResponse =
  /** status 200 Successful Response */ AskAssistantResponse;
export type AskAssistantApiArg = AskAssistantRequest;
export type GetAssistantSettingsApiResponse =
  /** status 200 Successful Response */ AssistantSettings;
export type GetAssistantSettingsApiArg = void;
export type UpdateAssistantSettingsApiResponse =
  /** status 200 Successful Response */ any;
export type UpdateAssistantSettingsApiArg = UpdateAssistantSettingsRequest;
export type AskAssistantStreamApiResponse =
  /** status 200 Successful Response */ any;
export type AskAssistantStreamApiArg = AskAssistantRequest;
export type GiveAssistantConsentApiResponse =
  /** status 200 Successful Response */ any;
export type GiveAssistantConsentApiArg = GiveAssistantConsentRequest;
export type GetAssistantChatsApiResponse =
  /** status 200 Successful Response */ AssistantChatsResponse;
export type GetAssistantChatsApiArg = void;
export type GetAssistantChatApiResponse =
  /** status 200 Successful Response */ AssistantChat;
export type GetAssistantChatApiArg = string;
export type SaveAssistantChatApiResponse =
  /** status 200 Successful Response */ any;
export type SaveAssistantChatApiArg = {
  id: string;
  saveAssistantChatRequest: SaveAssistantChatRequest;
};
export type RateAssistantAnswerApiResponse =
  /** status 200 Successful Response */ any;
export type RateAssistantAnswerApiArg = {
  id: string;
  rateAssistantAnswerRequest: RateAssistantAnswerRequest;
};
export type AssistantStatusResponse = {
  configured: boolean;
  recipient: string | null;
  consent_given: boolean;
  models?: string[];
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
export type AssistantLink = {
  title: string;
  url: string;
};
export type AssistantStep = {
  title: string;
  detail: string;
};
export type AssistantAction = {
  kind: Kind;
  title: string;
  path: string;
  prefill?: {
    [key: string]: string;
  };
  output_port_id?: string | null;
  data_product_id?: string | null;
  request_id?: string | null;
};
export type AskAssistantResponse = {
  id: string;
  answer: string;
  links: AssistantLink[];
  steps?: AssistantStep[];
  actions?: AssistantAction[];
};
export type AssistantMessage = {
  role: AssistantRole;
  content: string;
};
export type AskAssistantRequest = {
  messages: AssistantMessage[];
  page?: string | null;
  model?: string | null;
  session_id?: string | null;
};
export type AssistantSettings = {
  organisation_context: string;
};
export type UpdateAssistantSettingsRequest = {
  organisation_context: string;
};
export type GiveAssistantConsentRequest = {
  recipient: string;
};
export type AssistantChatSummary = {
  id: string;
  title: string;
  updated_at: string;
};
export type AssistantChatsResponse = {
  chats: AssistantChatSummary[];
};
export type AssistantChatMessage = {
  role: AssistantRole;
  content: string;
  question_id?: string | null;
  links?: AssistantLink[];
  steps?: AssistantStep[];
  actions?: AssistantAction[];
};
export type AssistantChat = {
  id: string;
  title: string;
  updated_at: string;
  messages: AssistantChatMessage[];
};
export type SaveAssistantChatRequest = {
  messages: AssistantChatMessage[];
};
export type RateAssistantAnswerRequest = {
  helpful: boolean;
  reason?: AssistantRatingReason | null;
  comment?: string | null;
};
export enum Kind {
  RequestAccess = "request_access",
  ReviewRequest = "review_request",
  CreateDataProduct = "create_data_product",
  EditDataProduct = "edit_data_product",
  EditExploration = "edit_exploration",
  CreateOutputPort = "create_output_port",
  EditOutputPort = "edit_output_port",
  CreateTechnicalAsset = "create_technical_asset",
  EditTechnicalAsset = "edit_technical_asset",
  LinkTechnicalAsset = "link_technical_asset",
  AddTeamMember = "add_team_member",
  JoinTeam = "join_team",
  PostAnnouncement = "post_announcement",
}
export enum AssistantRole {
  User = "user",
  Assistant = "assistant",
}
export enum AssistantRatingReason {
  Wrong = "wrong",
  OffTopic = "off_topic",
  NoSource = "no_source",
  Unclear = "unclear",
  Other = "other",
}
export const {
  useGetAssistantStatusQuery,
  useLazyGetAssistantStatusQuery,
  useAskAssistantMutation,
  useGetAssistantSettingsQuery,
  useLazyGetAssistantSettingsQuery,
  useUpdateAssistantSettingsMutation,
  useAskAssistantStreamMutation,
  useGiveAssistantConsentMutation,
  useGetAssistantChatsQuery,
  useLazyGetAssistantChatsQuery,
  useGetAssistantChatQuery,
  useLazyGetAssistantChatQuery,
  useSaveAssistantChatMutation,
  useRateAssistantAnswerMutation,
} = injectedRtkApi;
