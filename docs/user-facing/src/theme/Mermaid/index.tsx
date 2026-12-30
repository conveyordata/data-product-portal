import React, {type ReactNode} from 'react';
import Mermaid from '@theme-original/Mermaid';
import type MermaidType from '@theme/Mermaid';
import type {WrapperProps} from '@docusaurus/types';

type Props = WrapperProps<typeof MermaidType>;

// Mermaid draws the diagram in the browser only, so the built HTML would have no trace of it. The hidden source keeps
// the diagram in the Markdown for LLMs that @signalwire/docusaurus-plugin-llms-txt converts from that HTML.
export default function MermaidWrapper(props: Props): ReactNode {
  return (
    <>
      <pre hidden>
        <code className="language-mermaid">{props.value}</code>
      </pre>
      <Mermaid {...props} />
    </>
  );
}
