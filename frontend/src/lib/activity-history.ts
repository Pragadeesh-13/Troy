export type ActivityStep = {
  turn: number;
  afterResponse?: number;
  label: string;
  status: "running" | "completed" | "failed" | "interrupted";
};

function hiddenActivity(label: string): boolean {
  return ["preparing the next step", "preparing suggested replies"].includes(label.trim().replace(/\.+$/, "").toLowerCase());
}

function transientActivity(label: string): boolean {
  return ["classifying request", "investigating issue", "investigating", "thinking"].includes(label.trim().replace(/\.+$/, "").toLowerCase());
}

export function completedActivityLabel(label: string): string {
  const exact: Record<string, string> = {
    "Classifying request": "Request classified",
    "Resuming action": "Action resumed",
  };
  if (exact[label]) return exact[label];
  const verbs: Record<string, string> = {
    Retrieving: "Retrieved", Reviewing: "Reviewed", Checking: "Checked",
    Sending: "Sent", Resending: "Resent", Unlocking: "Unlocked",
    Updating: "Updated", Resetting: "Reset", Securing: "Secured",
    Processing: "Processed", Generating: "Generated", Preparing: "Prepared",
    Applying: "Applied", Opening: "Opened", Tracking: "Tracked",
    Cancelling: "Cancelled", Creating: "Created", Repairing: "Repaired",
    Running: "Ran", Synchronizing: "Synchronized", Resyncing: "Resynced",
    Escalating: "Escalated", Searching: "Searched", Comparing: "Compared",
    Scheduling: "Scheduled", Adjusting: "Adjusted", Logging: "Logged",
    Issuing: "Issued", Submitting: "Submitted", Finding: "Found",
  };
  return label.replace(/^\w+/, verb => verbs[verb] || verb);
}

export function finishActivity(steps: ActivityStep[], status: ActivityStep["status"] = "completed"): ActivityStep[] {
  return steps
    .filter(step => !(status === "completed" && step.status === "running" && transientActivity(step.label)))
    .map(step => step.status === "running" ? { ...step, status } : step);
}

export function startActivity(steps: ActivityStep[], turn: number, message: string, afterResponse = 0): ActivityStep[] {
  const label = message.trim().replace(/\.+$/, "");
  if (!label || hiddenActivity(label)) return steps;
  if (label === "Reviewing your request") {
    const reviewIndex = steps.findIndex(step => step.turn === turn && step.label === label);
    if (reviewIndex !== -1) {
      const { status } = steps[reviewIndex];
      if (afterResponse === 0 && (status === "failed" || status === "interrupted")) {
        return steps.map((step, index) => index === reviewIndex ? { ...step, status: "running" } : step);
      }
      return steps;
    }
  }
  const previous = steps.at(-1);
  if (previous?.turn === turn && previous.label === label && (previous.afterResponse || 0) === afterResponse) return steps;
  return [...finishActivity(steps), { turn, label, afterResponse, status: "running" }];
}

export function restoreActivity(value: unknown): ActivityStep[] {
  if (!Array.isArray(value)) return [];
  return value.filter((step): step is ActivityStep =>
    step && typeof step.label === "string" && !hiddenActivity(step.label) && !(transientActivity(step.label) && step.status === "completed") && Number.isInteger(step.turn) && step.turn > 0 && typeof step.label === "string" &&
    ["running", "completed", "failed", "interrupted"].includes(step.status)
  ).map(step => step.status === "running" ? { ...step, status: "interrupted" } : step);
}

export function activitiesAfterResponse(steps: ActivityStep[], turn: number, response: number): ActivityStep[] {
  return steps.filter(step => !hiddenActivity(step.label) && step.turn === turn && (step.afterResponse || 0) === response && !(transientActivity(step.label) && step.status === "completed"));
}
