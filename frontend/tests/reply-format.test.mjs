import { test } from "node:test";
import assert from "node:assert/strict";
import { customerReplyText, remarkReplyEmails } from "../src/lib/reply-format.ts";

test("email prose, autolinks and inline code all render as strong text", () => {
  for (const node of [
    { type: "text", value: "alex.login@example.com" },
    { type: "inlineCode", value: "alex.login@example.com" },
    { type: "link", url: "mailto:alex.login@example.com", children: [{ type: "text", value: "alex.login@example.com" }] },
  ]) {
    const root = { type: "root", children: [{ type: "paragraph", children: [node] }] };
    remarkReplyEmails()(root);
    const result = root.children[0].children[0];
    assert.equal(result.type, "strong");
    assert.equal(result.children[0].value, "alex.login@example.com");
  }
});

test("internal account IDs are omitted while customer references remain", () => {
  assert.equal(customerReplyText("Your account (`usr_001`) is active."), "Your account is active.");
  assert.equal(customerReplyText("I checked `usr_001`."), "I checked your account.");
  assert.equal(customerReplyText("Order ord_302 and invoice inv_301."), "Order ord_302 and invoice inv_301.");
});

test("literal code examples retain their content", () => {
  const sample = "```json\n{\"user_id\":\"usr_001\"}\n```";
  assert.equal(customerReplyText(sample), sample);
  const root = { type: "root", children: [{ type: "code", value: "alex@example.com" }] };
  remarkReplyEmails()(root);
  assert.equal(root.children[0].type, "code");
});

test("product and subscription keys stay internal while customer references survive", () => {
  assert.equal(customerReplyText("Enterprise (ID: sub_401) is active."), "Enterprise is active.");
  assert.equal(customerReplyText("Enterprise (ID sub_401) is active."), "Enterprise is active.");
  assert.equal(customerReplyText("SmartHub Pro (ID: prod_01) costs $249."), "SmartHub Pro costs $249.");
  assert.equal(customerReplyText("Return ret_702, order ord_302, invoice inv_201."), "Return ret_702, order ord_302, invoice inv_201.");
});
