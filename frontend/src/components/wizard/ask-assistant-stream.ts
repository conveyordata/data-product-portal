import { AppConfig } from '@/config/app-config.ts';
import type {
    AskAssistantRequest,
    AskAssistantResponse,
    AssistantStep,
} from '@/store/api/services/generated/assistantApi.ts';
import { getRequestHeaders } from '@/store/common/axios-base-query.ts';

export class AssistantStreamError extends Error {}

function field(block: string, name: string) {
    return new RegExp(`^${name}: ?(.*)$`, 'm').exec(block)?.[1];
}

export async function askAssistantStream(
    body: AskAssistantRequest,
    onStep: (index: number, step: AssistantStep) => void,
    onAnswer: (text: string) => void,
): Promise<AskAssistantResponse> {
    const response = await fetch(`${AppConfig.getApiBaseURL()}/api/v2/assistant/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...getRequestHeaders() },
        body: JSON.stringify(body),
    });
    if (!response.ok || !response.body) {
        throw new AssistantStreamError(response.statusText);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
        for (let end = buffer.indexOf('\n\n'); end >= 0; end = buffer.indexOf('\n\n')) {
            const block = buffer.slice(0, end);
            buffer = buffer.slice(end + 2);
            const event = field(block, 'event');
            const data = JSON.parse(field(block, 'data') ?? 'null');
            if (event === 'step') onStep(data.index, { title: data.title, detail: data.detail });
            if (event === 'answer_delta') onAnswer(data.text);
            if (event === 'answer') return data;
            if (event === 'error') throw new AssistantStreamError(data.detail);
        }
    }
    throw new AssistantStreamError('The assistant stopped without an answer');
}
