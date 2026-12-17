import { useId } from 'react';

export function ChristmasHat({ color }: { color: string }) {
    const id = useId();
    return (
        <svg viewBox="0 0 130 115" width="100%" aria-hidden="true">
            <defs>
                <linearGradient id={`${id}-shade`} x1="0" x2="1">
                    <stop offset="0" stopColor="#fff" stopOpacity=".28" />
                    <stop offset=".38" stopColor="#fff" stopOpacity="0" />
                    <stop offset=".7" stopColor="#000" stopOpacity=".05" />
                    <stop offset="1" stopColor="#000" stopOpacity=".34" />
                </linearGradient>
                <linearGradient id={`${id}-fur`} x1="0" x2="1">
                    <stop offset="0" stopColor="#d9d9e3" />
                    <stop offset=".3" stopColor="#fff" />
                    <stop offset=".7" stopColor="#fff" />
                    <stop offset="1" stopColor="#c9c9d6" />
                </linearGradient>
                <radialGradient id={`${id}-pom`} cx=".4" cy=".35">
                    <stop offset="0" stopColor="#fff" />
                    <stop offset="1" stopColor="#cfcfdb" />
                </radialGradient>
            </defs>
            <path d="M20 92A45 11 0 0 1 110 92" fill="none" stroke="#d4d4df" strokeWidth="14" />
            <path
                d="M20 94C24 62 40 34 64 22C80 14 98 14 108 26C114 33 116 42 114 50C108 44 100 42 94 46C98 60 104 76 110 94Z"
                fill={color}
            />
            <path
                d="M20 94C24 62 40 34 64 22C80 14 98 14 108 26C114 33 116 42 114 50C108 44 100 42 94 46C98 60 104 76 110 94Z"
                fill={`url(#${id}-shade)`}
            />
            <path d="M94 46C100 41 108 41 114 50" fill="none" stroke="#000" strokeOpacity=".22" strokeWidth="2" />
            <path d="M40 40C48 30 58 24 68 21" fill="none" stroke="#fff" strokeOpacity=".35" strokeWidth="3" />
            <path d="M26 101A40 8 0 0 0 104 101" fill="none" stroke="#000" strokeOpacity=".16" strokeWidth="5" />
            <path d="M20 92A45 11 0 0 0 110 92" fill="none" stroke={`url(#${id}-fur)`} strokeWidth="15" />
            <path
                d="M24 96A41 9 0 0 0 106 96"
                fill="none"
                stroke="#fff"
                strokeWidth="3"
                strokeDasharray=".5 6"
                strokeLinecap="round"
            />
            <circle cx="116" cy="57" r="9.5" fill={`url(#${id}-pom)`} />
        </svg>
    );
}
