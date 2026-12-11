import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import { AlertCircle, Banknote, CreditCard, QrCode, Split } from "lucide-react";
import { Button, Modal, useToast } from "../ui";
import {
  extractApiErrorMessage,
  formatINR,
  formatPaise,
  parseCurrencyToPaise,
  validatePaymentInput,
} from "./paymentUtils";
import "./ReceivePaymentModal.css";

const PAYMENT_METHODS = [
  { key: "CASH", label: "Cash", Icon: Banknote },
  { key: "UPI", label: "UPI", Icon: QrCode },
  { key: "CARD", label: "Card", Icon: CreditCard },
  { key: "SPLIT", label: "Split", Icon: Split },
];

const SPLIT_KEYS = ["CASH", "UPI", "CARD"];

const generateIdempotencyKey = () => {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `pay-${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
};

const ReceivePaymentModal = ({
  isOpen,
  onClose,
  mode = "initial",
  amountDue = "0.00",
  invoiceNo = "",
  invoiceStatus = "",
  defaultMethod = "CASH",
  onConfirm,
  submitting = false,
}) => {
  const toast = useToast();
  const amountInputId = useId();
  const notesInputId = useId();
  const amountInputRef = useRef(null);
  const splitCashRef = useRef(null);
  const submittingRef = useRef(false);
  const prevIsOpenRef = useRef(false);
  const idempotencyKeyRef = useRef(generateIdempotencyKey());
  const lastPayloadSignatureRef = useRef("");

  const duePaise = useMemo(() => {
    const parsed = parseCurrencyToPaise(amountDue);
    if (parsed !== null) return parsed;
    const numeric = Number(amountDue);
    if (Number.isFinite(numeric) && numeric >= 0) {
      return Math.round(numeric * 100);
    }
    return 0;
  }, [amountDue]);

  const [paymentMethod, setPaymentMethod] = useState("CASH");
  const [amountReceivedStr, setAmountReceivedStr] = useState("0.00");
  const [splitValues, setSplitValues] = useState({ CASH: "", UPI: "", CARD: "" });
  const [notes, setNotes] = useState("");
  const [localSubmitting, setLocalSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");

  const isBusy = localSubmitting || submitting;

  // Reset modal form state and issue a fresh idempotency key only on closed -> open transition
  useEffect(() => {
    const wasOpen = prevIsOpenRef.current;
    prevIsOpenRef.current = isOpen;
    if (!isOpen || wasOpen) return;

    const normalizedDefault = PAYMENT_METHODS.some((m) => m.key === defaultMethod)
      ? defaultMethod
      : "CASH";
    const initialAmount = formatPaise(duePaise);
    setPaymentMethod(normalizedDefault);
    setAmountReceivedStr(initialAmount);
    setSplitValues(
      normalizedDefault === "SPLIT" && duePaise > 0
        ? { CASH: initialAmount, UPI: "0.00", CARD: "0.00" }
        : { CASH: "", UPI: "", CARD: "" }
    );
    setNotes("");
    setSubmitError("");
    setLocalSubmitting(false);
    submittingRef.current = false;
    idempotencyKeyRef.current = generateIdempotencyKey();
    lastPayloadSignatureRef.current = "";
  }, [isOpen, duePaise, defaultMethod]);

  // Focus primary input when modal opens
  useEffect(() => {
    if (!isOpen) return undefined;
    const timer = window.setTimeout(() => {
      if (paymentMethod === "SPLIT") {
        splitCashRef.current?.focus();
      } else {
        amountInputRef.current?.focus();
        amountInputRef.current?.select();
      }
    }, 30);
    return () => window.clearTimeout(timer);
  }, [isOpen, paymentMethod]);

  const handleMethodChange = (nextMethod) => {
    if (isBusy) return;
    setPaymentMethod(nextMethod);
    setSubmitError("");
    if (nextMethod === "SPLIT") {
      const currentPaise = parseCurrencyToPaise(amountReceivedStr);
      const seedPaise =
        currentPaise !== null && currentPaise > 0 && currentPaise <= duePaise
          ? currentPaise
          : duePaise;
      const seedStr = formatPaise(seedPaise);
      setSplitValues({
        CASH: seedPaise > 0 ? seedStr : "",
        UPI: "",
        CARD: "",
      });
      setAmountReceivedStr(seedStr);
    } else if (nextMethod === "UPI" || nextMethod === "CARD") {
      const currentPaise = parseCurrencyToPaise(amountReceivedStr);
      if (currentPaise !== null && currentPaise > duePaise) {
        setAmountReceivedStr(formatPaise(duePaise));
      }
    }
  };

  const handleSplitChange = (legKey, value) => {
    if (isBusy) return;
    const nextSplit = { ...splitValues, [legKey]: value };
    setSplitValues(nextSplit);
    setSubmitError("");

    let sumPaise = 0;
    let allValid = true;
    for (const key of SPLIT_KEYS) {
      const raw = (nextSplit[key] || "").trim();
      if (!raw) continue;
      const parsed = parseCurrencyToPaise(raw);
      if (parsed === null) {
        allValid = false;
        break;
      }
      sumPaise += parsed;
    }
    if (allValid) {
      setAmountReceivedStr(formatPaise(sumPaise));
    }
  };

  const handleQuickFullAmount = () => {
    if (isBusy) return;
    const fullStr = formatPaise(duePaise);
    setSubmitError("");
    setAmountReceivedStr(fullStr);
    if (paymentMethod === "SPLIT") {
      setSplitValues({ CASH: duePaise > 0 ? fullStr : "", UPI: "", CARD: "" });
    }
  };

  const handleQuickUnpaid = () => {
    if (isBusy || mode !== "initial") return;
    setSubmitError("");
    if (paymentMethod === "SPLIT") {
      setPaymentMethod("CASH");
      setSplitValues({ CASH: "", UPI: "", CARD: "" });
    }
    setAmountReceivedStr("0.00");
  };

  const validation = useMemo(
    () =>
      validatePaymentInput({
        mode,
        invoiceStatus,
        duePaise,
        paymentMethod,
        amountReceivedStr,
        splitValues,
      }),
    [mode, invoiceStatus, duePaise, paymentMethod, amountReceivedStr, splitValues]
  );

  const liveTenderedPaise = useMemo(() => {
    const parsed = parseCurrencyToPaise(amountReceivedStr);
    return parsed !== null ? parsed : 0;
  }, [amountReceivedStr]);

  const liveAppliedPaise = Math.min(liveTenderedPaise, duePaise);
  const liveChangePaise =
    paymentMethod === "CASH" ? Math.max(0, liveTenderedPaise - duePaise) : 0;
  const liveBalanceAfterPaise = Math.max(0, duePaise - liveAppliedPaise);

  const handleSafeClose = () => {
    if (isBusy) return;
    onClose?.();
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submittingRef.current || isBusy) return;

    if (!validation.valid) {
      setSubmitError(validation.error);
      return;
    }

    const payload = {
      amount_received: formatPaise(validation.tenderedPaise),
      payment_method: paymentMethod,
      ...(paymentMethod === "SPLIT"
        ? { split_payments: validation.normalizedSplit }
        : {}),
      notes: notes.trim(),
    };

    const payloadSignature = JSON.stringify(payload);
    if (
      lastPayloadSignatureRef.current &&
      lastPayloadSignatureRef.current !== payloadSignature
    ) {
      idempotencyKeyRef.current = generateIdempotencyKey();
    }
    lastPayloadSignatureRef.current = payloadSignature;

    submittingRef.current = true;
    setLocalSubmitting(true);
    setSubmitError("");

    try {
      await onConfirm?.({
        ...payload,
        idempotencyKey: idempotencyKeyRef.current,
      });
    } catch (err) {
      const msg = extractApiErrorMessage(err, "Failed to process payment. Please try again.");
      setSubmitError(msg);
      toast?.error?.(msg);
    } finally {
      submittingRef.current = false;
      setLocalSubmitting(false);
    }
  };

  const modalTitle =
    mode === "subsequent"
      ? `Receive Payment${invoiceNo ? ` • ${invoiceNo}` : ""}`
      : "Receive Payment";

  const footer = (
    <div className="kn-pay-footer">
      <Button
        variant="secondary"
        onClick={handleSafeClose}
        disabled={isBusy}
      >
        Cancel
      </Button>
      <Button
        type="submit"
        form="kn-receive-payment-form"
        variant="gold"
        loading={isBusy}
        disabled={isBusy || !validation.valid}
      >
        {isBusy ? "Processing..." : "Confirm Payment"}
      </Button>
    </div>
  );

  return (
    <Modal
      isOpen={isOpen}
      onClose={handleSafeClose}
      title={modalTitle}
      size="md"
      footer={footer}
    >
      <form
        id="kn-receive-payment-form"
        className="kn-pay-modal"
        onSubmit={handleSubmit}
        noValidate
      >
        <div className="kn-pay-due-banner">
          <div className="kn-pay-due-banner__meta">
            <span className="kn-pay-due-banner__label">
              {mode === "subsequent" ? "Outstanding Balance Due" : "Invoice Total"}
            </span>
            {invoiceNo && (
              <span className="kn-pay-due-banner__sub">{invoiceNo}</span>
            )}
          </div>
          <span className="kn-pay-due-banner__amount">{formatINR(duePaise)}</span>
        </div>

        <div className="kn-pay-field">
          <span className="kn-pay-label" id="kn-pay-method-label">
            Payment Method
          </span>
          <div
            className="kn-pay-methods"
            role="group"
            aria-labelledby="kn-pay-method-label"
          >
            {PAYMENT_METHODS.map((methodItem) => {
              const active = paymentMethod === methodItem.key;
              return (
                <button
                  key={methodItem.key}
                  type="button"
                  className={`kn-pay-method-btn ${active ? "is-active" : ""}`}
                  aria-pressed={active}
                  disabled={isBusy}
                  onClick={() => handleMethodChange(methodItem.key)}
                >
                  {React.createElement(methodItem.Icon, { size: 16, "aria-hidden": true })}
                  <span>{methodItem.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {paymentMethod === "SPLIT" && (
          <div className="kn-pay-field">
            <span className="kn-pay-label">Split Payment Breakdown</span>
            <div className="kn-pay-split-grid">
              {SPLIT_KEYS.map((legKey, idx) => (
                <div className="kn-pay-split-cell" key={legKey}>
                  <label htmlFor={`kn-split-${legKey}`}>{legKey}</label>
                  <input
                    id={`kn-split-${legKey}`}
                    ref={idx === 0 ? splitCashRef : undefined}
                    type="text"
                    inputMode="decimal"
                    className="kn-pay-input"
                    placeholder="0.00"
                    value={splitValues[legKey]}
                    disabled={isBusy}
                    onChange={(e) => handleSplitChange(legKey, e.target.value)}
                  />
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="kn-pay-field">
          <label className="kn-pay-label" htmlFor={amountInputId}>
            Amount Received
          </label>
          <div className="kn-pay-amount-row">
            <div className="kn-pay-input-wrap">
              <span className="kn-pay-currency-prefix" aria-hidden="true">
                ₹
              </span>
              <input
                id={amountInputId}
                ref={amountInputRef}
                type="text"
                inputMode="decimal"
                className="kn-pay-input kn-pay-input--currency"
                value={amountReceivedStr}
                readOnly={paymentMethod === "SPLIT"}
                disabled={isBusy}
                onChange={(e) => {
                  setAmountReceivedStr(e.target.value);
                  setSubmitError("");
                }}
                placeholder="0.00"
              />
            </div>

            {mode === "initial" && (
              <div className="kn-pay-quick-actions">
                <button
                  type="button"
                  className="kn-pay-quick-chip"
                  disabled={isBusy}
                  onClick={handleQuickFullAmount}
                >
                  Full Amount ({formatINR(duePaise)})
                </button>
                <button
                  type="button"
                  className="kn-pay-quick-chip kn-pay-quick-chip--neutral"
                  disabled={isBusy}
                  onClick={handleQuickUnpaid}
                >
                  Unpaid (₹0)
                </button>
              </div>
            )}
          </div>
        </div>

        <div className="kn-pay-summary" aria-live="polite">
          <div className="kn-pay-summary__row">
            <span>Applied to Invoice</span>
            <strong>{formatINR(liveAppliedPaise)}</strong>
          </div>
          <div className="kn-pay-summary__row kn-pay-summary__row--highlight">
            <span>Balance Due After Payment</span>
            <strong>{formatINR(liveBalanceAfterPaise)}</strong>
          </div>
          {liveChangePaise > 0 && (
            <div className="kn-pay-summary__row kn-pay-summary__row--change">
              <span>Cash Change</span>
              <strong>{formatINR(liveChangePaise)}</strong>
            </div>
          )}
        </div>

        <div className="kn-pay-field">
          <label className="kn-pay-label" htmlFor={notesInputId}>
            Payment Notes (Optional)
          </label>
          <input
            id={notesInputId}
            type="text"
            className="kn-pay-input"
            maxLength={300}
            value={notes}
            disabled={isBusy}
            onChange={(e) => {
              setNotes(e.target.value);
              setSubmitError("");
            }}
            placeholder="e.g. UPI ref, partial payment note"
          />
        </div>

        {(submitError || (!validation.valid && validation.error)) && (
          <div className="kn-pay-error" role="alert">
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: "2px" }} aria-hidden="true" />
            <span>{submitError || validation.error}</span>
          </div>
        )}
      </form>
    </Modal>
  );
};

export default ReceivePaymentModal;
