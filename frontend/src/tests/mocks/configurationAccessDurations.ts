import { HttpResponse, http } from 'msw';
import {
    type AccessDuration,
    AccessDurationConsumerType,
    AccessDurationType,
} from '@/store/api/services/generated/configurationAccessDurationsApi.ts';
import { server } from '@/tests/mocks/server.ts';

export const mockAccessDurations: AccessDuration[] = [
    {
        id: '1',
        consumer_type: AccessDurationConsumerType.DataProducts,
        access_duration_type: AccessDurationType.Permanent,
        days: null,
        is_default: true,
    },
    {
        id: '2',
        consumer_type: AccessDurationConsumerType.Explorations,
        access_duration_type: AccessDurationType.TimeBound,
        days: 30,
        is_default: true,
    },
    {
        id: '3',
        consumer_type: AccessDurationConsumerType.Identities,
        access_duration_type: AccessDurationType.Permanent,
        days: null,
        is_default: true,
    },
];

const endpoint = '*/api/v2/configuration/access_durations';
export const mockAccessDurationsGet = (accessDurations: AccessDuration[] = mockAccessDurations) => {
    server.use(http.get(endpoint, () => HttpResponse.json({ access_durations: accessDurations })));
};

export const mockTimeBoundAccessEnabled = (enabled = true) => {
    server.use(http.get('*/api/v2/configuration/access_durations/enabled', () => HttpResponse.json({ enabled })));
};

export const mockExpiringSoonThreshold = (days = 14) => {
    server.use(http.get(`${endpoint}/expiring_soon_threshold`, () => HttpResponse.json({ days })));
};

export const mockUpdateAccessDuration = (savedAccessDurations: AccessDuration[] = mockAccessDurations) => {
    server.use(
        http.put('*/api/v2/configuration/access_durations/:consumerType', () => {
            return HttpResponse.json(savedAccessDurations);
        }),
    );
};
