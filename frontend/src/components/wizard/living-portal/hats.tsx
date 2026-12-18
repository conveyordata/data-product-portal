import { type ComponentType, useId, useState } from 'react';
import { ChristmasHat } from './christmas-hat.tsx';
import styles from './living-portal.module.scss';

export enum HatType {
    None = 'none',
    Christmas = 'christmas',
    Builder = 'builder',
    Sun = 'sun',
    Wizard = 'wizard',
    TopHat = 'top-hat',
    Crown = 'crown',
    Cowboy = 'cowboy',
    Chef = 'chef',
    Pirate = 'pirate',
    Viking = 'viking',
    PropellerBeanie = 'propeller-beanie',
    GraduationCap = 'graduation-cap',
    Wig = 'wig',
    ClownWig = 'clown-wig',
}

const HAT_KEY = 'portal-hat';
const GOLD = '#ffd54a';

function Shade({ id }: { id: string }) {
    return (
        <linearGradient id={id} x1="0" x2="1">
            <stop offset="0" stopColor="#fff" stopOpacity=".28" />
            <stop offset=".38" stopColor="#fff" stopOpacity="0" />
            <stop offset=".7" stopColor="#000" stopOpacity=".05" />
            <stop offset="1" stopColor="#000" stopOpacity=".34" />
        </linearGradient>
    );
}

function BuilderHat() {
    const id = useId();
    const dome = 'M26 94C26 62 44 46 65 46C86 46 104 62 104 94Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <path d={dome} fill="#f7b500" />
            <path d="M59 47C57 62 57 80 58 94H72C73 80 73 62 71 47C67 46 63 46 59 47Z" fill="#ffd33d" />
            <path d={dome} fill={`url(#${id}-shade)`} />
            <ellipse cx="65" cy="97" rx="50" ry="7" fill="#e09a00" />
            <path d="M17 97A48 6 0 0 0 113 97" fill="none" stroke="#000" strokeOpacity=".18" strokeWidth="3" />
        </svg>
    );
}

function SunHat() {
    const id = useId();
    const crown = 'M37 90C37 64 49 54 65 54C81 54 93 64 93 90Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <ellipse cx="65" cy="92" rx="62" ry="14" fill="#e9c27a" />
            <ellipse
                cx="65"
                cy="92"
                rx="54"
                ry="10"
                fill="none"
                stroke="#b8873a"
                strokeOpacity=".45"
                strokeWidth="1.5"
                strokeDasharray="3 4"
            />
            <path d={crown} fill="#f2d08f" />
            <path d={crown} fill={`url(#${id}-shade)`} />
            <path d="M37 80C50 84 80 84 93 80V90C80 94 50 94 37 90Z" fill="#e8507a" />
            <circle cx="86" cy="85" r="6" fill="#ffd1dc" />
            <circle cx="86" cy="85" r="2.5" fill="#f7b500" />
            <path d="M3 92A62 14 0 0 0 127 92" fill="none" stroke="#000" strokeOpacity=".14" strokeWidth="3" />
        </svg>
    );
}

function WizardHat() {
    const id = useId();
    const cone = 'M36 92L56 26C59 16 64 9 76 4C70 12 68 20 70 30L94 92Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <ellipse cx="65" cy="93" rx="50" ry="9" fill="#3a2aa8" />
            <path d={cone} fill="#5a43dc" />
            <path d={cone} fill={`url(#${id}-shade)`} />
            <path
                fill={GOLD}
                d="M63 42c.8 4 2.6 5.8 6.6 6.6-4 .8-5.8 2.6-6.6 6.6-.8-4-2.6-5.8-6.6-6.6 4-.8 5.8-2.6 6.6-6.6z"
            />
            <circle cx="75" cy="64" r="2" fill={GOLD} />
            <circle cx="54" cy="70" r="1.5" fill={GOLD} />
            <path d="M39 82C52 86 78 86 91 82L94 92C78 96 52 96 36 92Z" fill={GOLD} />
            <path d="M15 93A50 9 0 0 0 115 93Z" fill="#3a2aa8" />
        </svg>
    );
}

function TopHat() {
    const id = useId();
    const crown = 'M42 92L40 30C52 26 78 26 90 30L88 92Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <ellipse cx="65" cy="93" rx="42" ry="7" fill="#2b2935" />
            <path d={crown} fill="#3c3a4a" />
            <path d={crown} fill={`url(#${id}-shade)`} />
            <path d="M41 74C54 77 76 77 89 74L88 86C76 89 54 89 42 86Z" fill="#c0392b" />
            <ellipse cx="65" cy="30" rx="25" ry="4" fill="#4c4a5c" />
            <path d="M23 93A42 7 0 0 0 107 93Z" fill="#2b2935" />
        </svg>
    );
}

function Crown() {
    const id = useId();
    const crown = 'M32 94L28 56L48 74L65 44L82 74L102 56L98 94Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <path d={crown} fill={GOLD} />
            <path d={crown} fill={`url(#${id}-shade)`} />
            {[28, 65, 102].map((cx) => (
                <circle key={cx} cx={cx} cy={cx === 65 ? 44 : 56} r="4.5" fill={GOLD} />
            ))}
            <path d="M31 82C50 87 80 87 99 82L98 94C80 99 50 99 32 94Z" fill="#e8a800" />
            <circle cx="65" cy="89" r="4" fill="#d6293e" />
            <circle cx="47" cy="88" r="3" fill="#36baea" />
            <circle cx="83" cy="88" r="3" fill="#36baea" />
        </svg>
    );
}

function CowboyHat() {
    const id = useId();
    const crown = 'M38 92C36 70 40 52 50 48C56 46 60 54 65 54C70 54 74 46 80 48C90 52 94 70 92 92Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <path d={crown} fill="#a8692e" />
            <path d={crown} fill={`url(#${id}-shade)`} />
            <path d="M38 83C52 87 78 87 92 83V92C78 96 52 96 38 92Z" fill="#4a2c14" />
            <path
                d="M4 78C14 92 38 98 65 98C92 98 116 92 126 78C122 96 96 106 65 106C34 106 8 96 4 78Z"
                fill="#8a5323"
            />
        </svg>
    );
}

const PUFFS = [
    { cx: 44, cy: 60, r: 18 },
    { cx: 86, cy: 60, r: 18 },
    { cx: 54, cy: 42, r: 17 },
    { cx: 76, cy: 42, r: 17 },
    { cx: 65, cy: 54, r: 20 },
];

function ChefHat() {
    const id = useId();
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <radialGradient id={`${id}-puff`} cx=".4" cy=".35">
                    <stop offset="0" stopColor="#fff" />
                    <stop offset="1" stopColor="#dcdce6" />
                </radialGradient>
            </defs>
            {PUFFS.map(({ cx, cy, r }) => (
                <circle
                    key={`${cx}-${cy}`}
                    cx={cx}
                    cy={cy}
                    r={r}
                    fill={`url(#${id}-puff)`}
                    stroke="#c4c4d2"
                    strokeWidth="1.5"
                />
            ))}
            <path d="M40 94V70C56 74 74 74 90 70V94C74 98 56 98 40 94Z" fill="#f4f4f8" stroke="#c4c4d2" />
            <path d="M52 74V96M65 75V97M78 74V96" stroke="#d0d0dc" strokeWidth="1.5" />
        </svg>
    );
}

function PirateHat() {
    const id = useId();
    const top = 'M6 90C24 84 34 58 65 56C96 58 106 84 124 90';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <path d={`${top}C102 96 86 100 65 100C44 100 28 96 6 90Z`} fill="#24222e" />
            <path d={`${top}C102 96 86 100 65 100C44 100 28 96 6 90Z`} fill={`url(#${id}-shade)`} />
            <path d={top} fill="none" stroke={GOLD} strokeWidth="3" />
            <path d="M57 82L73 92M73 82L57 92" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
            <circle cx="65" cy="76" r="7.5" fill="#fff" />
            <circle cx="62" cy="75" r="1.8" fill="#24222e" />
            <circle cx="68" cy="75" r="1.8" fill="#24222e" />
        </svg>
    );
}

function VikingHelmet() {
    const id = useId();
    const dome = 'M26 96C26 62 44 46 65 46C86 46 104 62 104 96Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <path d="M32 76C16 72 6 58 8 34C14 50 24 58 40 62Z" fill="#f1e6c8" stroke="#c9b98f" />
            <path d="M98 76C114 72 124 58 122 34C116 50 106 58 90 62Z" fill="#f1e6c8" stroke="#c9b98f" />
            <path d={dome} fill="#9aa3b5" />
            <path d="M60 47C59 62 59 80 60 92H70C71 80 71 62 70 47C67 46 63 46 60 47Z" fill="#b07a3a" />
            <path d={dome} fill={`url(#${id}-shade)`} />
            <path d="M26 86C46 92 84 92 104 86V96C84 102 46 102 26 96Z" fill="#b07a3a" />
            {[38, 65, 92].map((cx) => (
                <circle key={cx} cx={cx} cy={cx === 65 ? 95 : 93} r="2" fill="#f1d9a8" />
            ))}
        </svg>
    );
}

function PropellerBeanie() {
    const id = useId();
    const dome = 'M28 96C28 64 46 50 65 50C84 50 102 64 102 96Z';
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <path d={dome} fill="#e8414b" />
            <path d="M65 50C56 60 52 78 52 96H78C78 78 74 60 65 50Z" fill={GOLD} />
            <path d="M65 50C46 52 32 70 28 96H36C38 76 48 60 65 50Z" fill="#36baea" />
            <path d="M65 50C84 52 98 70 102 96H94C92 76 82 60 65 50Z" fill="#4cc66c" />
            <path d={dome} fill={`url(#${id}-shade)`} />
            <path d="M26 92C40 100 90 100 104 92V97C90 105 40 105 26 97Z" fill="#c22f3a" />
            <path d="M63 50V38H67V50Z" fill="#9aa3b5" />
            <g className={styles.propeller} style={{ transformOrigin: '65px 37px' }}>
                <ellipse cx="51" cy="37" rx="14" ry="3.5" fill="#e8414b" />
                <ellipse cx="79" cy="37" rx="14" ry="3.5" fill="#36baea" />
            </g>
            <circle cx="65" cy="37" r="3.5" fill={GOLD} />
        </svg>
    );
}

function GraduationCap() {
    const id = useId();
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <Shade id={`${id}-shade`} />
            </defs>
            <path d="M38 94C38 82 39 72 41 66H89C91 72 92 82 92 94C76 99 54 99 38 94Z" fill="#1f1d2b" />
            <path d="M38 94C38 82 39 72 41 66H89C91 72 92 82 92 94C76 99 54 99 38 94Z" fill={`url(#${id}-shade)`} />
            <path d="M8 62L65 46L122 62L65 78Z" fill="#2b2938" />
            <path d="M8 62L65 46L122 62" fill="none" stroke="#fff" strokeOpacity=".25" strokeWidth="2" />
            <path d="M8 62L65 78L122 62V65L65 81L8 65Z" fill="#14121c" />
            <path d="M65 62L108 66" stroke={GOLD} strokeWidth="2" />
            <g className={styles.tassel} style={{ transformOrigin: '108px 66px' }}>
                <path d="M108 66V88" stroke={GOLD} strokeWidth="2" />
                <path d="M104 86H112L114 100H102Z" fill={GOLD} />
            </g>
            <circle cx="65" cy="62" r="3.5" fill={GOLD} />
        </svg>
    );
}

const CURLS = [
    ...[14, 116].flatMap((cx) => [128, 146].map((cy) => ({ cx, cy, r: 10 }))),
    ...Array.from({ length: 11 }, (_, i) => {
        const angle = ((195 + i * 15) * Math.PI) / 180;
        return { cx: 65 + 54 * Math.cos(angle), cy: 125 + 54 * Math.sin(angle), r: 11 };
    }),
];

function Wig() {
    const id = useId();
    return (
        <svg viewBox="0 0 130 115" width="100%" overflow="visible" aria-hidden="true">
            <defs>
                <radialGradient id={`${id}-curl`} cx=".4" cy=".35">
                    <stop offset="0" stopColor="#fff" />
                    <stop offset="1" stopColor="#d9d4c7" />
                </radialGradient>
            </defs>
            {CURLS.map(({ cx, cy, r }) => (
                <circle
                    key={`${cx}-${cy}`}
                    cx={cx}
                    cy={cy}
                    r={r}
                    fill={`url(#${id}-curl)`}
                    stroke="#b9b3a6"
                    strokeWidth="1.5"
                />
            ))}
        </svg>
    );
}

const CLOWN_CURLS = [
    { cx: 26, cy: 98, r: 12 },
    { cx: 12, cy: 94, r: 13 },
    { cx: 2, cy: 110, r: 13 },
    { cx: 18, cy: 112, r: 14 },
    { cx: 4, cy: 128, r: 12 },
    { cx: 20, cy: 132, r: 12 },
    { cx: 10, cy: 146, r: 10 },
].flatMap((curl) => [curl, { ...curl, cx: 130 - curl.cx }]);
const RAINBOW = ['#e8414b', '#f7932f', '#ffd54a', '#4cc66c', '#36baea', '#8a6cf0'];

function ClownWig() {
    const id = useId();
    return (
        <svg viewBox="0 0 130 115" width="100%" overflow="visible" aria-hidden="true">
            <defs>
                <radialGradient id={`${id}-shine`} cx=".35" cy=".3">
                    <stop offset="0" stopColor="#fff" stopOpacity=".6" />
                    <stop offset="1" stopColor="#fff" stopOpacity="0" />
                </radialGradient>
            </defs>
            {CLOWN_CURLS.map(({ cx, cy, r }, index) => (
                <g key={`${cx}-${cy}`}>
                    <circle
                        cx={cx}
                        cy={cy}
                        r={r}
                        fill={RAINBOW[index % RAINBOW.length]}
                        stroke="#000"
                        strokeOpacity=".15"
                    />
                    <circle cx={cx} cy={cy} r={r} fill={`url(#${id}-shine)`} />
                </g>
            ))}
        </svg>
    );
}

export const HATS: Record<Exclude<HatType, HatType.None>, { Hat: ComponentType; tilt: number; mirrored: boolean }> = {
    [HatType.Christmas]: { Hat: () => <ChristmasHat color="#d6293e" />, tilt: 8, mirrored: true },
    [HatType.Builder]: { Hat: BuilderHat, tilt: 6, mirrored: false },
    [HatType.Sun]: { Hat: SunHat, tilt: -8, mirrored: false },
    [HatType.Wizard]: { Hat: WizardHat, tilt: 6, mirrored: false },
    [HatType.TopHat]: { Hat: TopHat, tilt: 8, mirrored: false },
    [HatType.Crown]: { Hat: Crown, tilt: -6, mirrored: false },
    [HatType.Cowboy]: { Hat: CowboyHat, tilt: -8, mirrored: false },
    [HatType.Chef]: { Hat: ChefHat, tilt: 4, mirrored: false },
    [HatType.Pirate]: { Hat: PirateHat, tilt: 4, mirrored: false },
    [HatType.Viking]: { Hat: VikingHelmet, tilt: 0, mirrored: false },
    [HatType.PropellerBeanie]: { Hat: PropellerBeanie, tilt: -4, mirrored: false },
    [HatType.GraduationCap]: { Hat: GraduationCap, tilt: -6, mirrored: false },
    [HatType.Wig]: { Hat: Wig, tilt: 0, mirrored: false },
    [HatType.ClownWig]: { Hat: ClownWig, tilt: 0, mirrored: false },
};

export function useHat() {
    const [hat, setHat] = useState(
        () =>
            Object.values(HatType).find((value) => value === localStorage.getItem(HAT_KEY)) ??
            (new Date().getMonth() === 11 ? HatType.Christmas : HatType.None),
    );
    const chooseHat = (value: HatType) => {
        localStorage.setItem(HAT_KEY, value);
        setHat(value);
    };
    return [hat, chooseHat] as const;
}
