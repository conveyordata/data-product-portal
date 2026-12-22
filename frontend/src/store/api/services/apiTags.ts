import { HttpStatusCode } from 'axios';
import { api } from '@/store/api/services/generated/completeServiceApi.ts';
import { STATIC_TAG_ID, TagTypes } from '@/store/api/services/tag-types.ts';
import { configurationAccessDurationsTags } from '@/store/api/services/tags/configurationAccessDurationsTags.ts';
import { configurationAccessModesTags } from '@/store/api/services/tags/configurationAccessModesTags.ts';
import { dataProductsOutputPortsInputPortsTags } from '@/store/api/services/tags/dataProductsOutputPortsInputPortsTags.ts';
import { dataProductOutputPortTags } from '@/store/api/services/tags/dataProductsOutputPortsTags.ts';
import { dataProductsSearchTags } from '@/store/api/services/tags/dataProductsSearchTags.ts';
import { dataProductTechnicalAssetsTags } from '@/store/api/services/tags/dataProductsTechicalAssetsTags.ts';
import { dataProductTags } from '@/store/api/services/tags/dataProductTags.ts';
import { explorationTags } from '@/store/api/services/tags/explorationTags.ts';
import { graphTags } from '@/store/api/services/tags/graphTags.ts';
import { identitiesTags } from '@/store/api/services/tags/identitiesTags.ts';
import { requestListTags } from '@/store/api/services/tags/requestTags.ts';
import { usersNotificationsTags } from '@/store/api/services/tags/usersNotificationsTags.ts';
import { usersTags } from '@/store/api/services/tags/usersTags.ts';

api.enhanceEndpoints({
    addTagTypes: Object.values(TagTypes),

    endpoints: {
        getGovernance: {
            extraOptions: { suppressErrorToast: true },
            providesTags: (_, __, id) => [
                { type: TagTypes.DataProductOutputPorts, id },
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                TagTypes.Access,
            ],
        },
        getGovernanceHistory: {
            extraOptions: { suppressErrorToast: true },
            providesTags: (_, __, { id }) => [
                { type: TagTypes.DataProductOutputPorts, id },
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                TagTypes.Access,
            ],
        },
        checkAccess: {
            providesTags: [TagTypes.Access],
        },
        getAdminElevation: {
            providesTags: [TagTypes.AdminElevation],
        },
        becomeAdmin: {
            invalidatesTags: (_, __) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.CurrentUser },
                TagTypes.Access,
                TagTypes.AdminElevation,
            ],
        },
        revokeAdmin: {
            invalidatesTags: (_, __) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.CurrentUser },
                TagTypes.Access,
                TagTypes.AdminElevation,
            ],
        },

        getRoles: {
            providesTags: [{ type: TagTypes.Role, id: STATIC_TAG_ID.LIST }],
        },
        createRole: {
            invalidatesTags: [{ type: TagTypes.Role, id: STATIC_TAG_ID.LIST }, TagTypes.Access],
        },
        removeRole: {
            invalidatesTags: [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                TagTypes.Access,
            ],
        },
        updateRole: {
            invalidatesTags: [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                TagTypes.Access,
            ],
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
                { type: TagTypes.User, id: result?.identity?.type === 'user' ? result.identity.id : undefined },
                TagTypes.Access,
            ],
        },
        modifyGlobalRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: result?.id },
                { type: TagTypes.User, id: result?.identity?.type === 'user' ? result.identity.id : undefined },
                TagTypes.Access,
            ],
        },
        decideGlobalRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: result?.id },
                { type: TagTypes.User, id: result?.identity?.type === 'user' ? result.identity.id : undefined },
                TagTypes.Access,
            ],
        },
        deleteGlobalRoleAssignment: {
            invalidatesTags: (result) => [
                { type: TagTypes.Role, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: STATIC_TAG_ID.LIST },
                { type: TagTypes.GlobalRoleAssignments, id: result?.id },
                TagTypes.Access,
            ],
        },
        createDomainRoleAssignment: {
            invalidatesTags: [TagTypes.Access],
        },
        modifyDomainRoleAssignment: {
            invalidatesTags: [TagTypes.Access],
        },
        deleteDomainRoleAssignment: {
            invalidatesTags: [TagTypes.Access],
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
                ...requestListTags,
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
            providesTags: (_, __, action) => [
                { type: TagTypes.Domain, id: STATIC_TAG_ID.LIST },
                ...(action === undefined ? [] : [TagTypes.Access]),
            ],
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

        ...dataProductOutputPortTags,
        ...dataProductTechnicalAssetsTags,
        ...dataProductTags,
        ...usersNotificationsTags,
        ...usersTags,
        ...identitiesTags,
        ...dataProductsOutputPortsInputPortsTags,
        ...explorationTags,
        ...configurationAccessDurationsTags,
        ...configurationAccessModesTags,
        ...dataProductsSearchTags,
        ...graphTags,
    },
});
