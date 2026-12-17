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

const MAX_SAVED_MESSAGES = 200;
const MAX_SAVED_LENGTH = 20000;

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
                    messages: messages.slice(-MAX_SAVED_MESSAGES).map(({ id: questionId, ...message }) => ({
                        ...message,
                        content: message.content.slice(0, MAX_SAVED_LENGTH),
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
