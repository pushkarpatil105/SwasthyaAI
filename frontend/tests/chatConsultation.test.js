import test from "node:test";
import assert from "node:assert/strict";
import { offerConsultation } from "../src/components/chatConsultation.js";

const user = content => ({role:"user", content});
const bot = content => ({role:"bot", content});

test("offers an online consultation while waiting and after a reply", () => {
  for (const text of ["I have fever and headache", "My back hurts", "Mujhe bukhar hai", "मुझे बुखार है", "Can I speak to a doctor?"]) {
    assert.ok(offerConsultation([user(text)]));
    assert.ok(offerConsultation([user(text), bot("How long has it been?")]));
    assert.ok(offerConsultation([user(text), {...bot("For emergencies, call emergency services"), tone:"error"}]));
  }
});

test("does not promote appointments over urgent guidance", () => {
  for (const text of ["fever with chest pain", "I can't breathe and feel dizzy", "severe bleeding and pain"]) {
    assert.equal(offerConsultation([user(text)]), false);
  }
  assert.equal(offerConsultation([user("headache"), bot("Call emergency services")]), false);
});

test("ignores greetings, assistant suggestions and earlier turns after topic changes", () => {
  assert.equal(offerConsultation([bot("Hello")]), false);
  assert.equal(offerConsultation([user("Hi"), bot("Do you have a cough?")]), false);
  assert.equal(offerConsultation([user("rash"), bot("Hi"), user("How do I edit my profile?")]), false);
});
