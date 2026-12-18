import { ArrowUpOutlined, HistoryOutlined, PlusOutlined, SettingOutlined } from '@ant-design/icons';
import {
    Alert,
    Button,
    Collapse,
    ConfigProvider,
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
import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useLocation } from 'react-router';
import { ActionCard } from '@/components/wizard/action-card.tsx';
import { AnswerRating } from '@/components/wizard/answer-rating.tsx';
import { askAssistantStream } from '@/components/wizard/ask-assistant-stream.ts';
import { AnswerText, SourceLink } from '@/components/wizard/assistant-link.tsx';
import { AssistantSteps } from '@/components/wizard/assistant-steps.tsx';
import { type ChatMessage, useChatHistory } from '@/components/wizard/chat-history.ts';
import { HATS, HatType } from '@/components/wizard/living-portal/hats.tsx';
import { PrivacyNotice } from '@/components/wizard/privacy-notice.tsx';
import {
    AssistantRole,
    type AssistantStep,
    useGetAssistantStatusQuery,
} from '@/store/api/services/generated/assistantApi.ts';
import { dispatchNotification } from '@/utils/feedback.ts';
import styles from './assistant-drawer.module.scss';
import { useMidnightColors } from './living-portal/living-portal.tsx';

const MAX_MESSAGES = 19;
const MAX_MESSAGE_LENGTH = 4000;
export const DRAWER_WIDTH = 492;
export const DRAWER_MIN_WIDTH = 380;
export const DRAWER_MAX_WIDTH = 960;
const MAX_QUESTION_LENGTH = 1000;

type Props = {
    title: string;
    open: boolean;
    onClose: () => void;
    width?: number;
    onResize?: (width: number) => void;
    onLoadingChange?: (isLoading: boolean) => void;
    hat: HatType;
    onHatChange: (hat: HatType) => void;
};

export function AssistantDrawer({
    title,
    open,
    onClose,
    width = DRAWER_WIDTH,
    onResize,
    onLoadingChange,
    hat,
    onHatChange,
}: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const { pathname, search } = useLocation();
    const [chatId, setChatId] = useState<string>();
    const [messages, setMessages] = useState<ChatMessage[]>([]);
    const [question, setQuestion] = useState('');
    const [model, setModel] = useState<string>();
    const { data: status, isError, refetch } = useGetAssistantStatusQuery(undefined, { skip: !open });
    const [isLoading, setIsLoading] = useState(false);

    useEffect(() => onLoadingChange?.(isLoading), [isLoading, onLoadingChange]);
    const midnight = useMidnightColors();
    const radius = token.borderRadiusLG * 2;
    const answerCard = { padding: `${token.paddingXS}px 0` };
    const [liveSteps, setLiveSteps] = useState<AssistantStep[]>([]);
    const [draft, setDraft] = useState('');
    const isReady = status?.consent_given ?? false;
    const hatLabels: Record<HatType, string> = {
        [HatType.None]: t('No hat'),
        [HatType.Christmas]: t('Christmas hat'),
        [HatType.Builder]: t("Builder's hat"),
        [HatType.Sun]: t('Sunhat'),
        [HatType.Wizard]: t('Wizard hat'),
        [HatType.TopHat]: t('Top hat'),
        [HatType.Crown]: t('Crown'),
        [HatType.Cowboy]: t('Cowboy hat'),
        [HatType.Chef]: t("Chef's hat"),
        [HatType.Pirate]: t('Pirate hat'),
        [HatType.Viking]: t('Viking helmet'),
        [HatType.PropellerBeanie]: t('Propeller beanie'),
        [HatType.GraduationCap]: t('Graduation cap'),
        [HatType.Wig]: t('Wig'),
        [HatType.ClownWig]: t('Clown wig'),
    };
    const { chats, save, open: openStoredChat } = useChatHistory(!open || !isReady);
    const endRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<GetRef<typeof Input.TextArea>>(null);
    const focusQuestion = useCallback(() => {
        const active = document.activeElement;
        if (!(active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement)) inputRef.current?.focus();
    }, []);

    const stickToEnd = useRef(true);

    useEffect(() => {
        const body = endRef.current?.closest('.ant-drawer-body');
        if (!open || !body) return;
        const onScroll = () => {
            stickToEnd.current = body.scrollHeight - body.scrollTop - body.clientHeight < 48;
        };
        body.addEventListener('scroll', onScroll);
        return () => body.removeEventListener('scroll', onScroll);
    }, [open]);

    useEffect(() => {
        const body = endRef.current?.closest('.ant-drawer-body');
        if (body && stickToEnd.current && (messages.length || liveSteps.length || draft)) {
            body.scrollTop = body.scrollHeight;
        }
    }, [messages, liveSteps, draft]);

    useEffect(() => {
        if (isReady && !isLoading) focusQuestion();
    }, [isReady, isLoading, focusQuestion]);

    const openChat = async (id?: string) => {
        if (isLoading) return;
        setChatId(id ?? crypto.randomUUID());
        setMessages(id ? await openStoredChat(id) : []);
        setQuestion('');
        inputRef.current?.focus();
    };

    useEffect(() => {
        if (chatId !== undefined || !chats.length || isLoading) return;
        const id = chats[0].id;
        setIsLoading(true);
        openStoredChat(id)
            .then((stored) => {
                setChatId(id);
                setMessages(stored);
            })
            .finally(() => setIsLoading(false));
    }, [chatId, chats, openStoredChat, isLoading]);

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
        stickToEnd.current = true;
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
                <ConfigProvider
                    theme={{
                        components: {
                            Button: {
                                textTextColor: token.colorTextLightSolid,
                                textTextHoverColor: token.colorTextLightSolid,
                                textHoverBg: 'rgba(255, 255, 255, 0.15)',
                            },
                        },
                    }}
                >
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
                                style: { maxHeight: 360, overflowY: 'auto', maxWidth: width - 48 },
                            }}
                        >
                            <Tooltip title={t('Previous chats')}>
                                <Button type="text" icon={<HistoryOutlined />} aria-label={t('Previous chats')} />
                            </Tooltip>
                        </Dropdown>
                        <Dropdown
                            trigger={['click']}
                            menu={{
                                selectable: true,
                                selectedKeys: [hat],
                                items: [
                                    {
                                        type: 'group',
                                        label: t('Hat'),
                                        children: Object.values(HatType).map((value) => {
                                            const Hat = value === HatType.None ? undefined : HATS[value].Hat;
                                            return {
                                                key: value,
                                                label: hatLabels[value],
                                                icon: (
                                                    <span
                                                        style={{
                                                            display: 'inline-block',
                                                            width: 24,
                                                            height: 21,
                                                            overflow: 'hidden',
                                                        }}
                                                    >
                                                        {Hat && <Hat />}
                                                    </span>
                                                ),
                                            };
                                        }),
                                    },
                                ],
                                onClick: ({ key }) =>
                                    onHatChange(Object.values(HatType).find((value) => value === key) ?? hat),
                            }}
                        >
                            <Tooltip title={t('Settings')}>
                                <Button type="text" icon={<SettingOutlined />} aria-label={t('Settings')} />
                            </Tooltip>
                        </Dropdown>
                    </Flex>
                </ConfigProvider>
            }
            open={open}
            onClose={onClose}
            mask={false}
            size={width}
            maxSize={DRAWER_MAX_WIDTH}
            resizable={{
                onResize: (size) => onResize?.(Math.min(Math.max(size, DRAWER_MIN_WIDTH), DRAWER_MAX_WIDTH)),
            }}
            classNames={{ header: styles.header }}
            styles={{
                section: { background: midnight.base },
                header: { borderBottom: 'none' },
                title: { color: token.colorTextLightSolid },
                close: { color: token.colorTextLightSolid },
                body: { paddingBottom: token.paddingXS },
                footer: {
                    background: 'transparent',
                    borderTop: 'none',
                    padding: `${token.paddingXS}px ${token.paddingLG}px ${token.paddingLG}px`,
                },
            }}
            closable={{ placement: 'end' }}
            afterOpenChange={(isOpen) => isOpen && focusQuestion()}
            footer={
                <Flex
                    vertical
                    gap="small"
                    style={{
                        padding: token.paddingXS,
                        background: token.colorBgContainer,
                        border: `1px solid ${token.colorBorder}`,
                        borderRadius: radius,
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
            <ConfigProvider
                theme={{
                    token: {
                        colorText: token.colorTextLightSolid,
                        colorTextHeading: token.colorTextLightSolid,
                        colorTextLabel: 'rgba(255, 255, 255, 0.85)',
                        colorTextDescription: 'rgba(255, 255, 255, 0.72)',
                        colorTextSecondary: 'rgba(255, 255, 255, 0.72)',
                        colorTextTertiary: 'rgba(255, 255, 255, 0.55)',
                        colorLink: '#c4b8ff',
                        colorLinkHover: token.colorTextLightSolid,
                        colorBgContainer: 'rgba(255, 255, 255, 0.08)',
                        colorBorderSecondary: 'rgba(255, 255, 255, 0.25)',
                        colorBorder: 'rgba(255, 255, 255, 0.35)',
                    },
                }}
            >
                <Flex vertical gap="middle" aria-live="polite">
                    {!status && !isError && <Skeleton active />}
                    <ConfigProvider
                        theme={{ token: { colorText: token.colorText, colorTextHeading: token.colorTextHeading } }}
                    >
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
                    </ConfigProvider>
                    {status?.recipient && !status.consent_given && <PrivacyNotice recipient={status.recipient} />}
                    {isReady && messages.length === 0 && (
                        <Flex style={answerCard}>
                            <Typography.Text>{t('What would you like to do today?')}</Typography.Text>
                        </Flex>
                    )}
                    {messages.map(({ role, content, id, links, steps, actions }, index) =>
                        role === AssistantRole.User ? (
                            <Flex
                                // biome-ignore lint/suspicious/noArrayIndexKey: a message never moves within its chat
                                key={`${chatId}-${index}`}
                                justify="end"
                            >
                                <Typography.Text
                                    style={{
                                        whiteSpace: 'pre-wrap',
                                        maxWidth: '85%',
                                        padding: `${token.paddingXS}px ${token.paddingSM}px`,
                                        background: '#fff',
                                        color: token.colorText,
                                        borderRadius: radius,
                                    }}
                                >
                                    {content}
                                </Typography.Text>
                            </Flex>
                        ) : (
                            <Flex
                                // biome-ignore lint/suspicious/noArrayIndexKey: a message never moves within its chat
                                key={`${chatId}-${index}`}
                                vertical
                                gap="small"
                                style={answerCard}
                            >
                                {steps?.length ? (
                                    <Collapse
                                        ghost
                                        size="small"
                                        items={[
                                            {
                                                key: 'steps',
                                                label: (
                                                    <Typography.Text type="secondary">
                                                        {t('Steps ({{count}})', { count: steps.length })}
                                                    </Typography.Text>
                                                ),
                                                children: <AssistantSteps steps={steps} />,
                                            },
                                        ]}
                                    />
                                ) : null}
                                <AnswerText text={content} />
                                {actions?.map((action) => (
                                    <ActionCard
                                        key={`${action.kind}-${action.output_port_id ?? action.request_id ?? action.path}`}
                                        action={action}
                                    />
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
                        <Flex vertical gap="small" style={answerCard}>
                            {liveSteps.length ? (
                                <Collapse
                                    ghost
                                    size="small"
                                    items={[
                                        {
                                            key: 'steps',
                                            label: (
                                                <Typography.Text type="secondary">
                                                    {liveSteps[liveSteps.length - 1].title}
                                                </Typography.Text>
                                            ),
                                            children: <AssistantSteps steps={liveSteps} />,
                                        },
                                    ]}
                                />
                            ) : (
                                <Typography.Text type="secondary">{t('Looking it up...')}</Typography.Text>
                            )}
                            {draft && <AnswerText text={draft} />}
                        </Flex>
                    )}
                </Flex>
            </ConfigProvider>
            <div ref={endRef} />
        </Drawer>
    );
}
