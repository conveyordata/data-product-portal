import { ConfigProvider, theme } from 'antd';
import {
    type CSSProperties,
    type PointerEvent,
    type Ref,
    useContext,
    useEffect,
    useImperativeHandle,
    useRef,
    useState,
} from 'react';
import { useTranslation } from 'react-i18next';
import { ChristmasHat } from './christmas-hat.tsx';
import styles from './living-portal.module.scss';

const CONFIG = {
    size: 60,
    bubbleCorner: 0.8,
    aliveness: 0.5,
    jelly: 0.6,
    squashStretch: 1,
    blobShedding: 0.5,
    animationDuration: 1,
    returnToCorner: true,
    talk: { chatSize: 0.85, pulseSeconds: 0.5, charactersPerSecond: 28, keepOpen: true },
    hat: { type: 'christmas', color: '#d6293e', tilt: 8, size: 1, mirrored: true },
} as const;
const MIDNIGHT = { base: '#080635', secondary: '#2a1f8f', accent: '#7c66e8' };
const BALLOON_LABEL_COLOR = '#36baea';
const HATS = { christmas: ChristmasHat };
const TYPING_DOTS_MS = 800;
const CLOSE_AFTER_MS = 3000;
const CLICK_DISTANCE = 4;
const MAX_DROPLETS = 40;
const BALLOON_WIDTH = 260;
const CORNER_INSET = 26;
const PERCH_GAP = 8;

export type LivingPortalHandle = { speak: (message: string) => void };

type Speech = { text: string; shown: number; phase: 'dots' | 'typing' | 'done'; flipped: boolean };
type Droplet = { x: number; y: number; vx: number; vy: number; r: number; color: string; life: number };

export function useMidnightColors() {
    const siderBg = useContext(ConfigProvider.ConfigContext).theme?.components?.Layout?.siderBg;
    return { ...MIDNIGHT, base: siderBg ?? MIDNIGHT.base };
}

function prefersReducedMotion() {
    return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
}

type Props = {
    open: boolean;
    onToggle: () => void;
    perchWidth?: number;
    busy?: boolean;
    ref?: Ref<LivingPortalHandle>;
};

export function LivingPortal({ open, onToggle, perchWidth, busy = false, ref }: Props) {
    const { t } = useTranslation();
    const { token } = theme.useToken();
    const colors = useMidnightColors();
    const [reduced] = useState(prefersReducedMotion);
    const [speech, setSpeech] = useState<Speech | null>(null);
    const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
    const rootRef = useRef<HTMLDivElement>(null);
    const bodyRef = useRef<HTMLDivElement>(null);
    const hatRef = useRef<HTMLDivElement>(null);
    const canvasRef = useRef<HTMLCanvasElement>(null);
    const suppressClick = useRef(false);
    const home = useRef({ x: 0, y: 0 });
    const sim = useRef({
        x: 0,
        y: 0,
        vx: 0,
        vy: 0,
        def: 0,
        defV: 0,
        ang: 0,
        swing: 0,
        swingV: 0,
        spawn: 0,
        frame: 0,
        last: 0,
        drops: [] as Droplet[],
        drag: null as null | { px: number; py: number; x: number; y: number; t: number; moved: boolean },
    });
    const { size, hat, talk } = CONFIG;
    const Hat = HATS[hat.type];
    const showHat = new Date().getMonth() === 11;
    const hatWidth = size * 1.3 * hat.size;

    const clearTimers = () => {
        for (const timer of timers.current) clearTimeout(timer);
        timers.current = [];
    };

    useEffect(() => {
        const pending = timers.current;
        const state = sim.current;
        return () => {
            for (const timer of pending) clearTimeout(timer);
            cancelAnimationFrame(state.frame);
        };
    }, []);

    useImperativeHandle(ref, () => ({
        speak(text: string) {
            clearTimers();
            const rect = rootRef.current?.getBoundingClientRect();
            const flipped = !!rect && rect.left < BALLOON_WIDTH * talk.chatSize + token.margin;
            const closeLater = () => {
                if (!talk.keepOpen) timers.current.push(setTimeout(() => setSpeech(null), CLOSE_AFTER_MS));
            };
            if (reduced) {
                setSpeech({ text, shown: text.length, phase: 'done', flipped });
                closeLater();
                return;
            }
            setSpeech({ text, shown: 0, phase: 'dots', flipped });
            const typeNext = (shown: number) => {
                const done = shown >= text.length;
                setSpeech({ text, shown, phase: done ? 'done' : 'typing', flipped });
                if (done) closeLater();
                else timers.current.push(setTimeout(() => typeNext(shown + 1), 1000 / talk.charactersPerSecond));
            };
            timers.current.push(setTimeout(() => typeNext(1), TYPING_DOTS_MS));
        },
    }));

    const apply = () => {
        const s = sim.current;
        if (rootRef.current) rootRef.current.style.transform = `translate(${s.x}px, ${s.y}px)`;
        if (bodyRef.current) {
            bodyRef.current.style.transform = `rotate(${s.ang}rad) scale(${1 + s.def}, ${1 - s.def * 0.6}) rotate(${-s.ang}rad)`;
        }
        if (hatRef.current)
            hatRef.current.style.transform = `translateX(-50%) rotate(${hat.tilt + s.swing}deg)${hat.mirrored ? ' scaleX(-1)' : ''}`;
        const canvas = canvasRef.current;
        const context = canvas?.getContext('2d');
        if (!canvas || !context) return;
        if (canvas.width !== window.innerWidth || canvas.height !== window.innerHeight) {
            canvas.width = window.innerWidth;
            canvas.height = window.innerHeight;
        }
        context.clearRect(0, 0, canvas.width, canvas.height);
        for (const drop of s.drops) {
            context.globalAlpha = drop.life;
            context.fillStyle = drop.color;
            context.beginPath();
            context.arc(drop.x, drop.y, drop.r * drop.life, 0, Math.PI * 2);
            context.fill();
        }
        context.globalAlpha = 1;
    };

    const shed = (count: number) => {
        const s = sim.current;
        const rect = rootRef.current?.getBoundingClientRect();
        const speed = Math.hypot(s.vx, s.vy);
        if (!rect || !speed) return;
        const nx = s.vx / speed;
        const ny = s.vy / speed;
        for (let i = 0; i < count && s.drops.length < MAX_DROPLETS; i++) {
            const push = 40 + Math.random() * 80;
            const side = (Math.random() - 0.5) * 120;
            s.drops.push({
                x: rect.left + rect.width / 2 - (nx * size) / 2,
                y: rect.top + rect.height / 2 - (ny * size) / 2,
                vx: Math.min(s.vx * 0.12 - nx * push - ny * side, open ? 0 : Number.POSITIVE_INFINITY),
                vy: s.vy * 0.12 - ny * push + nx * side,
                r: size * (0.05 + Math.random() * 0.08),
                color: Math.random() < 0.5 ? colors.base : colors.secondary,
                life: 1,
            });
        }
    };

    const step = (now: number) => {
        const s = sim.current;
        const dt = Math.min((now - s.last) / 1000, 1 / 30);
        s.last = now;
        if (s.drag) {
            if (now - s.drag.t > 20) {
                s.vx *= 0.8;
                s.vy *= 0.8;
            }
        } else if (CONFIG.returnToCorner || open) {
            s.vx += ((home.current.x - s.x) * 70 - s.vx * 12) * dt;
            s.vy += ((home.current.y - s.y) * 70 - s.vy * 12) * dt;
            s.x += s.vx * dt;
            s.y += s.vy * dt;
        } else {
            s.vx = 0;
            s.vy = 0;
        }
        const speed = Math.hypot(s.vx, s.vy);
        if (speed > 20) s.ang = Math.atan2(s.vy, s.vx);
        const target = Math.min(speed / 1400, 0.32) * CONFIG.squashStretch;
        s.defV += ((target - s.def) * 380 - s.defV * (4 + (1 - CONFIG.jelly) * 26)) * dt;
        s.def += s.defV * dt;
        const swingTarget = Math.max(-25, Math.min(25, -s.vx / 40));
        s.swingV += ((swingTarget - s.swing) * 120 - s.swingV * 12) * dt;
        s.swing += s.swingV * dt;
        if (speed > 350) {
            s.spawn += CONFIG.blobShedding * (speed / 300) * 6 * dt;
            const count = Math.floor(s.spawn);
            s.spawn -= count;
            shed(count);
        }
        for (const drop of s.drops) {
            drop.vy += 420 * dt;
            drop.x += drop.vx * dt;
            drop.y += drop.vy * dt;
            drop.life -= dt / 0.9;
        }
        s.drops = s.drops.filter((drop) => drop.life > 0);
        const moving =
            s.drag ||
            speed > 1 ||
            Math.abs(s.x - home.current.x) > 0.5 ||
            Math.abs(s.y - home.current.y) > 0.5 ||
            Math.abs(s.def) > 0.001 ||
            Math.abs(s.defV) > 0.01 ||
            Math.abs(s.swing) > 0.1 ||
            Math.abs(s.swingV) > 0.1 ||
            s.drops.length;
        if (!moving) {
            Object.assign(s, { ...home.current, vx: 0, vy: 0, def: 0, defV: 0, swing: 0, swingV: 0, frame: 0 });
            apply();
            return;
        }
        apply();
        s.frame = requestAnimationFrame(step);
    };

    const run = () => {
        const s = sim.current;
        if (reduced) {
            apply();
            return;
        }
        if (s.frame) return;
        s.last = performance.now();
        s.frame = requestAnimationFrame(step);
    };

    const onPointerDown = (event: PointerEvent<HTMLButtonElement>) => {
        event.currentTarget.setPointerCapture?.(event.pointerId);
        const s = sim.current;
        s.drag = { px: event.clientX, py: event.clientY, x: s.x, y: s.y, t: performance.now(), moved: false };
    };

    const onPointerMove = (event: PointerEvent<HTMLButtonElement>) => {
        const s = sim.current;
        const drag = s.drag;
        if (!drag) return;
        const dx = event.clientX - drag.px;
        const dy = event.clientY - drag.py;
        if (!drag.moved && Math.hypot(dx, dy) < CLICK_DISTANCE) return;
        drag.moved = true;
        const now = performance.now();
        const dt = Math.max((now - drag.t) / 1000, 1 / 240);
        const x = drag.x + dx;
        const y = drag.y + dy;
        s.vx = 0.5 * s.vx + 0.5 * ((x - s.x) / dt);
        s.vy = 0.5 * s.vy + 0.5 * ((y - s.y) / dt);
        s.x = x;
        s.y = y;
        drag.t = now;
        run();
    };

    const onPointerUp = () => {
        const s = sim.current;
        if (!s.drag) return;
        suppressClick.current = s.drag.moved;
        s.drag = null;
        if (reduced) {
            if (CONFIG.returnToCorner || open) Object.assign(s, home.current);
            apply();
            return;
        }
        if (Math.hypot(s.vx, s.vy) > 500) shed(Math.round(CONFIG.blobShedding * 4));
        run();
    };

    const onClick = () => {
        if (suppressClick.current) {
            suppressClick.current = false;
            return;
        }
        setSpeech(null);
        clearTimers();
        onToggle();
    };

    // biome-ignore lint/correctness/useExhaustiveDependencies: move only when the chat opens, closes or is resized
    useEffect(() => {
        const place = () => {
            const footer = document.querySelector('.ant-drawer-footer')?.getBoundingClientRect();
            home.current =
                open && perchWidth
                    ? {
                          x: Math.max(
                              -(perchWidth - CORNER_INSET + PERCH_GAP),
                              -(window.innerWidth - size - 2 * CORNER_INSET),
                          ),
                          y: (footer?.top ?? window.innerHeight) - PERCH_GAP - window.innerHeight + CORNER_INSET,
                      }
                    : { x: 0, y: 0 };
            if (reduced) Object.assign(sim.current, home.current);
            run();
        };
        const frame = requestAnimationFrame(() => {
            place();
            const footer = document.querySelector('.ant-drawer-footer');
            if (open && footer) observer.observe(footer);
        });
        const observer = new ResizeObserver(place);
        return () => {
            cancelAnimationFrame(frame);
            observer.disconnect();
        };
    }, [open, perchWidth]);

    const talking = !reduced && (busy || (!!speech && speech.phase !== 'done'));
    const variables = {
        '--size': `${size}px`,
        '--base': colors.base,
        '--secondary': colors.secondary,
        '--accent': colors.accent,
        '--focus': token.colorPrimary,
        '--corner': `${50 - CONFIG.bubbleCorner * 40}%`,
        '--duration': CONFIG.animationDuration,
        '--alive': CONFIG.aliveness * 0.05,
        '--pulse': `${talk.pulseSeconds}s`,
        '--chat-size': talk.chatSize,
        zIndex: open ? token.zIndexPopupBase : token.zIndexBase + 10,
        right: CORNER_INSET,
        bottom: CORNER_INSET,
    } as CSSProperties;

    return (
        <>
            <canvas
                ref={canvasRef}
                className={styles.droplets}
                style={{ zIndex: open ? token.zIndexPopupBase : token.zIndexBase + 9 }}
            />
            <div ref={rootRef} className={`${styles.launcher} ${talking ? styles.talking : ''}`} style={variables}>
                <div ref={bodyRef} style={{ width: '100%', height: '100%' }}>
                    <div className={styles.breath}>
                        <button
                            type="button"
                            className={`${styles.head} ${open ? '' : styles.resting}`}
                            aria-label={open ? t('Close chat') : t('Open chat')}
                            aria-expanded={open}
                            onPointerDown={onPointerDown}
                            onPointerMove={onPointerMove}
                            onPointerUp={onPointerUp}
                            onPointerCancel={onPointerUp}
                            onClick={onClick}
                        >
                            <svg viewBox="0 0 56 56" aria-hidden="true">
                                <path
                                    className={styles.spark}
                                    style={{ transformOrigin: '27px 26px' }}
                                    fill="#fff"
                                    d="M27 16c1.2 6 4 8.8 10 10-6 1.2-8.8 4-10 10-1.2-6-4-8.8-10-10 6-1.2 8.8-4 10-10z"
                                />
                                <path
                                    className={`${styles.spark} ${styles.sparkSmall}`}
                                    style={{ transformOrigin: '37px 37px' }}
                                    fill={colors.accent}
                                    d="M37 33c.5 2.4 1.6 3.5 4 4-2.4.5-3.5 1.6-4 4-.5-2.4-1.6-3.5-4-4 2.4-.5 3.5-1.6 4-4z"
                                />
                            </svg>
                        </button>
                    </div>
                </div>
                {showHat && (
                    <div
                        ref={hatRef}
                        className={styles.hat}
                        style={{
                            width: hatWidth,
                            top: size / 2 - (hatWidth * 125) / 130,
                            transform: `translateX(-50%) rotate(${hat.tilt}deg)${hat.mirrored ? ' scaleX(-1)' : ''}`,
                        }}
                    >
                        <Hat color={hat.color} />
                    </div>
                )}
                {speech && !open && (
                    <div
                        role="status"
                        className={`${styles.balloon} ${speech.flipped ? styles.flipped : ''}`}
                        style={{ background: colors.base, color: '#fff', boxShadow: token.boxShadowSecondary }}
                    >
                        <div style={{ fontSize: token.fontSizeSM, fontWeight: 600, color: BALLOON_LABEL_COLOR }}>
                            {t('Portal AI')}
                        </div>
                        <div style={{ fontSize: token.fontSize, lineHeight: '22px' }}>
                            {speech.phase === 'dots' ? (
                                <span role="img" aria-label={t('Typing')}>
                                    <span className={styles.dot} />
                                    <span className={styles.dot} />
                                    <span className={styles.dot} />
                                </span>
                            ) : (
                                <>
                                    {speech.text.slice(0, speech.shown)}
                                    {speech.phase === 'typing' && <span className={styles.cursor}>|</span>}
                                </>
                            )}
                        </div>
                    </div>
                )}
            </div>
        </>
    );
}
