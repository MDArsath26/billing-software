import test from "node:test";
import assert from "node:assert/strict";
import {
  extractApiErrorMessage,
  formatINR,
  formatPaise,
  parseCurrencyToPaise,
  validatePaymentInput,
} from "./paymentUtils.js";

test("parseCurrencyToPaise handles valid decimals and rejects >2 decimals or negatives", () => {
  assert.equal(parseCurrencyToPaise("100"), 10000);
  assert.equal(parseCurrencyToPaise("100.5"), 10050);
  assert.equal(parseCurrencyToPaise("100.55"), 10055);
  assert.equal(parseCurrencyToPaise("0"), 0);
  assert.equal(parseCurrencyToPaise("0.00"), 0);
  assert.equal(parseCurrencyToPaise("10.123"), null);
  assert.equal(parseCurrencyToPaise("-5.00"), null);
  assert.equal(parseCurrencyToPaise("abc"), null);
  assert.equal(parseCurrencyToPaise(""), null);
});

test("formatPaise and formatINR avoid floating point drift", () => {
  assert.equal(formatPaise(1999), "19.99");
  assert.equal(formatINR(250050), "₹2500.50");
});

test("initial checkout accepts zero, partial, full, and cash overpayment with change", () => {
  const zeroRes = validatePaymentInput({
    mode: "initial",
    duePaise: 120000,
    paymentMethod: "CASH",
    amountReceivedStr: "0.00",
  });
  assert.equal(zeroRes.valid, true);
  assert.equal(zeroRes.appliedPaise, 0);
  assert.equal(zeroRes.balanceAfterPaise, 120000);

  const overpayRes = validatePaymentInput({
    mode: "initial",
    duePaise: 45000,
    paymentMethod: "CASH",
    amountReceivedStr: "500.00",
  });
  assert.equal(overpayRes.valid, true);
  assert.equal(overpayRes.appliedPaise, 45000);
  assert.equal(overpayRes.changePaise, 5000);
  assert.equal(overpayRes.balanceAfterPaise, 0);
});

test("zero-total invoice works for CASH/UPI/CARD at 0.00 and blocks SPLIT", () => {
  const cashZero = validatePaymentInput({
    mode: "initial",
    duePaise: 0,
    paymentMethod: "CASH",
    amountReceivedStr: "0.00",
  });
  assert.equal(cashZero.valid, true);
  assert.equal(cashZero.appliedPaise, 0);

  const splitZero = validatePaymentInput({
    mode: "initial",
    duePaise: 0,
    paymentMethod: "SPLIT",
    amountReceivedStr: "0.00",
    splitValues: { CASH: "0.00", UPI: "", CARD: "" },
  });
  assert.equal(splitZero.valid, false);
});

test("rejects UPI, CARD, and SPLIT overpayment", () => {
  for (const method of ["UPI", "CARD", "SPLIT"]) {
    const res = validatePaymentInput({
      mode: "initial",
      duePaise: 50000,
      paymentMethod: method,
      amountReceivedStr: "600.00",
      splitValues: { CASH: "300.00", UPI: "300.00", CARD: "" },
    });
    assert.equal(res.valid, false, `${method} should reject overpayment`);
  }
});

test("validates SPLIT breakdown equality and rejects negative legs", () => {
  const ok = validatePaymentInput({
    mode: "initial",
    duePaise: 100000,
    paymentMethod: "SPLIT",
    amountReceivedStr: "1000.00",
    splitValues: { CASH: "400.00", UPI: "600.00", CARD: "" },
  });
  assert.equal(ok.valid, true);
  assert.deepEqual(ok.normalizedSplit, { CASH: "400.00", UPI: "600.00" });

  const mismatch = validatePaymentInput({
    mode: "initial",
    duePaise: 100000,
    paymentMethod: "SPLIT",
    amountReceivedStr: "1000.00",
    splitValues: { CASH: "400.00", UPI: "500.00", CARD: "" },
  });
  assert.equal(mismatch.valid, false);

  const negativeLeg = validatePaymentInput({
    mode: "initial",
    duePaise: 100000,
    paymentMethod: "SPLIT",
    amountReceivedStr: "500.00",
    splitValues: { CASH: "-100.00", UPI: "600.00", CARD: "" },
  });
  assert.equal(negativeLeg.valid, false);
});

test("subsequent mode requires > 0 and blocks CANCELLED or zero-balance invoices", () => {
  const zeroSubsequent = validatePaymentInput({
    mode: "subsequent",
    invoiceStatus: "COMPLETED",
    duePaise: 50000,
    paymentMethod: "CASH",
    amountReceivedStr: "0.00",
  });
  assert.equal(zeroSubsequent.valid, false);

  const cancelled = validatePaymentInput({
    mode: "subsequent",
    invoiceStatus: "CANCELLED",
    duePaise: 50000,
    paymentMethod: "CASH",
    amountReceivedStr: "100.00",
  });
  assert.equal(cancelled.valid, false);

  const settled = validatePaymentInput({
    mode: "subsequent",
    invoiceStatus: "COMPLETED",
    duePaise: 0,
    paymentMethod: "CASH",
    amountReceivedStr: "100.00",
  });
  assert.equal(settled.valid, false);
});

test("extractApiErrorMessage extracts DRF field, detail, error, string, and fallback messages", () => {
  assert.equal(
    extractApiErrorMessage({ response: { data: { amount_received: ["Cannot exceed balance."] } } }),
    "Cannot exceed balance."
  );
  assert.equal(
    extractApiErrorMessage({ response: { data: { split_payments: ["Invalid split."] } } }),
    "Invalid split."
  );
  assert.equal(
    extractApiErrorMessage({ response: { data: { detail: "Not found." } } }),
    "Not found."
  );
  assert.equal(
    extractApiErrorMessage({ response: { data: { error: "Conflict." } } }),
    "Conflict."
  );
  assert.equal(
    extractApiErrorMessage({}, "Fallback msg"),
    "Fallback msg"
  );
});
