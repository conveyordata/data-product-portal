import type { api } from '@/store/api/services/generated/completeServiceApi.ts';
import { TagTypes } from '@/store/api/services/tag-types.ts';

type EndpointDefinitions = Parameters<typeof api.enhanceEndpoints>[0]['endpoints'];

export const configurationTechnicalAssetSharingTags = {
    getPlugins: {
        providesTags: [TagTypes.Plugin],
    },
    updateTechnicalAssetSharing: {
        invalidatesTags: [TagTypes.Plugin],
    },
} satisfies EndpointDefinitions;
