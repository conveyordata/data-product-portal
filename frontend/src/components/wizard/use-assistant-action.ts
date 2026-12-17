import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router';
import type { AssistantAction } from '@/store/api/services/generated/assistantApi.ts';

export type AssistantNavigationState = { assistant?: AssistantAction };

export function useAssistantAction(kind: AssistantAction['kind']) {
    const location = useLocation();
    const navigate = useNavigate();
    const action = (location.state as AssistantNavigationState | null)?.assistant;
    const done = useCallback(
        () => navigate(`${location.pathname}${location.search}`, { replace: true, state: null }),
        [navigate, location.pathname, location.search],
    );
    return [action?.kind === kind ? action : undefined, done] as const;
}

export function useAssistantModal(
    kind: AssistantAction['kind'],
    onOpen: () => void,
    matches: (action: AssistantAction) => boolean = () => true,
) {
    const [action, done] = useAssistantAction(kind);
    const [opened, setOpened] = useState<AssistantAction>();
    const handled = useRef<AssistantAction>(undefined);
    useEffect(() => {
        if (!action || action === handled.current || !matches(action)) return;
        handled.current = action;
        setOpened(action);
        onOpen();
        done();
    }, [action, done, onOpen, matches]);
    return opened;
}

export function useAssistantPrefill(kind: AssistantAction['kind']) {
    const [action, done] = useAssistantAction(kind);
    const [prefill] = useState(action?.prefill);
    useEffect(() => {
        if (action) done();
    }, [action, done]);
    return prefill;
}
