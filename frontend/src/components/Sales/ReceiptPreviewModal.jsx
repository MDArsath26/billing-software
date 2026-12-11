import React, { useRef } from "react";
import { useReactToPrint } from "react-to-print";
import { Eye, PlusCircle, Printer } from "lucide-react";
import { Button, Modal, StatusBadge } from "../ui";
import InvoicePrint from "../../pages/Sales/InvoicePrint";
import "./ReceiptPreviewModal.css";

const PAYMENT_BADGE_VARIANTS = {
  PAID: "warning",
  PARTIAL: "info",
  UNPAID: "neutral",
  PARTIALLY_REFUNDED: "warning",
  REFUNDED: "danger",
};

const ReceiptPreviewModal = ({
  isOpen,
  onClose,
  invoice,
  payment = null,
  settings = null,
  mode = "initial",
  onNewSale,
  onViewInvoice,
}) => {
  const printRef = useRef(null);

  const receiptFormat = settings?.receipt_format || "A4";
  const isThermal =
    receiptFormat === "THERMAL_80MM" || receiptFormat === "THERMAL_58MM";

  const activeReceiptNo =
    payment?.receipt_no || invoice?.latest_receipt_no || invoice?.invoice_no || "";

  const handlePrint = useReactToPrint({
    contentRef: printRef,
    content: () => printRef.current,
    documentTitle: activeReceiptNo ? `Receipt_${activeReceiptNo}` : "Receipt",
  });

  if (!invoice) return null;

  const paymentStatus = invoice.payment_status;
  const badgeVariant = PAYMENT_BADGE_VARIANTS[paymentStatus] || "neutral";

  const modalTitle = activeReceiptNo
    ? `Receipt Preview • ${activeReceiptNo}`
    : "Receipt Preview";

  const footer = (
    <div className="kn-receipt-footer">
      {mode === "initial" ? (
        <>
          {onViewInvoice && (
            <Button variant="secondary" onClick={() => onViewInvoice(invoice)}>
              <Eye size={16} aria-hidden="true" />
              <span>View Invoice</span>
            </Button>
          )}
          <Button variant="primary" onClick={() => onNewSale?.()}>
            <PlusCircle size={16} aria-hidden="true" />
            <span>New Sale</span>
          </Button>
        </>
      ) : (
        <Button variant="secondary" onClick={() => onClose?.()}>
          Close
        </Button>
      )}
      <Button variant="gold" onClick={() => handlePrint()}>
        <Printer size={16} aria-hidden="true" />
        <span>Print Receipt</span>
      </Button>
    </div>
  );

  return (
    <Modal
      isOpen={isOpen}
      onClose={() => onClose?.()}
      title={modalTitle}
      size="lg"
      footer={footer}
    >
      <div className="kn-receipt-modal">
        <div className="kn-receipt-banner">
          <div className="kn-receipt-banner__meta">
            {invoice.invoice_no && (
              <div className="kn-receipt-banner__item">
                <span className="kn-receipt-banner__label">Invoice</span>
                <span className="kn-receipt-banner__value">{invoice.invoice_no}</span>
              </div>
            )}
            {activeReceiptNo && activeReceiptNo !== invoice.invoice_no && (
              <div className="kn-receipt-banner__item">
                <span className="kn-receipt-banner__label">Payment Receipt</span>
                <span className="kn-receipt-banner__value">{activeReceiptNo}</span>
              </div>
            )}
            <div className="kn-receipt-banner__item">
              <span className="kn-receipt-banner__label">Format</span>
              <span className="kn-receipt-banner__value">{receiptFormat}</span>
            </div>
          </div>
          {invoice.payment_tracking_initialized && paymentStatus && (
            <StatusBadge variant={badgeVariant}>
              {paymentStatus.replace(/_/g, " ")}
            </StatusBadge>
          )}
        </div>

        <div className="kn-receipt-stage" aria-label="Printable receipt preview">
          <div
            className={`kn-receipt-paper ${
              isThermal ? "kn-receipt-paper--thermal" : "kn-receipt-paper--a4"
            }`}
          >
            <InvoicePrint
              ref={printRef}
              invoice={invoice}
              payment={payment}
              settings={settings}
            />
          </div>
        </div>
      </div>
    </Modal>
  );
};

export default ReceiptPreviewModal;
