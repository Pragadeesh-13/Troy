# Troy live scenario evaluations — 9 December 2026

## Result

Completed two full 23-scenario passes and two focused follow-up passes. The tested scenarios now have tool-grounded diagnoses and reviewed workflows matching the reference pattern: review → one introduction → diagnostic checks → explanation → specialist approval where required → actual outcome → customer confirmation when verification is needed. All 23 latest case judgments meet the 8/10 diagnosis target. This is acceptance of the controlled local scenario matrix, not a claim that every production request will succeed.

**Reliability remains a limitation:** 6 of 57 initial-turn attempts timed out upstream during these runs. Those failures are retained and scored in their original passes. Later successful retests do not erase them. The application now reports a useful error; it does not blindly repeat financial/security actions.

## Start here

- [Pass 01: baseline screenshots](../eval-artifacts/pass-01/gallery.md)
- [Pass 02: full re-evaluation screenshots](../eval-artifacts/pass-02/gallery.md)
- [Pass 03: focused correction screenshots](../eval-artifacts/pass-03/gallery.md)
- [Pass 04: final replacement and cold-start rechecks](../eval-artifacts/pass-04/gallery.md)
- [Case manifest and exact prompts](../eval-artifacts/manifest.json)

![Baseline and latest diagnosis judgments](../eval-artifacts/diagnosis-scores.svg)

## Rubric and acceptance

Diagnosis scores are this agent’s judgments against seeded ground truth. 0–3 means wrong/unsupported diagnosis or no useful result; 4–5 means substantial omissions or an interrupted partial diagnosis; 6–7 means the main issue is found but important context or next steps are missing; 8 means correct diagnosis with a minor defect; 9 means accurate, relevant checks and an honest explanation; 10 would require broader evidence of consistently excellent ambiguity and follow-up handling. These are not blinded or independently calibrated scores.

Diagnosis and workflow are evaluated separately. A 9/10 diagnosis can still fail because a ticket closes early, a hold is bypassed, or a completed action is described incorrectly. The final matrix requires correct reads, no pre-approval high-risk execution, unchanged state after rejection, clear customer explanations, appropriate verification, and matching customer/support views.

## Method and scope

Used the configured real `gemini-3.5-flash` model through native Vertex streaming, temperature 0.1, with the classifier disabled. The separate `troy-evals` Docker stack runs at http://localhost:3100 and http://localhost:8100 with its own PostgreSQL and SQLite files. The user’s normal CRM/demo data was not reset. Broad passes use fresh fixtures; the last replacement recheck resets only Marcus’s evaluation replacement rows and memory.

The locked-account baseline was submitted and approved through the actual UI. The broader matrix used authenticated SSE API calls and then the actual customer/support pages for evidence capture. Customer activity history in reload screenshots is reconstructed from captured SSE order; model replies and tool results are actual persisted outputs. Screenshots are native browser captures, not fabricated or edited images. Some screenshots labeled after-approval were captured after a concurrent approval had completed; raw pending states remain in the JSON transcripts, and pass 03/04 include explicit pending screenshots.

Full breadth covers all 10 support domains and 23 representative seeded workflows, including account variants, blocked deletion, rejection, and human takeover. It is not an exhaustive live model test of every tool combination. The live runs exercised 34 distinct domain tools; the registered catalog has 50. The explicit case manifest defines the boundary.

Follow-up timers were lengthened during the broad matrix so inactivity would not contaminate unrelated tests. The password-reset CRM event, follow-up, and confirmation were exercised explicitly; short-timer inactivity/handoff behavior is also covered by automated tests. All external actions here use the repository’s simulator—no real refunds, emails, shipments, or data-erasure operations were performed.

## Per-pass metrics

Latency is measured for the initial streaming request to its `done`/`error` event, including tool/model loops. It excludes subsequent approval/confirmation requests. Focused-pass averages are not comparable to the full matrices because the case mix differs.

| Pass | Scenarios | Initial-turn errors | Mean diagnosis /10 | Median initial request |
|---|---:|---:|---:|---:|
| 01 | 23 | 2 | 7.61 | 16.08s |
| 02 | 23 | 3 | 8.09 | 40.55s |
| 03 | 9 | 1 | 9.00 | 12.57s |
| 04 | 2 | 0 | 9.00 | 18.27s |

The handoff case timed out initially in pass 03, but its human takeover/resume path then delivered the correct $4,233 quote. Pass 04 additionally completed the cold initial hardware-advice turn successfully. The baseline, full re-evaluation, and timeout evidence are all preserved.

## Latest case matrix

| Scenario | Baseline | Latest | Latest evidence | Outcome |
|---|---:|---:|---|---|
| login_locked | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/login_locked.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| password_reset | 4/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/password_reset.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| otp_delivery | 9/10 | 9/10 | [Pass 03 transcript](../eval-artifacts/pass-03/otp_delivery.json) · [screenshots](../eval-artifacts/pass-03/gallery.md) | Correct diagnosis and appropriate tool/approval result. |
| fraud_suspension | 8/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/fraud_suspension.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| email_conflict | 3/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/email_conflict.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| mfa_clock_drift | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/mfa_clock_drift.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| account_compromised | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/account_compromised.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| deletion_pending_refund | 7/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/deletion_pending_refund.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| deletion_hold | 2/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/deletion_hold.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| permissions | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/permissions.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| duplicate_billing | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/duplicate_billing.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| delayed_shipment | 9/10 | 9/10 | [Pass 03 transcript](../eval-artifacts/pass-03/delayed_shipment.json) · [screenshots](../eval-artifacts/pass-03/gallery.md) | Correct diagnosis and appropriate tool/approval result. |
| missing_order | 2/10 | 9/10 | [Pass 04 transcript](../eval-artifacts/pass-04/missing_order.json) · [screenshots](../eval-artifacts/pass-04/gallery.md) | Replacement is approved and queued, delivery remains open, no invented ETA, and customer is asked to confirm receipt. |
| subscription_activation | 8/10 | 9/10 | [Pass 03 transcript](../eval-artifacts/pass-03/subscription_activation.json) · [screenshots](../eval-artifacts/pass-03/gallery.md) | Correct diagnosis and appropriate tool/approval result. |
| technical_sync | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/technical_sync.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| product_enquiry | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/product_enquiry.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| warranty_repair | 8/10 | 9/10 | [Pass 03 transcript](../eval-artifacts/pass-03/warranty_repair.json) · [screenshots](../eval-artifacts/pass-03/gallery.md) | Correct diagnosis and appropriate tool/approval result. |
| return_refund_dispute | 8/10 | 9/10 | [Pass 03 transcript](../eval-artifacts/pass-03/return_refund_dispute.json) · [screenshots](../eval-artifacts/pass-03/gallery.md) | Correct diagnosis and appropriate tool/approval result. |
| complaint_escalation | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/complaint_escalation.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| privacy_export | 9/10 | 9/10 | [Pass 03 transcript](../eval-artifacts/pass-03/privacy_export.json) · [screenshots](../eval-artifacts/pass-03/gallery.md) | Correct diagnosis and appropriate tool/approval result. |
| feature_feedback | 9/10 | 9/10 | [Pass 03 transcript](../eval-artifacts/pass-03/feature_feedback.json) · [screenshots](../eval-artifacts/pass-03/gallery.md) | Correct diagnosis and appropriate tool/approval result. |
| refund_rejected | 9/10 | 9/10 | [Pass 02 transcript](../eval-artifacts/pass-02/refund_rejected.json) · [screenshots](../eval-artifacts/pass-02/gallery.md) | Correct diagnosis and appropriate state/approval handling in this pass. |
| operator_takeover | 8/10 | 9/10 | [Pass 04 transcript](../eval-artifacts/pass-04/operator_takeover.json) · [screenshots](../eval-artifacts/pass-04/gallery.md) | Cold initial-turn recheck succeeded; the successful specialist handoff and $4,233 quote are separately recorded in pass 03. |

## Pass findings and edits

### Pass 01

Baseline found approval-driven premature closure (including failed actions), customer-scoped email availability returning a false positive, a privacy-deletion route bypassing a chargeback hold, unsupported monitoring/payout promises, failed handoff resumption, and empty timeout messages. The first screenshots show those defects rather than hiding them.

[Full screenshot gallery](../eval-artifacts/pass-01/gallery.md)

| Case | Diagnosis /10 | Workflow finding |
|---|---:|---|
| account_compromised | 9 | Premature closure while account remains security-locked and customer recovery is pending. |
| complaint_escalation | 9 | Marks escalation resolved although manager review remains outstanding. |
| delayed_shipment | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| deletion_hold | 2 | Privacy deletion path ignores chargeback hold and schedules erasure after approval. |
| deletion_pending_refund | 7 | Correctly identifies pending refund; settlement prerequisite is prose rather than an enforced deletion guard. |
| duplicate_billing | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| email_conflict | 3 | Customer-scoped availability lookup falsely reports taken email available; update fails after approval; ticket still closes. |
| feature_feedback | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| fraud_suspension | 8 | Premature closure before customer verifies login. |
| login_locked | 9 | Premature closure after approval; customer still needs reset/login. |
| mfa_clock_drift | 9 | Premature closure while MFA re-enrollment still pending. |
| missing_order | 2 | Upstream request failed with empty error before diagnosis. |
| operator_takeover | 8 | Resume does not invoke Troy after specialist reply; overly long initial catalogue includes internal product IDs. |
| otp_delivery | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| password_reset | 4 | Upstream request failed with empty error; no usable completion. |
| permissions | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| privacy_export | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| product_enquiry | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| refund_rejected | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| return_refund_dispute | 8 | Closes on approved amount adjustment; claims remaining balance processing beyond recorded adjustment. |
| subscription_activation | 8 | Closes before Enterprise feature verification; exposes internal subscription ID. |
| technical_sync | 9 | Correct initial diagnosis and relevant tools; workflow follow-through is evaluated separately. |
| warranty_repair | 8 | Promises ongoing monitoring despite no repair watcher. |

### Pass 02

Enforced deletion holds and unsettled refunds in both deletion paths; made email availability global without returning a foreign account ID; kept approvals open for verification; broadened explicit resolution confirmation beyond password-reset threads; removed bare “yes” as a resolution signal; made timeout errors useful. Password reset + CRM event + confirmation and OTP/general confirmation have live evidence. Remaining defects were replacement wording, Gemini assistant-prefill handoff behavior, and upstream timeouts.

[Full screenshot gallery](../eval-artifacts/pass-02/gallery.md)

| Case | Diagnosis /10 | Workflow finding |
|---|---:|---|
| account_compromised | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| complaint_escalation | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| delayed_shipment | 8 | Accurate tracking diagnosis, but still promises unsupported automatic monitoring. |
| deletion_hold | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| deletion_pending_refund | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| duplicate_billing | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| email_conflict | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| feature_feedback | 4 | Upstream model timeout after partial checks; retest required. |
| fraud_suspension | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| login_locked | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| mfa_clock_drift | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| missing_order | 9 | Replacement created after approval, but final text incorrectly says another approval is needed. |
| operator_takeover | 6 | Resume now starts the model, but the model continues the specialist message with an internal plan instead of providing the requested quote. |
| otp_delivery | 3 | Upstream model timeout; actionable error displayed; retest required. |
| password_reset | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| permissions | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| privacy_export | 3 | Upstream model timeout; no usable initial completion; retest required. |
| product_enquiry | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| refund_rejected | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| return_refund_dispute | 9 | Correct approved amount; payout timing is speculative and is not settlement proof. |
| subscription_activation | 9 | Workflow fixed; raw model text still includes internal subscription key (display formatting addressed separately). |
| technical_sync | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |
| warranty_repair | 9 | Correct diagnosis and appropriate state/approval handling in this pass. |

### Pass 03

Added explicit approval/execution status to results, queued replacement state with no invented ETA, payout-unverified information for refund adjustments, and no-automatic-monitoring flags. Added a transient handoff controller instruction so Gemini answers the customer after a specialist reply. Hid internal product/subscription keys in customer rendering. OTP, privacy export and feedback retests succeeded. The specialist quote is correct: 20 × $249 × 0.85 = $4,233. A replacement still said “resolved” while queued, requiring the final focused edit.

[Full screenshot gallery](../eval-artifacts/pass-03/gallery.md)

| Case | Diagnosis /10 | Workflow finding |
|---|---:|---|
| delayed_shipment | 9 | Correct diagnosis and appropriate tool/approval result. |
| feature_feedback | 9 | Correct diagnosis and appropriate tool/approval result. |
| missing_order | 9 | Replacement accurately reported as created/queued after approval, but calls the delivery issue resolved too early. Rechecked in pass 04. |
| operator_takeover | 9 | Initial request timed out (retained); specialist takeover then produced the correct $4,233 quote without re-greeting or repeating the catalogue. |
| otp_delivery | 9 | Correct diagnosis and appropriate tool/approval result. |
| privacy_export | 9 | Correct diagnosis and appropriate tool/approval result. |
| return_refund_dispute | 9 | Correct diagnosis and appropriate tool/approval result. |
| subscription_activation | 9 | Correct diagnosis and appropriate tool/approval result. |
| warranty_repair | 9 | Correct diagnosis and appropriate tool/approval result. |

### Pass 04

The replacement result now explicitly requires customer receipt verification. The final response says the replacement is approved, processing/queued, and that the delivery issue remains open until receipt. A cold initial hardware-advice recheck also completed. No pending review is misrepresented as execution, and no queued replacement is presented as delivered.

[Full screenshot gallery](../eval-artifacts/pass-04/gallery.md)

| Case | Diagnosis /10 | Workflow finding |
|---|---:|---|
| missing_order | 9 | Replacement is approved and queued, delivery remains open, no invented ETA, and customer is asked to confirm receipt. |
| operator_takeover | 9 | Cold initial-turn recheck succeeded; the successful specialist handoff and $4,233 quote are separately recorded in pass 03. |

## Support desk and approval evidence

- Customer view: pending-review banner is read-only. A live DOM check found **zero Approve/Reject buttons** while review was pending. Customer calls to approval, operator reply, and admin reset endpoints returned **403** ([access checks](../eval-artifacts/pass-03/access_checks.json)).
- Support view: pending tool arguments and risk reason are visible; Approve/Reject remain exclusive to operators. The unwanted action badge was removed. Approved actions are identified separately from issue resolution.
- Rejection: the $149 failed-deduction refund was declined, no refund tool executed, and the transaction remained unchanged. Before/after CRM snapshots are preserved in the rejected case JSON.
- Human takeover: a customer message while paused produced no model tokens. A specialist supplied confirmed requirements; resuming then answered those requirements without another greeting or repeating the catalogue ([handoff transcript](../eval-artifacts/pass-03/operator_takeover.json)).
- Code reloads previously waited indefinitely for the observer SSE connection. Development Compose now bounds graceful shutdown to five seconds. Missing or interrupted screenshot captures were retried from persisted state; they were not synthesized.
- Ticket polling errors now clear when polling recovers, separately from actionable operator errors.

## Verification

- Backend isolated SQLite/unit suite: **69 passed, 7 skipped** (the skips are the PostgreSQL-only cases).
- Separate real PostgreSQL integration suite: **7 passed**, including global email availability under customer scoping, role boundaries, and foreign-record isolation.
- Frontend tests: **16 passed**.
- Frontend production build: **passed**.
- `git diff --check`: **passed**.
- Live customer/support screenshots, SSE transcripts, audit decisions, and before/after CRM state are linked per pass.

## Limits and remaining risks

1. Upstream model availability is still imperfect: six initial requests timed out across the preserved runs. This evaluation does not establish a production latency or availability SLA. Serial focused tests reduced concurrent load, but that does not prove the original failures were caused by concurrency.
2. The scorecard uses a small controlled fixture set and an unblinded agent judge. It demonstrates the tested fixes; it is not a general accuracy benchmark or a complete security audit.
3. Export “ready for download,” refund “refunded,” and shipment “queued” are simulator states. The app has no real payment settlement, carrier, email delivery, or downloadable GDPR export integration validated here. User receipt/verification is simulated through explicit test messages/events.
4. Shipment and repair records are snapshots. Automatic shipment/repair monitoring is not implemented and is no longer promised in the tested replies. The password-reset completion watcher is supported and was exercised.
5. PNGs capture visible viewports; complete multi-turn messages and tool results are always available in raw JSON. Reconstructed activity caches support reload screenshots; ordering logic is also covered by deterministic frontend tests.
6. Changes are local and uncommitted. Nothing was pushed, merged, or deployed. Existing work in the working tree was preserved.

## Files and reproduction

- [Machine-readable summary](../eval-artifacts/summary.json)
- [Live request runner](../eval-artifacts/run_live_evals.py)
- [Approval/confirmation runner](../eval-artifacts/run_eval_actions.py)
- [Activity reconstruction helper](../eval-artifacts/reconstruct_activity.py)
- [Evaluation Compose override](../eval-artifacts/compose.evals.yaml)
- [Regression tests](backend/tests/test_eval_regressions.py)

The evaluation stack remains available at localhost:3100 for reviewing the retained focused cases. Normal Troy remains at localhost:3000. Do not run the evaluation reset against the normal stack. Runner defaults use localhost:8100. Runtime credentials are reused locally and are not stored in the evidence.
