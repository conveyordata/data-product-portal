import type { api } from '@/store/api/services/generated/completeServiceApi.ts';
import { TagTypes } from '@/store/api/services/tag-types.ts';

type EndpointDefinitions = Parameters<typeof api.enhanceEndpoints>[0]['endpoints'];

export const configurationAllowedConsumersTags = {
    getPlugins: {
        providesTags: [TagTypes.Plugin],
    },
    updateAllowedConsumers: {
        invalidatesTags: [TagTypes.Plugin, TagTypes.OutputPort],
    },
} satisfies EndpointDefinitions;
