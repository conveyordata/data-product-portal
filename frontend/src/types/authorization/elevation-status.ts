import type { ElevationStatus as ApiElevationStatus } from '@/store/api/services/generated/authorizationApi.ts';

export const ElevationStatus = {
    None: 'none' as ApiElevationStatus,
    Temporary: 'temporary' as ApiElevationStatus,
    Permanent: 'permanent' as ApiElevationStatus,
} as const;

export type ElevationStatus = (typeof ElevationStatus)[keyof typeof ElevationStatus];
