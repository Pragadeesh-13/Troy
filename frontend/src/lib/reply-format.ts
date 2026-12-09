type MarkdownNode = {
  type: string;
  value?: string;
  url?: string;
  children?: MarkdownNode[];
};

const email = /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i;
const emailParts = /([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})/gi;

// Internal CRM identifiers belong in tools/inspector, not customer-facing prose.
// Preserve fenced code blocks, where literal identifiers may be part of an example.
export function customerReplyText(content: string): string {
  return content.split(/(```[\s\S]*?(?:```|$)|~~~[\s\S]*?(?:~~~|$))/g).map(part => {
    if (part.startsWith("```") || part.startsWith("~~~")) return part;
    return part.replace(/\s*\(\s*`?usr_[a-z0-9]+`?\s*\)/gi, "")
      .replace(/\s*\(\s*(?:ID\s*:?\s*)?`?(?:prod|sub)_[a-z0-9]+`?\s*\)/gi, "")
      .replace(/`?\busr_[a-z0-9]+\b`?/gi, "your account")
      .replace(/`?\bprod_[a-z0-9]+\b`?/gi, "the product")
      .replace(/`?\bsub_[a-z0-9]+\b`?/gi, "your subscription");
  }).join("");
}

// Handles plain emails, mailto/autolinks and inline-code emails consistently.
export function remarkReplyEmails() {
  return (tree: MarkdownNode) => {
    function walk(node: MarkdownNode) {
      if (!node.children || node.type === "code") return;
      node.children = node.children.flatMap(child => {
        if (child.type === "inlineCode" && email.test(child.value || "")) {
          return [{ type: "strong", children: [{ type: "text", value: child.value }] }];
        }
        if (child.type === "link" && child.url?.startsWith("mailto:")) {
          return [{ type: "strong", children: child.children || [{ type: "text", value: child.url.slice(7) }] }];
        }
        if (child.type === "text") {
          return (child.value || "").split(emailParts).filter(Boolean).map(value =>
            email.test(value) ? { type: "strong", children: [{ type: "text", value }] } : { type: "text", value }
          );
        }
        walk(child);
        return [child];
      });
    }
    walk(tree);
  };
}
