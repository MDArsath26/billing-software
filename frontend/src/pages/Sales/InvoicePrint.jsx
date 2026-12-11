import React from "react";
import "./InvoicePrint.css";

const formatMoney = (value) => {
  const num = Number.parseFloat(value ?? 0);
  return Number.isFinite(num) ? num.toFixed(2) : "0.00";
};

const InvoicePrint = React.forwardRef(({ invoice, settings, payment = null }, ref) => {
  if (!invoice) return null;

  const receiptFormat = settings?.receipt_format || "A4";
  const isThermal = receiptFormat === "THERMAL_80MM" || receiptFormat === "THERMAL_58MM";
  const gstEnabled = Boolean(invoice.is_gst_enabled);
  const paymentsList = Array.isArray(invoice.payments) ? invoice.payments : [];
  const activePayment =
    payment || (paymentsList.length === 1 ? paymentsList[0] : null);
  const hasPaymentTracking = Boolean(
    invoice.payment_tracking_initialized || paymentsList.length > 0 || payment
  );
  const receiptNo = activePayment?.receipt_no || invoice.latest_receipt_no;
  const displayMethod = activePayment?.payment_method || invoice.payment_method;
  const splitMap =
    displayMethod === "SPLIT" && activePayment?.split_payments
      ? activePayment.split_payments
      : displayMethod === "SPLIT" && invoice.split_payments
      ? invoice.split_payments
      : null;
  const amountCollected = activePayment
    ? activePayment.amount_tendered
    : invoice.total_received;
  const changeAmount = activePayment
    ? activePayment.change_amount
    : invoice.last_change_amount;
  const balanceDue = invoice.balance_due;

  return (
    <div
      ref={ref}
      className={`print-container ${isThermal ? "print-thermal" : ""}`}
      style={
        receiptFormat === "THERMAL_58MM"
          ? { maxWidth: "58mm", fontSize: "11px" }
          : receiptFormat === "THERMAL_80MM"
          ? { maxWidth: "80mm", fontSize: "12px" }
          : {}
      }
    >
      <div className="print-header">
        <div className="store-info">
          <h1>{settings?.store_name || settings?.trade_name || "Kanakku Store"}</h1>
          {settings?.address && <p>{settings.address}</p>}
          {settings?.phone && <p>Phone: {settings.phone}</p>}
          {gstEnabled && settings?.gstin && <p>GSTIN: {settings.gstin}</p>}
        </div>
        <div className="invoice-info">
          <h2>{gstEnabled ? "TAX INVOICE" : "RETAIL BILL"}</h2>
          <table>
            <tbody>
              <tr>
                <td>Invoice No:</td>
                <td>
                  <strong>{invoice.invoice_no}</strong>
                </td>
              </tr>
              <tr>
                <td>Date:</td>
                <td>{new Date(invoice.created_at).toLocaleDateString()}</td>
              </tr>
              <tr>
                <td>Status:</td>
                <td>{invoice.status || "COMPLETED"}</td>
              </tr>
              {hasPaymentTracking && receiptNo && (
                <tr>
                  <td>Receipt No:</td>
                  <td>
                    <strong>{receiptNo}</strong>
                  </td>
                </tr>
              )}
              {hasPaymentTracking && invoice.payment_status && (
                <tr>
                  <td>Payment:</td>
                  <td>{invoice.payment_status}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <hr />

      <div className="customer-section">
        <h3>Bill To:</h3>
        <p>
          <strong>{invoice.customer_name || "Walk-in Customer"}</strong>
        </p>
        {invoice.customer_address && <p>{invoice.customer_address}</p>}
        {invoice.customer_phone && <p>Phone: {invoice.customer_phone}</p>}
      </div>

      <table className="print-table">
        <thead>
          <tr>
            <th>#</th>
            <th>Item</th>
            <th className="text-right">Price</th>
            <th className="text-center">Qty</th>
            {gstEnabled && <th className="text-right">GST</th>}
            <th className="text-right">Total</th>
          </tr>
        </thead>
        <tbody>
          {(invoice.items || []).map((item, index) => (
            <tr key={index}>
              <td>{index + 1}</td>
              <td>
                {item.name}
                {item.variant_label && <div className="sku">{item.variant_label}</div>}
                {item.sku && <div className="sku">SKU: {item.sku}</div>}
              </td>
              <td className="text-right">₹{parseFloat(item.unit_price).toFixed(2)}</td>
              <td className="text-center">{item.qty}</td>
              {gstEnabled && (
                <td className="text-right">{parseFloat(item.gst_rate || 0).toFixed(1)}%</td>
              )}
              <td className="text-right">₹{parseFloat(item.line_total).toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="print-footer">
        <div className="totals-box">
          <div className="row">
            <span>Subtotal:</span>
            <span>₹{parseFloat(invoice.subtotal || 0).toFixed(2)}</span>
          </div>
          {gstEnabled && parseFloat(invoice.tax_amount || 0) > 0 && (
            <>
              {parseFloat(invoice.igst_amount || 0) > 0 ? (
                <div className="row">
                  <span>IGST:</span>
                  <span>₹{parseFloat(invoice.igst_amount).toFixed(2)}</span>
                </div>
              ) : (
                <>
                  <div className="row">
                    <span>CGST:</span>
                    <span>₹{parseFloat(invoice.cgst_amount || 0).toFixed(2)}</span>
                  </div>
                  <div className="row">
                    <span>SGST:</span>
                    <span>₹{parseFloat(invoice.sgst_amount || 0).toFixed(2)}</span>
                  </div>
                </>
              )}
            </>
          )}
          {parseFloat(invoice.discount_amount || 0) > 0 && (
            <div className="row">
              <span>Discount:</span>
              <span>-₹{parseFloat(invoice.discount_amount).toFixed(2)}</span>
            </div>
          )}
          <div className="row grand-total">
            <span>Grand Total:</span>
            <span>₹{parseFloat(invoice.total || 0).toFixed(2)}</span>
          </div>
          {hasPaymentTracking && (
            <div className="payment-summary-block">
              {payment && invoice.invoice_no && (
                <div className="row">
                  <span>Invoice Ref:</span>
                  <span>{invoice.invoice_no}</span>
                </div>
              )}
              {displayMethod && (
                <div className="row">
                  <span>Payment Method:</span>
                  <span>{displayMethod}</span>
                </div>
              )}
              {splitMap && Object.keys(splitMap).length > 0 && (
                <div className="row payment-split-note">
                  <span>Split Details:</span>
                  <span>
                    {Object.entries(splitMap)
                      .map(([k, v]) => `${k} ₹${formatMoney(v)}`)
                      .join(" • ")}
                  </span>
                </div>
              )}
              <div className="row">
                <span>{payment ? "Receipt Received:" : "Amount Received:"}</span>
                <span>₹{formatMoney(amountCollected)}</span>
              </div>
              {Number.parseFloat(changeAmount || 0) > 0 && (
                <div className="row">
                  <span>Change Given:</span>
                  <span>₹{formatMoney(changeAmount)}</span>
                </div>
              )}
              {payment && invoice.total_received !== undefined && (
                <div className="row">
                  <span>Total Received:</span>
                  <span>₹{formatMoney(invoice.total_received)}</span>
                </div>
              )}
              {Number.parseFloat(balanceDue || 0) > 0 && (
                <div className="row payment-balance-due">
                  <span>Balance Due:</span>
                  <span>₹{formatMoney(balanceDue)}</span>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="terms-section">
        <p>{settings?.invoice_footer_notes || "Thank you for your business!"}</p>
        <small>{settings?.invoice_terms || "Goods once sold cannot be taken back."}</small>
      </div>
    </div>
  );
});

export default InvoicePrint;
