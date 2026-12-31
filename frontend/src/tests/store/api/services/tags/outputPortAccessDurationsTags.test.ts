import { HttpResponse, http } from 'msw';
import { describe, expect, it } from 'vitest';
import { api } from '@/store/api/services/generated/completeServiceApi.ts';
import {
    AccessDurationConsumerType,
    AccessDurationType,
} from '@/store/api/services/generated/configurationAccessDurationsApi.ts';
import type { OutputPortUpdate } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import { server } from '@/tests/mocks/server.ts';
import { createTestStore, waitFor } from '@/tests/test-utils.tsx';

type Store = ReturnType<typeof createTestStore>;

describe('Output Port access duration tags', () => {
    it.each<[string, (store: Store) => Promise<unknown>]>([
        [
            'updating the Output Port',
            (store) =>
                store.dispatch(
                    api.endpoints.updateOutputPort.initiate({
                        dataProductId: 'dp1',
                        id: 'op1',
                        outputPortUpdate: {} as OutputPortUpdate,
                    }),
                ),
        ],
        [
            'changing the access duration policy',
            (store) =>
                store.dispatch(
                    api.endpoints.updateAccessDuration.initiate({
                        consumerType: AccessDurationConsumerType.Identities,
                        accessDurationUpdate: {
                            access_duration_type: AccessDurationType.TimeBound,
                            days: 30,
                            alternative_allowed: false,
                        },
                    }),
                ),
        ],
    ])('loads the access durations again after %s', async (_, mutate) => {
        let loads = 0;
        server.use(
            http.get('*/api/v2/data_products/dp1/output_ports/op1/access_durations', () => {
                loads += 1;
                return HttpResponse.json({});
            }),
            http.put('*/api/v2/*', () => HttpResponse.json({})),
        );
        const store = createTestStore();
        await store.dispatch(api.endpoints.getOutputPortAccessDurations.initiate({ dataProductId: 'dp1', id: 'op1' }));
        expect(loads).toBe(1);

        await mutate(store);

        await waitFor(() => expect(loads).toBe(2));
    });
});
