import { useEffect } from 'react';
import { shallowEqual, useSelector } from 'react-redux';
import { type AppDispatch, type RootState, useAppDispatch } from '@/store';

type Endpoint<Arg, Data> = {
    initiate: (
        arg: Arg,
        options: { forceRefetch: boolean },
    ) => (
        dispatch: AppDispatch,
        getState: () => RootState,
        extra: unknown,
    ) => {
        unsubscribe: () => void;
    };
    select: (arg: Arg) => (state: RootState) => { data?: Data; isLoading: boolean; isUninitialized: boolean };
};

export function useEndpointForEach<Arg, Data>(endpoint: Endpoint<Arg, Data>, args: Arg[]) {
    const dispatch = useAppDispatch();
    const key = JSON.stringify(args);

    useEffect(() => {
        const subscriptions = (JSON.parse(key) as Arg[]).map((arg) =>
            dispatch(endpoint.initiate(arg, { forceRefetch: true })),
        );
        return () => {
            for (const { unsubscribe } of subscriptions) unsubscribe();
        };
    }, [dispatch, endpoint, key]);

    const data = useSelector((state: RootState) => args.map((arg) => endpoint.select(arg)(state).data), shallowEqual);
    const isLoading = useSelector((state: RootState) =>
        args.some((arg) => {
            const query = endpoint.select(arg)(state);
            return query.isLoading || query.isUninitialized;
        }),
    );
    return { data, isLoading };
}
