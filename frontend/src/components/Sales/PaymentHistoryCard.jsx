import React from "react";
import { Banknote, Printer, Receipt } from "lucide-react";
import { Button, EmptyState, StatusBadge } from "../ui";
import { formatINR, parseCurrencyToPaise } from "./paymentUtils";
import "./PaymentHistoryCard.css";

const PAYMENT_STATUS_VARIANTS = {
  PAID: "warning",
  PARTIAL: "info",
  UNPAID: "neutral",
  PARTIALLY_REFUNDED: "warning",
  REFUNDED: "danger",
};

const toPaiseSafe = (value) => {
  const parsed = parseCurrencyToPaise(value);
  if (parsed !== null) return parsed;
  const num = Number(value);
  if (Number.isFinite(num) && num >= 0) return Math.round(num * 100);
  return 0;
};

const formatDateTime = (iso) => {
  if (!iso) return "-";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "-";
  return d.toLocaleString();
};

const formatSplitSummary = (splitMap) => {
  if (!splitMap || typeof splitMap !== "object") return "";
  const entries = Object.entries(splitMap).filter(([, amt]) => toPaiseSafe(amt) > 0);
  if (entries.length === 0) return "";
  return entries.map(([method, amt]) => `${method} ${formatINR(toPaiseSafe(amt))}`).join(" • ");
};

const PaymentHistoryCard = ({
  invoice,
  canCollectPayment = false,
  onReceivePayment,
  onViewReceipt,
}) => {
  if (!invoice) return null;

  const payments = Array.isArray(invoice.payments) ? invoice.payments : [];
  const isTracked = Boolean(invoice.payment_tracking_initialized || payments.length > 0);
  const isCancelled = String(invoice.status || "").toUpperCase() === "CANCELLED";

  const totalPaise = toPaiseSafe(invoice.total);
  const totalReceivedPaise = toPaiseSafe(invoice.total_received);
  const totalRefundedPaise = toPaiseSafe(invoice.total_refunded);
  const balanceAdjustedPaise = toPaiseSafe(invoice.total_balance_adjusted);
  const balanceDuePaise = toPaiseSafe(invoice.balance_due);

  const canReceiveAdditional =
    canCollectPayment && isTracked && !isCancelled && balanceDuePaise > 0;

  if (!isTracked) {
    return (
      <section className="kn-pay-card" aria-label="Payment Summary">
        <div className="kn-pay-card__header">
          <div className="kn-pay-card__title-group">
            <h2 className="kn-pay-card__title">Payment Summary</h2>
            <StatusBadge variant="neutral">LEGACY INVOICE</StatusBadge>
          </div>
        </div>
        <div className="kn-pay-card__notice">
          This invoice was created prior to multi-payment tracking ({invoice.payment_method || "CASH"} •{" "}
          {formatINR(totalPaise)}).
        </div>
      </section>
    );
  }

  const paymentStatus = invoice.payment_status || "UNPAID";
  const badgeVariant = PAYMENT_STATUS_VARIANTS[paymentStatus] || "neutral";

  return (
    <section className="kn-pay-card" aria-label="Payment Summary and History">
      <div className="kn-pay-card__header">
        <div className="kn-pay-card__title-group">
          <h2 className="kn-pay-card__title">Payment Summary &amp; History</h2>
          <StatusBadge variant={badgeVariant}>
            {paymentStatus.replace(/_/g, " ")}
          </StatusBadge>
        </div>

        {canReceiveAdditional && (
          <Button variant="gold" onClick={() => onReceivePayment?.()}>
            <Banknote size={16} aria-hidden="true" />
            <span>Receive Additional Payment</span>
          </Button>
        )}
      </div>

      <div className="kn-pay-card__summary">
        <div className="kn-pay-stat">
          <span className="kn-pay-stat__label">Invoice Total</span>
          <span className="kn-pay-stat__value">{formatINR(totalPaise)}</span>
        </div>
        <div className="kn-pay-stat">
          <span className="kn-pay-stat__label">Total Received</span>
          <span className="kn-pay-stat__value">{formatINR(totalReceivedPaise)}</span>
        </div>
        {totalRefundedPaise > 0 && (
          <div className="kn-pay-stat">
            <span className="kn-pay-stat__label">Total Refunded</span>
            <span className="kn-pay-stat__value">{formatINR(totalRefundedPaise)}</span>
          </div>
        )}
        {balanceAdjustedPaise > 0 && (
          <div className="kn-pay-stat">
            <span className="kn-pay-stat__label">Return Balance Adj.</span>
            <span className="kn-pay-stat__value">{formatINR(balanceAdjustedPaise)}</span>
          </div>
        )}
        <div className={`kn-pay-stat ${balanceDuePaise > 0 ? "kn-pay-stat--due" : ""}`}>
          <span className="kn-pay-stat__label">Balance Due</span>
          <span className="kn-pay-stat__value">{formatINR(balanceDuePaise)}</span>
        </div>
      </div>

      {isCancelled && balanceDuePaise > 0 && (
        <div className="kn-pay-card__notice">
          This invoice is cancelled. Additional payment collection is disabled.
        </div>
      )}

      {payments.length === 0 ? (
        <EmptyState
          icon={Receipt}
          title="No payments recorded yet"
          description={
            balanceDuePaise > 0 && !isCancelled
              ? "Collect full or partial payment against this invoice using Receive Additional Payment."
              : "No payment transactions exist for this invoice."
          }
        />
      ) : (
        <>
          <div className="kn-pay-ledger-table-wrap">
            <table className="kn-pay-ledger-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Receipt #</th>
                  <th>Method</th>
                  <th>Received</th>
                  <th>Applied</th>
                  <th>Change</th>
                  <th>Notes</th>
                  <th>Receipt</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((pay) => {
                  const splitText =
                    pay.payment_method === "SPLIT"
                      ? formatSplitSummary(pay.split_payments)
                      : "";
                  const changePaise = toPaiseSafe(pay.change_amount);
                  return (
                    <tr key={pay.id || pay.receipt_no}>
                      <td>{formatDateTime(pay.created_at)}</td>
                      <td className="font-semibold tabular-nums">{pay.receipt_no}</td>
                      <td>
                        <StatusBadge variant="neutral">{pay.payment_method}</StatusBadge>
                        {splitText && <div className="kn-pay-split-sub">{splitText}</div>}
                      </td>
                      <td className="tabular-nums font-semibold">
                        {formatINR(toPaiseSafe(pay.amount_tendered))}
                      </td>
                      <td className="tabular-nums">
                        {formatINR(toPaiseSafe(pay.applied_amount))}
                      </td>
                      <td className="tabular-nums">
                        {changePaise > 0 ? formatINR(changePaise) : "—"}
                      </td>
                      <td>{pay.notes || "—"}</td>
                      <td>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => onViewReceipt?.(pay)}
                        >
                          <Printer size={14} aria-hidden="true" />
                          <span>Receipt</span>
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="kn-pay-ledger-mobile">
            {payments.map((pay) => {
              const splitText =
                pay.payment_method === "SPLIT"
                  ? formatSplitSummary(pay.split_payments)
                  : "";
              const changePaise = toPaiseSafe(pay.change_amount);
              return (
                <div className="kn-pay-mobile-item" key={pay.id || pay.receipt_no}>
                  <div className="kn-pay-mobile-item__top">
                    <strong className="tabular-nums">{pay.receipt_no}</strong>
                    <StatusBadge variant="neutral">{pay.payment_method}</StatusBadge>
                  </div>
                  <div className="kn-pay-mobile-item__row">
                    <span>Date</span>
                    <span>{formatDateTime(pay.created_at)}</span>
                  </div>
                  <div className="kn-pay-mobile-item__row">
                    <span>Received</span>
                    <strong>{formatINR(toPaiseSafe(pay.amount_tendered))}</strong>
                  </div>
                  <div className="kn-pay-mobile-item__row">
                    <span>Applied</span>
                    <strong>{formatINR(toPaiseSafe(pay.applied_amount))}</strong>
                  </div>
                  {changePaise > 0 && (
                    <div className="kn-pay-mobile-item__row">
                      <span>Change</span>
                      <strong>{formatINR(changePaise)}</strong>
                    </div>
                  )}
                  {splitText && <div className="kn-pay-split-sub">{splitText}</div>}
                  {pay.notes && (
                    <div className="kn-pay-mobile-item__row">
                      <span>Notes</span>
                      <span>{pay.notes}</span>
                    </div>
                  )}
                  <Button
                    variant="secondary"
                    size="sm"
                    fullWidth
                    onClick={() => onViewReceipt?.(pay)}
                  >
                    <Printer size={14} aria-hidden="true" />
                    <span>View / Print Receipt</span>
                  </Button>
                </div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
};

export default PaymentHistoryCard;
