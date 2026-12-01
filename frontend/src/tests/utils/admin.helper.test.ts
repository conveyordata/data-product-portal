import { describe, expect, it } from 'vitest';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { isElevated } from '@/utils/admin.helper.ts';

describe('isElevated', () => {
    it.each([
        { admin: undefined, expected: false },
        { admin: { elevation: ElevationStatus.None }, expected: false },
        { admin: { elevation: ElevationStatus.Temporary, expiry: '2099-01-01T00:00:00' }, expected: true },
        { admin: { elevation: ElevationStatus.Permanent }, expected: true },
    ])('is $expected for $admin', ({ admin, expected }) => {
        expect(isElevated(admin)).toBe(expected);
    });
});
