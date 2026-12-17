import { HttpStatusCode } from 'axios';
import { api } from '@/store/api/services/generated/completeServiceApi.ts';
import { STATIC_TAG_ID, TagTypes } from '@/store/api/services/tag-types.ts';
import { configurationAccessDurationsTags } from '@/store/api/services/tags/configurationAccessDurationsTags.ts';
import { configurationAccessModesTags } from '@/store/api/services/tags/configurationAccessModesTags.ts';
import { dataProductsOutputPortsInputPortsTags } from '@/store/api/services/tags/dataProductsOutputPortsInputPortsTags.ts';
import { dataProductOutputPortTags } from '@/store/api/services/tags/dataProductsOutputPortsTags.ts';
import { dataProductTechnicalAssetsTags } from '@/store/api/services/tags/dataProductsTechicalAssetsTags.ts';
import { dataProductTags } from '@/store/api/services/tags/dataProductTags.ts';
import { explorationTags } from '@/store/api/services/tags/explorationTags.ts';
import { graphTags } from '@/store/api/services/tags/graphTags.ts';
import { outputPortSearchTags } from '@/store/api/services/tags/outputPortsSearchApi.ts';
import { requestListTags } from '@/store/api/services/tags/requestTags.ts';
import { usersNotificationsTags } from '@/store/api/services/tags/usersNotificationsTags.ts';
import { usersTags } from '@/store/api/services/tags/usersTags.ts';

api.enhanceEndpoints({
    addTagTypes: Object.values(TagTypes),

    endpoints: {
        becomeAdmin: {
            invalidatesTags: (_, __) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.CurrentUser },
            ],
        },
        revokeAdmin: {
            invalidatesTags: (_, __) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.CurrentUser },
            ],
        },

        getRoles: {
            providesTags: [{ type: TagTypes.Role, id: STATIC_TAG_ID.LIST }],
        },
        createRole: {
            invalidatesTags: [{ type: TagTypes.Role, id: STATIC_TAG_ID.LIST }],
        },
        removeRole: {
            invalidatesTags: [{ type: TagTypes.Role, id: STATIC_TAG_ID.LIST }],
        },
        updateRole: {
            invalidatesTags: [{ type: TagTypes.Role, id: STATIC_TAG_ID.LIST }],
        },

        listGlobalRoleAssignments: {
            providesTags: (response) => {
                const individual = (response?.role_assignments || []).map((assignment) => ({
                    type: TagTypes.GlobalRoleAssignments,
                    id: assignment.id,
                }));

                return [...individual, { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST }];
            },
        },
        createGlobalRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: result?.id },
                { type: TagTypes.User, id: result?.user?.id },
            ],
        },
        modifyGlobalRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: result?.id },
                { type: TagTypes.User, id: result?.user?.id },
            ],
        },
        decideGlobalRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: result?.id },
                { type: TagTypes.User, id: result?.user?.id },
            ],
        },
        deleteGlobalRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: result?.id },
            ],
        },
        listDataProductRoleAssignments: {
            providesTags: (response) => {
                const items =
                    response?.role_assignments?.map((item) => ({
                        type: TagTypes.DataProductRoleAssignments,
                        id: item.id,
                    })) || [];
                return [...items, { type: TagTypes.DataProductRoleAssignments, id: STATIC_TAG_ID.LIST }];
            },
        },
        createDataProductRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: result?.id },
                { type: TagTypes.DataProduct, id: result?.data_product?.id },
                { type: TagTypes.History, id: result?.data_product?.id },
            ],
        },
        modifyDataProductRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: result?.id },
                { type: TagTypes.DataProduct, id: result?.data_product?.id },
                { type: TagTypes.History, id: result?.data_product?.id },
            ],
        },
        decideDataProductRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: result?.id },
                { type: TagTypes.DataProduct, id: result?.data_product?.id },
                { type: TagTypes.History, id: result?.data_product?.id },
                ...requestListTags,
            ],
        },
        requestDataProductRoleAssignment: {
            invalidatesTags: (result, _, { data_product_id }) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: result?.id },
                { type: TagTypes.DataProduct, id: data_product_id },
                { type: TagTypes.History, id: data_product_id },
                ...requestListTags,
            ],
        },
        deleteDataProductRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductRoleAssignments, id: result?.id },
                { type: TagTypes.DataProduct, id: result?.data_product_id },
                { type: TagTypes.History, id: result?.data_product_id },
            ],
        },

        createOutputPortRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: result?.id },
                { type: TagTypes.OutputPort, id: result?.output_port?.id },
                { type: TagTypes.History, id: result?.output_port?.id },
            ],
        },
        requestOutputPortRoleAssignment: {
            invalidatesTags: (result, _, { output_port_id }) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: result?.id },
                { type: TagTypes.OutputPort, id: output_port_id },
                { type: TagTypes.History, id: output_port_id },
            ],
        },
        modifyOutputPortRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: result?.id },
                { type: TagTypes.UserOutputPorts, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPort, id: result?.output_port?.id },
                { type: TagTypes.History, id: result?.output_port?.id },
            ],
        },
        decideOutputPortRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: result?.id },
                { type: TagTypes.UserOutputPorts, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPort, id: result?.output_port?.id },
                { type: TagTypes.History, id: result?.output_port?.id },
            ],
        },
        deleteOutputPortRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPortRoleAssignments, id: result?.id },
                { type: TagTypes.UserOutputPorts, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPort, id: result?.output_port_id },
                { type: TagTypes.History, id: result?.output_port_id },
            ],
        },
        listOutputPortRoleAssignments: {
            providesTags: (response) => {
                const items =
                    response?.role_assignments?.map((item) => ({
                        type: TagTypes.OutputPortRoleAssignments,
                        id: item.id,
                    })) || [];
                return [...items, { type: TagTypes.OutputPortRoleAssignments, id: STATIC_TAG_ID.LIST }];
            },
        },

        getDataProductsLifecycles: {
            providesTags: [{ type: TagTypes.DataProductLifecycle, id: STATIC_TAG_ID.LIST }],
        },
        createDataProductLifecycle: {
            invalidatesTags: [{ type: TagTypes.DataProductLifecycle, id: STATIC_TAG_ID.LIST }],
        },
        removeDataProductLifecycle: {
            invalidatesTags: [{ type: TagTypes.DataProductLifecycle, id: STATIC_TAG_ID.LIST }],
        },
        updateDataProductLifecycle: {
            invalidatesTags: [{ type: TagTypes.DataProductLifecycle, id: STATIC_TAG_ID.LIST }],
        },

        getOutputPortAccessTypes: {
            providesTags: [{ type: TagTypes.OutputPortAccessType, id: STATIC_TAG_ID.LIST }],
        },
        createOutputPortAccessType: {
            invalidatesTags: [{ type: TagTypes.OutputPortAccessType, id: STATIC_TAG_ID.LIST }],
        },
        removeOutputPortAccessType: {
            invalidatesTags: [{ type: TagTypes.OutputPortAccessType, id: STATIC_TAG_ID.LIST }],
        },
        updateOutputPortAccessType: {
            invalidatesTags: [
                { type: TagTypes.OutputPortAccessType, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.OutputPort },
                { type: TagTypes.TechnicalAsset },
                { type: TagTypes.DataProductTechnicalAssets },
                { type: TagTypes.DataProductOutputPorts },
                { type: TagTypes.DataProductInputPorts },
                { type: TagTypes.ExplorationInputPorts },
                { type: TagTypes.UserOutputPorts },
            ],
        },

        getDataProductsSettings: {
            providesTags: [{ type: TagTypes.DataProductSetting, id: STATIC_TAG_ID.LIST }],
        },
        createDataProductSetting: {
            invalidatesTags: [{ type: TagTypes.DataProductSetting, id: STATIC_TAG_ID.LIST }],
        },
        removeDataProductSetting: {
            invalidatesTags: [{ type: TagTypes.DataProductSetting, id: STATIC_TAG_ID.LIST }],
        },
        updateDataProductSetting: {
            invalidatesTags: [{ type: TagTypes.DataProductSetting, id: STATIC_TAG_ID.LIST }],
        },

        getDataProductsTypes: {
            providesTags: (response) => {
                return response?.data_product_types
                    ? [{ type: TagTypes.DataProductType, id: STATIC_TAG_ID.LIST }]
                    : [{ type: TagTypes.DataProductType, id: STATIC_TAG_ID.LIST }];
            },
        },
        getDataProductType: {
            providesTags: (response) => {
                return response?.id ? [{ type: TagTypes.DataProductType, id: response.id }] : [];
            },
        },
        createDataProductType: {
            invalidatesTags: [{ type: TagTypes.DataProductType, id: STATIC_TAG_ID.LIST }],
        },
        removeDataProductType: {
            invalidatesTags: [{ type: TagTypes.DataProductType, id: STATIC_TAG_ID.LIST }],
        },
        updateDataProductType: {
            invalidatesTags: (response) => [
                { type: TagTypes.DataProductType, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProductType, id: response?.id },
            ],
        },

        getDomains: {
            providesTags: [{ type: TagTypes.Domain, id: STATIC_TAG_ID.LIST }],
        },
        getDomain: {
            providesTags: (result) => [{ type: TagTypes.Domain, id: result?.id }],
        },
        createDomain: {
            invalidatesTags: [{ type: TagTypes.Domain, id: STATIC_TAG_ID.LIST }],
        },
        updateDomain: {
            invalidatesTags: [
                { type: TagTypes.Domain, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProduct },
                { type: TagTypes.OutputPort },
                { type: TagTypes.UserOutputPorts },
            ],
        },
        removeDomain: {
            transformResponse: (_, meta) => meta?.status === HttpStatusCode.Accepted,
            invalidatesTags: [{ type: TagTypes.Domain, id: STATIC_TAG_ID.LIST }],
        },
        migrateDomain: {
            invalidatesTags: (_, __, { fromId, toId }) => [
                { type: TagTypes.Domain, id: fromId },
                { type: TagTypes.Domain, id: toId },
                { type: TagTypes.DataProduct as const },
                { type: TagTypes.OutputPort as const },
                { type: TagTypes.UserOutputPorts as const },
            ],
        },

        getTags: {
            providesTags: [{ type: TagTypes.Tags as const, id: STATIC_TAG_ID.LIST }],
        },
        createTag: {
            invalidatesTags: [{ type: TagTypes.Tags, id: STATIC_TAG_ID.LIST }],
        },
        updateTag: {
            invalidatesTags: [
                { type: TagTypes.Tags, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProduct as const },
                { type: TagTypes.OutputPort as const },
                { type: TagTypes.TechnicalAsset as const },
            ],
        },
        removeTag: {
            invalidatesTags: [
                { type: TagTypes.Tags, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.DataProduct as const },
                { type: TagTypes.OutputPort as const },
                { type: TagTypes.TechnicalAsset as const },
            ],
        },

        getThemeSettings: {
            providesTags: [{ type: TagTypes.ThemeSettings }],
        },
        updateThemeSettings: {
            invalidatesTags: [{ type: TagTypes.ThemeSettings }],
        },

        getAssistantStatus: {
            providesTags: [TagTypes.Assistant],
        },
        giveAssistantConsent: {
            invalidatesTags: [TagTypes.Assistant],
        },
        askAssistant: {
            invalidatesTags: (_, error) => (error ? [TagTypes.Assistant] : []),
        },
        getAssistantChats: {
            providesTags: [TagTypes.AssistantChat],
        },
        saveAssistantChat: {
            invalidatesTags: [TagTypes.AssistantChat],
        },

        ...dataProductOutputPortTags,
        ...dataProductTechnicalAssetsTags,
        ...dataProductTags,
        ...usersNotificationsTags,
        ...usersTags,
        ...dataProductsOutputPortsInputPortsTags,
        ...explorationTags,
        ...configurationAccessDurationsTags,
        ...configurationAccessModesTags,
        ...outputPortSearchTags,
        ...graphTags,
    },
});
