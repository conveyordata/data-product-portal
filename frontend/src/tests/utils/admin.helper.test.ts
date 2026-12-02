import { describe, expect, it } from 'vitest';
import { ElevationStatus } from '@/types/authorization/elevation-status.ts';
import { isElevated, temporaryExpiry } from '@/utils/admin.helper.ts';

describe('isElevated', () => {
    it.each([
        { admin: undefined, expected: false },
        { admin: { elevation: ElevationStatus.None }, expected: false },
        { admin: { elevation: ElevationStatus.Temporary, expiry: '2099-01-01T00:00:00Z' }, expected: true },
        { admin: { elevation: ElevationStatus.Permanent }, expected: true },
    ])('is $expected for $admin', ({ admin, expected }) => {
        expect(isElevated(admin)).toBe(expected);
    });
});

describe('temporaryExpiry', () => {
    it.each([
        { admin: undefined, expected: undefined },
        { admin: { elevation: ElevationStatus.None }, expected: undefined },
        { admin: { elevation: ElevationStatus.Permanent }, expected: undefined },
        {
            admin: { elevation: ElevationStatus.Temporary, expiry: '2099-01-01T00:00:00Z' },
            expected: Date.UTC(2099, 0, 1),
        },
    ])('is $expected for $admin', ({ admin, expected }) => {
        expect(temporaryExpiry(admin)?.getTime()).toBe(expected);
    });
});
