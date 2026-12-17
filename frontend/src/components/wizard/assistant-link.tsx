import { Typography } from 'antd';
import type { ReactNode } from 'react';
import { Link } from 'react-router';

const MARKDOWN = /\[([^\]]+)\]\(([^)\s]+)\)|\*\*([^*]+)\*\*/g;

export function SourceLink({ title, url }: { title: string; url: string }) {
    const external = /^https?:\/\//.test(url);
    if (!external && !/^\/(?![/\\])/.test(url)) return <>{title}</>;
    return !external ? (
        <Link to={url} style={{ fontWeight: 600 }}>
            {title}
        </Link>
    ) : (
        <a href={url} target="_blank" rel="noopener noreferrer" style={{ fontWeight: 600 }}>
            {title}
        </a>
    );
}

export function AnswerText({ text }: { text: string }) {
    const parts: ReactNode[] = [];
    let last = 0;
    for (const match of text.matchAll(MARKDOWN)) {
        parts.push(
            text.slice(last, match.index),
            match[3] ? (
                <Typography.Text key={match.index} strong>
                    {match[3]}
                </Typography.Text>
            ) : (
                <SourceLink key={match.index} title={match[1]} url={match[2]} />
            ),
        );
        last = match.index + match[0].length;
    }
    parts.push(text.slice(last));
    return <Typography.Text style={{ whiteSpace: 'pre-wrap' }}>{parts}</Typography.Text>;
}
