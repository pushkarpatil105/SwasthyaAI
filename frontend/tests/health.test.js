import test from "node:test";
import assert from "node:assert/strict";
import { display, labReview, localTime, metrics, pressureReview } from "../src/pages/healthModules.js";

test("pressure review distinguishes separate days and flags very high readings", () => {
  const first = {measured_at:"2026-11-01T09:00", systolic:140, diastolic:89};
  const second = {...first, measured_at:"2026-11-02T09:00", systolic:135, diastolic:90};
  assert.match(pressureReview([first, first]), /repeat/);
  assert.match(pressureReview([second, first]), /multiple days/);
  assert.match(pressureReview([{...first, diastolic:120}]), /immediately/);
  assert.equal(display(metrics[0], first), "140/89");
  assert.equal(localTime(new Date(first.measured_at)), first.measured_at);
});

test("lab screening only interprets lab values", () => {
  assert.equal(labReview("glucose", {glucose:126}), undefined);
  assert.match(labReview("a1c", {a1c:"5.70"}), /prediabetes/);
  assert.match(labReview("a1c", {a1c:"6.50"}), /confirmation/);
  assert.equal(labReview("egfr", {egfr:"60.00"}), undefined);
  assert.match(labReview("egfr", {egfr:"59.00"}), /repeat testing/);
});
