import { useCallback } from 'react';
import {
    type AssistantAction,
    type AssistantLink,
    type AssistantMessage,
    type AssistantStep,
    useGetAssistantChatsQuery,
    useLazyGetAssistantChatQuery,
    useSaveAssistantChatMutation,
} from '@/store/api/services/generated/assistantApi.ts';

export type ChatMessage = AssistantMessage & {
    id?: string;
    links?: AssistantLink[];
    steps?: AssistantStep[];
    actions?: AssistantAction[];
};

export function useChatHistory(skip: boolean) {
    const { data: { chats = [] } = {} } = useGetAssistantChatsQuery(undefined, { skip });
    const [saveChat] = useSaveAssistantChatMutation();
    const [getChat] = useLazyGetAssistantChatQuery();

    const save = useCallback(
        (id: string, messages: ChatMessage[]) =>
            saveChat({
                id,
                saveAssistantChatRequest: {
                    messages: messages.map(({ id: questionId, ...message }) => ({
                        ...message,
                        question_id: questionId,
                    })),
                },
            }),
        [saveChat],
    );

    const open = useCallback(
        async (id: string): Promise<ChatMessage[]> => {
            const { data } = await getChat(id);
            return (data?.messages ?? []).map(({ question_id, ...message }) => ({
                ...message,
                id: question_id ?? undefined,
            }));
        },
        [getChat],
    );

    return { chats, save, open };
}
