import { ArrowUpOutlined, HistoryOutlined, PlusOutlined } from '@ant-design/icons';
import {
    Alert,
    Button,
    Collapse,
    Drawer,
    Dropdown,
    Flex,
    type GetRef,
    Input,
    Select,
    Skeleton,
    Tooltip,
    Typography,
    theme,
} from 'antd';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useLocation } from 'react-router';
import { ActionCard } from '@/components/wizard/action-card.tsx';
import { AnswerRating } from '@/components/wizard/answer-rating.tsx';
import { askAssistantStream } from '@/components/wizard/ask-assistant-stream.ts';
import { AnswerText, SourceLink } from '@/components/wizard/assistant-link.tsx';
import { AssistantSteps } from '@/components/wizard/assistant-steps.tsx';
import { type ChatMessage, useChatHistory } from '@/components/wizard/chat-history.ts';
import { PrivacyNotice } from '@/components/wizard/privacy-notice.tsx';
import {
    AssistantRole,
    type AssistantStep,
    useGetAssistantStatusQuery,
} from '@/store/api/services/generated/assistantApi.ts';
import { dispatchNotification } from '@/utils/feedback.ts';

const MAX_MESSAGES = 19;
const MAX_MESSAGE_LENGTH = 4000;
const DRAWER_WIDTH = 492;
const MAX_QUESTION_LENGTH = 1000;

type Props = {
    title: string;
    open: boolean;
    onClose: () => void;
};

export function AssistantDrawer({ title, open, onClose }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const { pathname, search } = useLocation();
    const [chatId, setChatId] = useState<string>();
    const [messages, setMessages] = useState<ChatMessage[]>([]);
    const [question, setQuestion] = useState('');
    const [model, setModel] = useState<string>();
    const { data: status, isError, refetch } = useGetAssistantStatusQuery(undefined, { skip: !open });
    const [isLoading, setIsLoading] = useState(false);
    const [liveSteps, setLiveSteps] = useState<AssistantStep[]>([]);
    const [draft, setDraft] = useState('');
    const isReady = status?.consent_given ?? false;
    const { chats, save, open: openStoredChat } = useChatHistory(!open || !isReady);
    const endRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<GetRef<typeof Input.TextArea>>(null);

    useEffect(() => {
        if (messages.length || liveSteps.length) endRef.current?.scrollIntoView?.({ block: 'end' });
    }, [messages, liveSteps]);

    useEffect(() => {
        if (isReady) inputRef.current?.focus();
    }, [isReady]);

    const openChat = async (id?: string) => {
        if (isLoading) return;
        setChatId(id ?? crypto.randomUUID());
        setMessages(id ? await openStoredChat(id) : []);
        setQuestion('');
        inputRef.current?.focus();
    };

    useEffect(() => {
        if (chatId !== undefined || !chats.length) return;
        setChatId(chats[0].id);
        openStoredChat(chats[0].id).then(setMessages);
    }, [chatId, chats, openStoredChat]);

    const ask = async (content: string) => {
        if (!content.trim() || isLoading) return;
        const id = chatId ?? crypto.randomUUID();
        setChatId(id);
        const conversation: ChatMessage[] = [...messages, { role: AssistantRole.User, content: content.trim() }];
        setMessages(conversation);
        setQuestion('');
        setIsLoading(true);
        setLiveSteps([]);
        setDraft('');
        try {
            const {
                id: questionId,
                answer,
                links,
                steps,
                actions,
            } = await askAssistantStream(
                {
                    messages: conversation
                        .slice(-MAX_MESSAGES)
                        .map(({ role, content }) => ({ role, content: content.slice(0, MAX_MESSAGE_LENGTH) })),
                    page: pathname + search,
                    model: model ?? status?.models?.[0],
                    session_id: id,
                },
                (index, step) => setLiveSteps((current) => [...current.slice(0, index), step]),
                setDraft,
            );
            const answered = [
                ...conversation,
                { role: AssistantRole.Assistant, content: answer, id: questionId, links, steps, actions },
            ];
            setMessages(answered);
            save(id, answered);
        } catch (error) {
            refetch();
            dispatchNotification({
                title: error instanceof Error && error.message ? error.message : t('The assistant failed, try again'),
                type: 'error',
            });
            setMessages(messages);
            setQuestion(content);
        } finally {
            setIsLoading(false);
            setLiveSteps([]);
            setDraft('');
        }
    };

    return (
        <Drawer
            title={title}
            extra={
                <Flex gap="small">
                    <Tooltip title={t('New chat')}>
                        <Button
                            type="text"
                            icon={<PlusOutlined />}
                            aria-label={t('New chat')}
                            disabled={isLoading || !messages.length}
                            onClick={() => openChat()}
                        />
                    </Tooltip>
                    <Dropdown
                        disabled={isLoading || !chats.length}
                        trigger={['click']}
                        menu={{
                            selectable: true,
                            selectedKeys: chatId ? [chatId] : [],
                            items: chats.map(({ id, title }) => ({ key: id, label: title })),
                            onClick: ({ key }) => openChat(key),
                            style: { maxHeight: 360, overflowY: 'auto', maxWidth: DRAWER_WIDTH - 48 },
                        }}
                    >
                        <Tooltip title={t('Previous chats')}>
                            <Button type="text" icon={<HistoryOutlined />} aria-label={t('Previous chats')} />
                        </Tooltip>
                    </Dropdown>
                </Flex>
            }
            open={open}
            onClose={onClose}
            mask={false}
            size={DRAWER_WIDTH}
            closable={{ placement: 'end' }}
            afterOpenChange={(isOpen) => isOpen && inputRef.current?.focus()}
            footer={
                <Flex
                    vertical
                    gap="small"
                    style={{
                        border: `1px solid ${token.colorBorder}`,
                        borderRadius: token.borderRadiusLG,
                        padding: token.paddingXS,
                        background: token.colorBgContainer,
                    }}
                >
                    <Input.TextArea
                        ref={inputRef}
                        value={question}
                        onChange={(e) => setQuestion(e.target.value)}
                        onPressEnter={(e) => {
                            if (e.shiftKey) return;
                            e.preventDefault();
                            ask(question);
                        }}
                        autoSize={{ minRows: 2, maxRows: 8 }}
                        variant="borderless"
                        maxLength={MAX_QUESTION_LENGTH}
                        disabled={isLoading || !isReady}
                        placeholder={t('Ask about the portal')}
                        aria-label={t('Your question')}
                    />
                    <Flex justify="space-between" align="center">
                        {(status?.models?.length ?? 0) > 1 ? (
                            <Select
                                size="small"
                                variant="borderless"
                                value={model ?? status?.models?.[0]}
                                onChange={setModel}
                                options={status?.models?.map((value) => ({ value, label: value }))}
                                disabled={isLoading}
                                aria-label={t('AI model')}
                                popupMatchSelectWidth={false}
                                showSearch
                                style={{ maxWidth: '60%' }}
                            />
                        ) : (
                            <span />
                        )}
                        <Tooltip title={t('Ask')}>
                            <Button
                                type="primary"
                                shape="circle"
                                icon={<ArrowUpOutlined />}
                                onClick={() => ask(question)}
                                loading={isLoading}
                                disabled={!question.trim() || !isReady}
                                aria-label={t('Ask')}
                            />
                        </Tooltip>
                    </Flex>
                </Flex>
            }
        >
            <Flex vertical gap="middle" aria-live="polite">
                {!status && !isError && <Skeleton active />}
                {isError && (
                    <Alert type="error" showIcon title={t('The assistant is not available, try again later')} />
                )}
                {status && !status.configured && (
                    <Alert
                        type="error"
                        showIcon
                        title={t('The assistant is not set up on this portal')}
                        description={t('Ask an administrator of this portal to connect it to an AI model.')}
                    />
                )}
                {status?.recipient && !status.consent_given && <PrivacyNotice recipient={status.recipient} />}
                {isReady && messages.length === 0 && (
                    <Typography.Title level={5}>{t('What would you like to do today?')}</Typography.Title>
                )}
                {messages.map(({ role, content, id, links, steps, actions }, index) =>
                    role === AssistantRole.User ? (
                        <Flex
                            // biome-ignore lint/suspicious/noArrayIndexKey: messages are only ever appended
                            key={index}
                            justify="end"
                        >
                            <Typography.Text
                                style={{
                                    whiteSpace: 'pre-wrap',
                                    maxWidth: '85%',
                                    background: token.colorPrimary,
                                    color: token.colorTextLightSolid,
                                    borderRadius: token.borderRadiusLG,
                                    padding: `${token.paddingXS}px ${token.paddingSM}px`,
                                }}
                            >
                                {content}
                            </Typography.Text>
                        </Flex>
                    ) : (
                        <Flex
                            // biome-ignore lint/suspicious/noArrayIndexKey: messages are only ever appended
                            key={index}
                            vertical
                            gap="small"
                        >
                            {steps?.length ? (
                                <Collapse
                                    ghost
                                    size="small"
                                    items={[
                                        {
                                            key: 'steps',
                                            label: t('Steps ({{count}})', { count: steps.length }),
                                            children: <AssistantSteps steps={steps} />,
                                        },
                                    ]}
                                />
                            ) : null}
                            <AnswerText text={content} />
                            {actions?.map((action) => (
                                <ActionCard key={`${action.kind}-${action.path}`} action={action} />
                            ))}
                            {links?.length ? (
                                <Flex vertical gap={token.marginXXS}>
                                    <Typography.Text type="secondary">{t('Sources')}</Typography.Text>
                                    {links.map(({ title, url }) => (
                                        <SourceLink key={url} title={title} url={url} />
                                    ))}
                                </Flex>
                            ) : null}
                            {id && <AnswerRating id={id} model={model ?? status?.models?.[0]} />}
                        </Flex>
                    ),
                )}
                {isLoading && (
                    <Flex vertical gap="small">
                        <Typography.Text type="secondary">{t('Looking it up...')}</Typography.Text>
                        <AssistantSteps steps={liveSteps} />
                        {draft && <AnswerText text={draft} />}
                    </Flex>
                )}
                <div ref={endRef} />
            </Flex>
        </Drawer>
    );
}
