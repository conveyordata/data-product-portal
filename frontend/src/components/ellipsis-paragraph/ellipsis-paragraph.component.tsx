import { Typography } from 'antd';
import { useTranslation } from 'react-i18next';

type Props = {
    text?: string | null;
    rows?: number;
};
export default function EllipsisParagraph({ text, rows = 5 }: Props) {
    const { t } = useTranslation();
    return (
        <Typography.Paragraph
            style={{ whiteSpace: 'pre-wrap', marginBottom: 0 }}
            ellipsis={{
                rows,
                expandable: true,
                symbol: t('more'),
                onExpand: (e) => e.stopPropagation(),
            }}
        >
            {text}
        </Typography.Paragraph>
    );
}
