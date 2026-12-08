export type ActivityStep = {
  turn: number;
  afterResponse?: number;
  label: string;
  status: "running" | "completed" | "failed" | "interrupted";
};

export function finishActivity(steps: ActivityStep[], status: ActivityStep["status"] = "completed"): ActivityStep[] {
  return steps
    .filter(step => !(status === "completed" && step.status === "running" && step.label.toLowerCase() === "investigating issue"))
    .map(step => step.status === "running" ? { ...step, status } : step);
}

export function startActivity(steps: ActivityStep[], turn: number, message: string, afterResponse = 0): ActivityStep[] {
  const label = message.trim().replace(/\.+$/, "");
  if (!label || label.toLowerCase() === "preparing the next step") return steps;
  const previous = steps.at(-1);
  if (previous?.turn === turn && previous.label === label && (previous.afterResponse || 0) === afterResponse) return steps;
  return [...finishActivity(steps), { turn, label, afterResponse, status: "running" }];
}

export function restoreActivity(value: unknown): ActivityStep[] {
  if (!Array.isArray(value)) return [];
  return value.filter((step): step is ActivityStep =>
    step && step.label !== "Preparing the next step" && !(step.label === "Investigating issue" && step.status === "completed") && Number.isInteger(step.turn) && step.turn > 0 && typeof step.label === "string" &&
    ["running", "completed", "failed", "interrupted"].includes(step.status)
  ).map(step => step.status === "running" ? { ...step, status: "interrupted" } : step);
}

export function activitiesAfterResponse(steps: ActivityStep[], turn: number, response: number): ActivityStep[] {
  return steps.filter(step => step.turn === turn && (step.afterResponse || 0) === response && !(step.label.toLowerCase() === "investigating issue" && step.status === "completed"));
}
