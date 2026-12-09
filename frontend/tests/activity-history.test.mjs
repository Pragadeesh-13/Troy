import { test } from "node:test";
import assert from "node:assert/strict";
import { activitiesAfterResponse, completedActivityLabel, startActivity, finishActivity, restoreActivity } from "../src/lib/activity-history.ts";

test("advancing status retains earlier completed steps", () => {
  let steps = startActivity([], 1, "Retrieving account details");
  steps = startActivity(steps, 1, "Investigating issue");
  assert.deepEqual(steps.map(step => [step.label, step.status]), [
    ["Retrieving account details", "completed"], ["Investigating issue", "running"],
  ]);
  steps = finishActivity(steps);
  assert.equal(steps.length, 1);
  assert.ok(steps.every(step => step.status === "completed"));
  assert.equal(startActivity(steps, 2, "Investigating issue").length, 2);
});

test("repeated events do not create duplicate activity", () => {
  const steps = startActivity([], 1, "Classifying request...");
  assert.equal(startActivity(steps, 1, "Classifying request"), steps);
});

test("request review stays before the greeting when tool discovery repeats it", () => {
  const steps = finishActivity(startActivity([], 1, "Reviewing your request", 0));
  assert.equal(startActivity(steps, 1, "Reviewing your request", 1), steps);
  assert.equal(startActivity(steps, 2, "Reviewing your request", 0).length, 2);
});

test("a successful retry replaces the stale request review warning", () => {
  for (const status of ["failed", "interrupted"]) {
    const steps = finishActivity(startActivity([], 2, "Reviewing your request"), status);
    assert.equal(startActivity(steps, 2, "Reviewing your request", 1), steps);
    const retry = startActivity(steps, 2, "Reviewing your request");
    assert.equal(retry.length, 1);
    assert.equal(retry[0].status, "running");
    assert.equal(finishActivity(retry)[0].status, "completed");
  }
});

test("generic preparation status is omitted from live and saved history", () => {
  const steps = startActivity([], 1, "Investigating issue");
  assert.equal(startActivity(steps, 1, "Preparing the next step"), steps);
  assert.deepEqual(restoreActivity([
    ...steps,
    { turn: 1, label: "Preparing the next step", status: "completed" },
  ]).map(step => step.label), ["Investigating issue"]);
});

test("failure preserves completed history and marks only active work", () => {
  const steps = startActivity(startActivity([], 1, "Reviewing account"), 1, "Investigating issue");
  assert.deepEqual(finishActivity(steps, "failed").map(step => step.status), ["completed", "failed"]);
});

test("refresh restores history without falsely completing interrupted work", () => {
  const steps = startActivity(startActivity([], 1, "Reviewing account"), 1, "Investigating issue");
  assert.deepEqual(restoreActivity(JSON.parse(JSON.stringify(steps))).map(step => step.status), ["completed", "interrupted"]);
  assert.deepEqual(restoreActivity([{ invalid: true }, null]), []);
});

test("activities stay between the replies that surrounded them in the stream", () => {
  let steps = startActivity([], 1, "Investigating issue", 0);
  steps = startActivity(steps, 1, "Retrieving account details", 1);
  steps = startActivity(steps, 1, "Investigating issue", 1);
  steps = startActivity(steps, 1, "Reviewing account permissions", 2);
  const order = [
    ...activitiesAfterResponse(steps, 1, 0).map(step => step.label),
    "I'll check your account",
    ...activitiesAfterResponse(steps, 1, 1).map(step => step.label),
    "Here are your account details",
    ...activitiesAfterResponse(steps, 1, 2).map(step => step.label),
  ];
  assert.deepEqual(order, [
    "I'll check your account", "Retrieving account details",
    "Here are your account details", "Reviewing account permissions",
  ]);
  const restored = restoreActivity(JSON.parse(JSON.stringify(steps)));
  assert.equal(activitiesAfterResponse(restored, 1, 2)[0].label, "Reviewing account permissions");
  assert.deepEqual(activitiesAfterResponse(restored, 2, 0), []);
});

test("investigating is replaced by a reply or the next concrete status", () => {
  const waiting = startActivity([], 1, "Investigating issue");
  assert.deepEqual(finishActivity(waiting), []);
  const next = startActivity(waiting, 1, "Retrieving account details");
  assert.deepEqual(next.map(step => step.label), ["Retrieving account details"]);
  assert.deepEqual(restoreActivity([{ turn: 1, label: "Investigating issue", status: "completed" }]), []);
});

test("suggestion preparation is hidden in live, restored and current history", () => {
  assert.deepEqual(startActivity([], 1, "Preparing suggested replies"), []);
  const old = [{ turn: 1, label: "Preparing suggested replies", status: "completed" }];
  assert.deepEqual(restoreActivity(old), []);
  assert.deepEqual(activitiesAfterResponse(old, 1, 0), []);
});

test("completed labels use past tense without changing running labels", () => {
  assert.equal(completedActivityLabel("Retrieving account details"), "Retrieved account details");
  assert.equal(completedActivityLabel("Reviewing recent sign-in activity"), "Reviewed recent sign-in activity");
  assert.equal(completedActivityLabel("Sending a password reset link"), "Sent a password reset link");
  assert.equal(completedActivityLabel("Classifying request"), "Request classified");
  assert.equal(completedActivityLabel("Running system diagnostics"), "Ran system diagnostics");
  assert.equal(startActivity([], 1, "Retrieving account details")[0].label, "Retrieving account details");
});

test("classification and investigation replace one another before the next reply", () => {
  const classifying = startActivity([], 1, "Classifying request...");
  const investigating = startActivity(classifying, 1, "Investigating issue");
  assert.deepEqual(investigating.map(step => step.label), ["Investigating issue"]);
  assert.deepEqual(finishActivity(investigating), []);
  const saved = [{ turn: 1, label: "Classifying request", status: "completed" }];
  assert.deepEqual(restoreActivity(saved), []);
  assert.deepEqual(activitiesAfterResponse(saved, 1, 0), []);
});

test("general thinking and investigation remain temporary", () => {
  const thinking = startActivity([], 1, "Thinking");
  const investigating = startActivity(thinking, 1, "Investigating");
  assert.deepEqual(investigating.map(step => step.label), ["Investigating"]);
  assert.deepEqual(finishActivity(investigating), []);
});
