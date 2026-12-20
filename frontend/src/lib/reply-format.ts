type MarkdownNode = {
  type: string;
  value?: string;
  url?: string;
  children?: MarkdownNode[];
};

const email = /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i;
const emailParts = /([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})/gi;
const RESOLVED_MARKER = "[[RESOLVED]]";

function stripResolvedMarkers(text: string): string {
  const withoutComplete = text.replace(/\s*\[\[RESOLVED\]\]\s*/gi, "");
  const trimmedEnd = withoutComplete.replace(/[ \t]+$/, "");
  const upper = trimmedEnd.toUpperCase();
  for (let len = RESOLVED_MARKER.length - 1; len >= 1; len -= 1) {
    if (upper.endsWith(RESOLVED_MARKER.slice(0, len))) {
      // For a single trailing "[", only hide when preceded by whitespace or start of string.
      if (len === 1 && trimmedEnd.length > 1 && !/\s/.test(trimmedEnd[trimmedEnd.length - 2])) {
        break;
      }
      return trimmedEnd.slice(0, -len).replace(/[ \t]+$/, "");
    }
  }
  return withoutComplete;
}

// Internal CRM identifiers and [[RESOLVED]] control markers belong in backend/tools, not customer-facing prose.
// Preserve fenced code blocks, where literal identifiers may be part of an example.
export function customerReplyText(content: string): string {
  const parts = content.split(/(```[\s\S]*?(?:```|$)|~~~[\s\S]*?(?:~~~|$))/g);
  return parts.map((part, idx) => {
    if (part.startsWith("```") || part.startsWith("~~~")) return part;
    const cleaned = part
      .replace(/\s*\(\s*`?usr_[a-z0-9]+`?\s*\)/gi, "")
      .replace(/`?\busr_[a-z0-9]+\b`?/gi, "your account");
    return idx === parts.length - 1
      ? stripResolvedMarkers(cleaned)
      : cleaned.replace(/\s*\[\[RESOLVED\]\]\s*/gi, "");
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
