import { describe, expect, it } from 'vitest';
import { isElevated } from '@/utils/admin.helper.ts';

describe('isElevated', () => {
    it.each([
        { admin: undefined, expected: false },
        { admin: { elevation: 'none' as const }, expected: false },
        { admin: { elevation: 'temporary' as const, expiry: '2099-01-01T00:00:00' }, expected: true },
        { admin: { elevation: 'permanent' as const }, expected: true },
    ])('is $expected for $admin', ({ admin, expected }) => {
        expect(isElevated(admin)).toBe(expected);
    });
});
