import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "../../..");
const require = createRequire(path.join(frontendRoot, "package.json"));

const esbuild = require("esbuild");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");

const uiIndexPath = path.join(frontendRoot, "src/components/ui/index.js");

// Helper to bundle a JSX component into a standalone ESM string with mocked CSS/UI toast
async function loadComponent(entryRelativePath) {
  const entryPath = path.join(frontendRoot, entryRelativePath);
  const res = await esbuild.build({
    entryPoints: [entryPath],
    bundle: true,
    write: false,
    format: "cjs",
    platform: "node",
    jsx: "automatic",
    external: ["react", "react-dom", "react-to-print", "lucide-react"],
    plugins: [
      {
        name: "mock-css-and-ui",
        setup(build) {
          build.onResolve({ filter: /\.css$/ }, (args) => ({
            path: args.path,
            namespace: "empty-css",
          }));
          build.onLoad({ filter: /.*/, namespace: "empty-css" }, () => ({
            contents: "",
            loader: "js",
          }));
          build.onResolve({ filter: /^react-to-print$/ }, () => ({
            path: "react-to-print",
            namespace: "mock-print",
          }));
          build.onLoad({ filter: /.*/, namespace: "mock-print" }, () => ({
            contents: `export const useReactToPrint = () => () => {};`,
            loader: "js",
          }));
          build.onResolve({ filter: /^\.\.\/ui$/ }, () => ({
            path: uiIndexPath,
            namespace: "mock-ui",
          }));
          build.onLoad({ filter: /.*/, namespace: "mock-ui" }, () => ({
            contents: `
              import React from "react";
              export const useToast = () => ({ success: () => {}, error: () => {}, info: () => {} });
              export const Button = ({ children, variant, size, loading, fullWidth, ...rest }) => {
                void variant; void size; void loading; void fullWidth;
                return React.createElement("button", rest, children);
              };
              export const StatusBadge = ({ children }) => React.createElement("span", { className: "kn-badge" }, children);
              export const EmptyState = ({ title, description }) => React.createElement("div", { className: "kn-empty" }, title, " ", description);
              export const Modal = ({ isOpen, title, children, footer }) =>
                isOpen ? React.createElement("div", { role: "dialog", "aria-modal": "true" }, React.createElement("h2", null, title), children, footer) : null;
            `,
            loader: "js",
          }));
        },
      },
    ],
  });

  const code = res.outputFiles[0].text;
  const mod = { exports: {} };
  const fn = new Function("require", "module", "exports", code);
  fn(require, mod, mod.exports);
  return mod.exports.default;
}

const sampleInvoice = {
  id: "inv-1",
  invoice_no: "INV-2026-0001",
  status: "COMPLETED",
  created_at: "2026-12-12T00:00:00Z",
  is_gst_enabled: false,
  customer_name: "Walk-in Customer",
  payment_method: "CASH",
  payment_tracking_initialized: true,
  payment_status: "PARTIAL",
  subtotal: "1000.00",
  tax_amount: "0.00",
  discount_amount: "0.00",
  total: "1000.00",
  total_received: "400.00",
  total_refunded: "0.00",
  total_balance_adjusted: "0.00",
  balance_due: "600.00",
  latest_receipt_no: "RCP-2026-0001",
  items: [{ name: "Cotton Shirt", unit_price: "500.00", qty: 2, line_total: "1000.00" }],
  payments: [
    {
      id: "pay-1",
      receipt_no: "RCP-2026-0001",
      payment_method: "CASH",
      amount_tendered: "500.00",
      applied_amount: "400.00",
      change_amount: "100.00",
      notes: "First part",
      created_at: "2026-12-12T00:01:00Z",
    },
  ],
};

test("ReceivePaymentModal renders initial and subsequent modes cleanly", async () => {
  const ReceivePaymentModal = await loadComponent("src/components/Sales/ReceivePaymentModal.jsx");

  const closedHtml = renderToStaticMarkup(
    React.createElement(ReceivePaymentModal, { isOpen: false, amountDue: "1000.00" })
  );
  assert.equal(closedHtml, "");

  const initialHtml = renderToStaticMarkup(
    React.createElement(ReceivePaymentModal, {
      isOpen: true,
      mode: "initial",
      amountDue: "1000.00",
    })
  );
  assert.match(initialHtml, /Invoice Total/);
  assert.match(initialHtml, /₹1000\.00/);
  assert.match(initialHtml, /Full Amount/);
  assert.match(initialHtml, /Unpaid \(₹0\)/);
  assert.match(initialHtml, /Cash/);
  assert.match(initialHtml, /UPI/);
  assert.match(initialHtml, /Card/);
  assert.match(initialHtml, /Split/);

  const subsequentHtml = renderToStaticMarkup(
    React.createElement(ReceivePaymentModal, {
      isOpen: true,
      mode: "subsequent",
      amountDue: "600.00",
      invoiceNo: "INV-2026-0001",
      invoiceStatus: "COMPLETED",
    })
  );
  assert.match(subsequentHtml, /Outstanding Balance Due/);
  assert.match(subsequentHtml, /INV-2026-0001/);
  assert.doesNotMatch(subsequentHtml, /Unpaid \(₹0\)/);
});

test("InvoicePrint preserves legacy output, distinguishes individual vs multi-payment receipts, and handles A4/80mm/58mm", async () => {
  const InvoicePrint = await loadComponent("src/pages/Sales/InvoicePrint.jsx");

  const legacyInvoice = {
    invoice_no: "INV-LEGACY-01",
    status: "COMPLETED",
    created_at: "2025-01-01T00:00:00Z",
    payment_tracking_initialized: false,
    payments: [],
    total: "500.00",
    subtotal: "500.00",
    items: [{ name: "Item A", unit_price: "500.00", qty: 1, line_total: "500.00" }],
  };
  const legacyHtml = renderToStaticMarkup(
    React.createElement(InvoicePrint, { invoice: legacyInvoice, settings: { receipt_format: "A4" } })
  );
  assert.doesNotMatch(legacyHtml, /Receipt No:/);
  assert.doesNotMatch(legacyHtml, /Amount Received:/);

  const multiPaymentInvoice = {
    ...sampleInvoice,
    payment_status: "PAID",
    total_received: "1000.00",
    balance_due: "0.00",
    latest_receipt_no: "RCP-2026-0003",
    payments: [
      { id: "p1", receipt_no: "RCP-2026-0001", payment_method: "CASH", amount_tendered: "400.00", change_amount: "0.00" },
      { id: "p2", receipt_no: "RCP-2026-0002", payment_method: "UPI", amount_tendered: "300.00", change_amount: "0.00" },
      { id: "p3", receipt_no: "RCP-2026-0003", payment_method: "CARD", amount_tendered: "300.00", change_amount: "0.00" },
    ],
  };

  // Cumulative overall invoice (payment = null) must show total_received ₹1000.00
  const cumulativeHtml = renderToStaticMarkup(
    React.createElement(InvoicePrint, { invoice: multiPaymentInvoice, settings: { receipt_format: "A4" } })
  );
  assert.match(cumulativeHtml, /Amount Received:/);
  assert.match(cumulativeHtml, /₹1000\.00/);

  // Explicit individual payment receipt (payment = p2) must show ₹300.00 + Total Received ₹1000.00 + Invoice Ref
  const p2Html = renderToStaticMarkup(
    React.createElement(InvoicePrint, {
      invoice: multiPaymentInvoice,
      payment: multiPaymentInvoice.payments[1],
      settings: { receipt_format: "THERMAL_58MM" },
    })
  );
  assert.match(p2Html, /RCP-2026-0002/);
  assert.match(p2Html, /Receipt Received:/);
  assert.match(p2Html, /₹300\.00/);
  assert.match(p2Html, /Total Received:/);
  assert.match(p2Html, /print-thermal/);
  assert.match(p2Html, /max-width:58mm/);

  const thermal80Html = renderToStaticMarkup(
    React.createElement(InvoicePrint, {
      invoice: multiPaymentInvoice,
      settings: { receipt_format: "THERMAL_80MM" },
    })
  );
  assert.match(thermal80Html, /max-width:80mm/);
});

test("ReceiptPreviewModal renders initial and detail modes without auto-printing", async () => {
  const ReceiptPreviewModal = await loadComponent("src/components/Sales/ReceiptPreviewModal.jsx");

  const initialPreview = renderToStaticMarkup(
    React.createElement(ReceiptPreviewModal, {
      isOpen: true,
      invoice: sampleInvoice,
      settings: { receipt_format: "A4" },
      mode: "initial",
      onNewSale: () => {},
      onViewInvoice: () => {},
    })
  );
  assert.match(initialPreview, /Receipt Preview • RCP-2026-0001/);
  assert.match(initialPreview, /New Sale/);
  assert.match(initialPreview, /View Invoice/);
  assert.match(initialPreview, /Print Receipt/);

  const detailPreview = renderToStaticMarkup(
    React.createElement(ReceiptPreviewModal, {
      isOpen: true,
      invoice: sampleInvoice,
      payment: sampleInvoice.payments[0],
      settings: { receipt_format: "THERMAL_80MM" },
      mode: "detail",
    })
  );
  assert.match(detailPreview, /Close/);
  assert.match(detailPreview, /Print Receipt/);
  assert.doesNotMatch(detailPreview, /New Sale/);
});

test("PaymentHistoryCard enforces RBAC, settled, cancelled, legacy, and return accounting display", async () => {
  const PaymentHistoryCard = await loadComponent("src/components/Sales/PaymentHistoryCard.jsx");

  // Eligible partial invoice with permission
  const eligibleHtml = renderToStaticMarkup(
    React.createElement(PaymentHistoryCard, {
      invoice: sampleInvoice,
      canCollectPayment: true,
    })
  );
  assert.match(eligibleHtml, /Receive Additional Payment/);
  assert.match(eligibleHtml, /RCP-2026-0001/);
  assert.match(eligibleHtml, /₹400\.00/);
  assert.match(eligibleHtml, /₹600\.00/);

  // Missing permission hides Receive Additional Payment
  const noPermHtml = renderToStaticMarkup(
    React.createElement(PaymentHistoryCard, {
      invoice: sampleInvoice,
      canCollectPayment: false,
    })
  );
  assert.doesNotMatch(noPermHtml, /Receive Additional Payment/);

  // Fully settled hides Receive Additional Payment
  const paidHtml = renderToStaticMarkup(
    React.createElement(PaymentHistoryCard, {
      invoice: { ...sampleInvoice, payment_status: "PAID", total_received: "1000.00", balance_due: "0.00" },
      canCollectPayment: true,
    })
  );
  assert.doesNotMatch(paidHtml, /Receive Additional Payment/);

  // Cancelled hides button and shows notice
  const cancelledHtml = renderToStaticMarkup(
    React.createElement(PaymentHistoryCard, {
      invoice: { ...sampleInvoice, status: "CANCELLED" },
      canCollectPayment: true,
    })
  );
  assert.doesNotMatch(cancelledHtml, /Receive Additional Payment/);
  assert.match(cancelledHtml, /cancelled/i);

  // Return & refund fields separated
  const returnedHtml = renderToStaticMarkup(
    React.createElement(PaymentHistoryCard, {
      invoice: {
        ...sampleInvoice,
        payment_status: "PARTIALLY_REFUNDED",
        total_refunded: "150.00",
        total_balance_adjusted: "100.00",
      },
      canCollectPayment: false,
    })
  );
  assert.match(returnedHtml, /Total Refunded/);
  assert.match(returnedHtml, /₹150\.00/);
  assert.match(returnedHtml, /Return Balance Adj\./);
  assert.match(returnedHtml, /₹100\.00/);

  // Legacy invoice notice
  const legacyHtml = renderToStaticMarkup(
    React.createElement(PaymentHistoryCard, {
      invoice: { ...sampleInvoice, payment_tracking_initialized: false, payments: [] },
      canCollectPayment: true,
    })
  );
  assert.match(legacyHtml, /LEGACY INVOICE/);
  assert.doesNotMatch(legacyHtml, /Receive Additional Payment/);
});
