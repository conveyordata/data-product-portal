import { describe, expect, it } from 'vitest';
import { dataProductTechnicalAssetsTags } from '@/store/api/services/tags/dataProductsTechicalAssetsTags.ts';

describe('dataProductTechnicalAssetsTags', () => {
    it('suppresses the generic toast when creating a technical asset', () => {
        expect(dataProductTechnicalAssetsTags.createTechnicalAsset.extraOptions).toEqual({
            suppressErrorToast: true,
        });
    });

    it('suppresses the generic toast when validating Technical Asset configuration', () => {
        expect(dataProductTechnicalAssetsTags.validateTechnicalAssetConfiguration.extraOptions).toEqual({
            suppressErrorToast: true,
        });
    });

    it('suppresses the generic toast when validating configuration of a new Technical Asset', () => {
        expect(dataProductTechnicalAssetsTags.validateNewTechnicalAssetConfiguration.extraOptions).toEqual({
            suppressErrorToast: true,
        });
    });

    it('suppresses the generic toast when previewing the access path of a new Technical Asset', () => {
        expect(dataProductTechnicalAssetsTags.renderTechnicalAssetAccessPath.extraOptions).toEqual({
            suppressErrorToast: true,
        });
    });
});
