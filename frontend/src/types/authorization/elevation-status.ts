import type { ElevationStatus as ApiElevationStatus } from '@/store/api/services/generated/authorizationApi.ts';

export const ElevationStatus = {
    None: 'none',
    Temporary: 'temporary',
    Permanent: 'permanent',
} as const satisfies Record<string, ApiElevationStatus>;

export type ElevationStatus = (typeof ElevationStatus)[keyof typeof ElevationStatus];
