import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Ban, Banknote, Layers, Printer, RotateCcw, Save, Search, Trash2, X } from "lucide-react";
import { useReactToPrint } from "react-to-print";
import QuantityStepper from "../../components/QuantityStepper/QuantityStepper";
import PaymentHistoryCard from "../../components/Sales/PaymentHistoryCard";
import ReceivePaymentModal from "../../components/Sales/ReceivePaymentModal";
import ReceiptPreviewModal from "../../components/Sales/ReceiptPreviewModal";
import {
  extractApiErrorMessage,
  parseCurrencyToPaise,
} from "../../components/Sales/paymentUtils";
import { StatusBadge, useToast } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";
import api, { collectInvoicePayment, getInvoicePayments } from "../../services/api";
import InvoicePrint from "./InvoicePrint";
import "./Sales.css";

const InvoiceForm = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const { hasPermission } = useAuth();
  const isEditMode = Boolean(id);
  const canCreate = hasPermission("invoices.create");
  const canReturn = hasPermission("invoices.return");

  const componentRef = useRef(null);
  const isMountedRef = useRef(true);
  const activeInvoiceIdRef = useRef(id);
  const idempotencyKeyRef = useRef(
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `inv-${Date.now()}-${Math.random().toString(36).slice(2)}`
  );

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    activeInvoiceIdRef.current = id;
  }, [id]);

  const handlePrint = useReactToPrint({
    contentRef: componentRef,
    content: () => componentRef.current,
    documentTitle: `Invoice-${id}`,
  });

  const [formData, setFormData] = useState({
    customer_id: null,
    customer_name: "",
    customer_phone: "",
    customer_address: "",
    payment_method: "CASH",
    is_gst_enabled: false,
    tax_inclusive: false,
    gst_type: "INTRA_STATE",
    items: [],
    subtotal: 0,
    tax_amount: 0,
    cgst_amount: 0,
    sgst_amount: 0,
    igst_amount: 0,
    discount_amount: 0,
    total: 0,
    invoice_no: "",
    status: "COMPLETED",
    returns: [],
    created_at: new Date().toISOString(),
  });

  const [searchTerm, setSearchTerm] = useState("");
  const [products, setProducts] = useState([]);
  const [searchResults, setSearchResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [storeSettings, setStoreSettings] = useState(null);
  const [customers, setCustomers] = useState([]);
  const [customerSearchTerm, setCustomerSearchTerm] = useState("");
  const [customerSearchResults, setCustomerSearchResults] = useState([]);
  const [showCustomerDropdown, setShowCustomerDropdown] = useState(false);

  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState(null);

  // Clothing Variant Picker Modal
  const [variantPickerProduct, setVariantPickerProduct] = useState(null);

  // Initial Checkout Payment & Receipt Preview Modals
  const [paymentModalOpen, setPaymentModalOpen] = useState(false);
  const [receiptPreviewOpen, setReceiptPreviewOpen] = useState(false);
  const [createdInvoice, setCreatedInvoice] = useState(null);

  // Invoice Detail Subsequent Payment & Per-Payment Receipt Preview Modals
  const [detailPaymentModalOpen, setDetailPaymentModalOpen] = useState(false);
  const [detailReceiptModalOpen, setDetailReceiptModalOpen] = useState(false);
  const [selectedReceiptPayment, setSelectedReceiptPayment] = useState(null);

  // Return & Cancel Modals (View Mode)
  const [returnModalOpen, setReturnModalOpen] = useState(false);
  const [returnReason, setReturnReason] = useState("");
  const [returnMethod, setReturnMethod] = useState("CASH");
  const [returnLines, setReturnLines] = useState([]);
  const [cancelModalOpen, setCancelModalOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelRestock, setCancelRestock] = useState(true);

  const calculateTotals = useCallback(
    (currentItems, discount = 0, gstEnabled = false, taxInclusive = false) => {
      let subtotal = 0;
      let taxAmount = 0;

      const calculatedItems = currentItems.map((item) => {
        const qty = parseFloat(item.qty) || 0;
        const price = parseFloat(item.unit_price) || 0;
        const gst = gstEnabled ? parseFloat(item.gst_rate) || 0 : 0;

        let lineSubtotal = qty * price;
        let lineTax = 0;
        let lineTotal = lineSubtotal;

        if (gstEnabled && gst > 0) {
          if (taxInclusive) {
            lineTotal = qty * price;
            lineSubtotal = lineTotal / (1 + gst / 100);
            lineTax = lineTotal - lineSubtotal;
          } else {
            lineSubtotal = qty * price;
            lineTax = (lineSubtotal * gst) / 100;
            lineTotal = lineSubtotal + lineTax;
          }
        }

        subtotal += lineSubtotal;
        taxAmount += lineTax;

        return {
          ...item,
          line_subtotal: lineSubtotal,
          line_tax: lineTax,
          line_total: lineTotal,
        };
      });

      const total = Math.max(0, subtotal + taxAmount - (parseFloat(discount) || 0));
      return {
        items: calculatedItems,
        subtotal,
        tax_amount: taxAmount,
        total,
      };
    },
    []
  );

  const fetchInvoiceDetail = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const response = await api.get(`/api/invoices/${id}/`);
      const data = response.data;
      setFormData({
        ...data,
        customer_name: data.customer_name || "",
        customer_phone: data.customer_phone || "",
        customer_address: data.customer_address || "",
        subtotal: parseFloat(data.subtotal || 0),
        tax_amount: parseFloat(data.tax_amount || 0),
        cgst_amount: parseFloat(data.cgst_amount || 0),
        sgst_amount: parseFloat(data.sgst_amount || 0),
        igst_amount: parseFloat(data.igst_amount || 0),
        discount_amount: parseFloat(data.discount_amount || 0),
        total: parseFloat(data.total || 0),
        items: (data.items || []).map((it) => ({
          ...it,
          unit_price: parseFloat(it.unit_price || 0),
          gst_rate: parseFloat(it.gst_rate || 0),
          line_total: parseFloat(it.line_total || 0),
        })),
      });
    } catch {
      setError("Failed to fetch invoice details.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    api
      .get("/api/auth/settings/")
      .then((res) => {
        setStoreSettings(res.data);
        if (!isEditMode) {
          setFormData((prev) => ({
            ...prev,
            is_gst_enabled: Boolean(res.data?.gst_enabled),
            tax_inclusive: Boolean(res.data?.tax_inclusive),
            gst_type: res.data?.gst_type || "INTRA_STATE",
          }));
        }
      })
      .catch(() => {});

    if (!isEditMode) {
      api.get("/api/customers/").then((res) => setCustomers(res.data)).catch(() => {});
      api.get("/api/products/categories/").then((res) => setCategories(res.data)).catch(() => {});
      api.get("/api/products/").then((res) => setProducts(res.data)).catch(() => {});
    }
  }, [isEditMode]);

  useEffect(() => {
    if (isEditMode) return;
    const preselected = location.state?.customer;
    if (!preselected) return;
    setFormData((prev) => {
      if (prev.customer_id || prev.customer_name) return prev;
      return {
        ...prev,
        customer_id: preselected.id || null,
        customer_name: preselected.name || "",
        customer_phone: preselected.phone || "",
        customer_address: preselected.address || "",
      };
    });
  }, [isEditMode, location.state]);

  useEffect(() => {
    if (isEditMode) fetchInvoiceDetail();
  }, [isEditMode, fetchInvoiceDetail]);

  useEffect(() => {
    let results = products;
    if (selectedCategory) {
      results = results.filter((p) => p.category_id === selectedCategory);
    }
    if (searchTerm.length > 0) {
      const q = searchTerm.toLowerCase();
      results = results.filter(
        (p) =>
          p.name.toLowerCase().includes(q) ||
          (p.sku && p.sku.toLowerCase().includes(q)) ||
          (p.barcode && p.barcode.toLowerCase().includes(q)) ||
          (p.variants || []).some(
            (v) =>
              (v.sku && v.sku.toLowerCase().includes(q)) ||
              (v.barcode && v.barcode.toLowerCase().includes(q))
          )
      );
    } else if (!selectedCategory) {
      results = results.slice(0, 6);
    }
    setSearchResults(results);
  }, [searchTerm, products, selectedCategory]);

  const getAvailableStock = useCallback(
    (productId, variantId = null) => {
      const prod = products.find((p) => p.id === productId);
      if (!prod) return null;
      if (variantId) {
        const variant = (prod.variants || []).find((v) => v.id === variantId);
        return variant ? Math.max(0, Number(variant.stock_qty || 0)) : 0;
      }
      return Math.max(0, Number(prod.stock_qty || 0));
    },
    [products]
  );

  const setProductCartQuantity = (product, variant, targetQty) => {
    const unitPrice = parseFloat(variant ? variant.selling_price : product.selling_price);
    const sku = variant ? variant.sku : product.sku;
    const variantLabel = variant ? [variant.size, variant.colour].filter(Boolean).join(" / ") : "";
    const variantId = variant ? variant.id : null;
    const availableStock = Math.max(
      0,
      Number(variant ? variant.stock_qty : product.stock_qty) || 0
    );

    const clampedQty = Math.max(0, Math.min(availableStock, Math.trunc(Number(targetQty) || 0)));
    if (Number(targetQty) > availableStock) {
      setError(`Only ${availableStock} unit(s) of ${product.name} available in stock.`);
    } else {
      setError("");
    }

    const existingIdx = formData.items.findIndex(
      (item) => item.product_id === product.id && (item.variant_id || null) === variantId
    );
    let newItems = [...formData.items];

    if (clampedQty <= 0) {
      if (existingIdx >= 0) {
        newItems = newItems.filter((_, i) => i !== existingIdx);
      }
    } else if (existingIdx >= 0) {
      newItems[existingIdx] = { ...newItems[existingIdx], qty: clampedQty };
    } else {
      newItems.push({
        product_id: product.id,
        variant_id: variantId,
        variant_label: variantLabel,
        name: product.name,
        sku,
        qty: clampedQty,
        unit_price: unitPrice,
        gst_rate: parseFloat(product.gst_rate) || 0,
      });
    }

    const calculated = calculateTotals(
      newItems,
      formData.discount_amount,
      formData.is_gst_enabled,
      formData.tax_inclusive
    );
    setFormData((prev) => ({ ...prev, ...calculated }));
  };

  const addResolvedItemToCart = (product, variant = null) => {
    const variantId = variant ? variant.id : null;
    const availableStock = Math.max(
      0,
      Number(variant ? variant.stock_qty : product.stock_qty) || 0
    );
    if (availableStock <= 0) {
      setError(`${product.name} is currently out of stock.`);
      return;
    }

    const existing = formData.items.find(
      (item) => item.product_id === product.id && (item.variant_id || null) === variantId
    );
    const currentQty = existing ? Number(existing.qty) : 0;
    if (currentQty >= availableStock) {
      setError(`Only ${availableStock} unit(s) of ${product.name} available in stock.`);
      return;
    }

    setProductCartQuantity(product, variant, currentQty + 1);
    setSearchTerm("");
    setVariantPickerProduct(null);
  };

  const handleSelectProduct = (product) => {
    if (product.has_variants && product.variants?.length > 0) {
      setVariantPickerProduct(product);
    } else {
      addResolvedItemToCart(product, null);
    }
  };

  const handleBarcodeKeyDown = (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const q = searchTerm.trim().toLowerCase();
    if (!q) return;

    // Exact match on variant barcode/SKU or product barcode/SKU
    for (const p of products) {
      if (p.variants?.length) {
        const matchedVar = p.variants.find(
          (v) => v.sku.toLowerCase() === q || (v.barcode && v.barcode.toLowerCase() === q)
        );
        if (matchedVar) {
          addResolvedItemToCart(p, matchedVar);
          return;
        }
      }
      if (p.sku.toLowerCase() === q || (p.barcode && p.barcode.toLowerCase() === q)) {
        handleSelectProduct(p);
        return;
      }
    }
  };

  const removeItem = (index) => {
    const newItems = formData.items.filter((_, i) => i !== index);
    const calculated = calculateTotals(
      newItems,
      formData.discount_amount,
      formData.is_gst_enabled,
      formData.tax_inclusive
    );
    setFormData((prev) => ({ ...prev, ...calculated }));
  };

  const updateItemQty = (index, value) => {
    const target = formData.items[index];
    if (!target) return;
    const parsed = parseInt(value, 10);
    if (!Number.isFinite(parsed) || parsed <= 0) {
      removeItem(index);
      return;
    }
    const availableStock = getAvailableStock(target.product_id, target.variant_id || null);
    let nextQty = parsed;
    if (availableStock !== null && nextQty > availableStock) {
      nextQty = availableStock;
      setError(`Only ${availableStock} unit(s) of ${target.name} available in stock.`);
    } else {
      setError("");
    }
    if (nextQty <= 0) {
      removeItem(index);
      return;
    }
    const newItems = formData.items.map((it, i) =>
      i === index ? { ...it, qty: nextQty } : it
    );
    const calculated = calculateTotals(
      newItems,
      formData.discount_amount,
      formData.is_gst_enabled,
      formData.tax_inclusive
    );
    setFormData((prev) => ({ ...prev, ...calculated }));
  };

  const handleDiscountChange = (e) => {
    const discount = Math.max(0, parseFloat(e.target.value) || 0);
    const calculated = calculateTotals(
      formData.items,
      discount,
      formData.is_gst_enabled,
      formData.tax_inclusive
    );
    setFormData((prev) => ({ ...prev, discount_amount: discount, ...calculated }));
  };

  useEffect(() => {
    if (!customerSearchTerm) {
      setCustomerSearchResults([]);
      setShowCustomerDropdown(false);
    } else {
      const q = customerSearchTerm.toLowerCase();
      setCustomerSearchResults(
        customers.filter(
          (c) => c.name.toLowerCase().includes(q) || c.phone.includes(customerSearchTerm)
        )
      );
      setShowCustomerDropdown(true);
    }
  }, [customerSearchTerm, customers]);

  const selectCustomer = (customer) => {
    setFormData((prev) => ({
      ...prev,
      customer_id: customer.id,
      customer_name: customer.name,
      customer_phone: customer.phone,
      customer_address: customer.address || "",
    }));
    setCustomerSearchTerm("");
    setShowCustomerDropdown(false);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    setError("");
    if (formData.items.length === 0) {
      setError("Please add at least one item to create a bill.");
      return;
    }
    setPaymentModalOpen(true);
  };

  const resetPosForNewSale = useCallback(() => {
    setReceiptPreviewOpen(false);
    setCreatedInvoice(null);
    setPaymentModalOpen(false);
    setError("");
    setSearchTerm("");
    setCustomerSearchTerm("");
    setShowCustomerDropdown(false);
    idempotencyKeyRef.current =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `inv-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    setFormData({
      customer_id: null,
      customer_name: "",
      customer_phone: "",
      customer_address: "",
      payment_method: "CASH",
      is_gst_enabled: Boolean(storeSettings?.gst_enabled),
      tax_inclusive: Boolean(storeSettings?.tax_inclusive),
      gst_type: storeSettings?.gst_type || "INTRA_STATE",
      items: [],
      subtotal: 0,
      tax_amount: 0,
      cgst_amount: 0,
      sgst_amount: 0,
      igst_amount: 0,
      discount_amount: 0,
      total: 0,
      invoice_no: "",
      status: "COMPLETED",
      returns: [],
      created_at: new Date().toISOString(),
    });
  }, [storeSettings]);

  const handleConfirmInitialPayment = async ({
    amount_received,
    payment_method,
    split_payments,
    notes,
    idempotencyKey,
  }) => {
    setError("");
    setLoading(true);
    try {
      const payload = {
        is_gst_enabled: formData.is_gst_enabled,
        tax_inclusive: formData.tax_inclusive,
        gst_type: formData.gst_type,
        customer_id: formData.customer_id,
        customer_name: formData.customer_name,
        customer_phone: formData.customer_phone,
        customer_address: formData.customer_address,
        payment_method,
        ...(payment_method === "SPLIT" && split_payments ? { split_payments } : {}),
        amount_received,
        ...(notes ? { payment_notes: notes } : {}),
        discount_amount: formData.discount_amount,
        items: formData.items.map((it) => ({
          product_id: it.product_id,
          variant_id: it.variant_id || null,
          qty: Number(it.qty),
        })),
      };
      const res = await api.post("/api/invoices/", payload, {
        headers: { "Idempotency-Key": idempotencyKey || idempotencyKeyRef.current },
      });
      setCreatedInvoice(res.data);
      setPaymentModalOpen(false);
      setReceiptPreviewOpen(true);
      toast?.success?.(`Invoice ${res.data.invoice_no} created`);
      api.get("/api/products/").then((pRes) => setProducts(pRes.data)).catch(() => {});
    } catch (err) {
      setError(extractApiErrorMessage(err, "Failed to create invoice."));
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const openReturnModal = () => {
    const lines = formData.items
      .map((it) => ({
        product_id: it.product_id,
        variant_id: it.variant_id || null,
        name: it.name,
        sku: it.sku,
        max_qty: Math.max(0, Number(it.qty) - Number(it.returned_qty || 0)),
        qty: 0,
        restock: true,
      }))
      .filter((l) => l.max_qty > 0);
    setReturnLines(lines);
    setReturnReason("");
    setReturnModalOpen(true);
  };

  const handleProcessReturn = async (e) => {
    e.preventDefault();
    const selected = returnLines
      .filter((l) => Number(l.qty) > 0)
      .map((l) => ({
        product_id: l.product_id,
        variant_id: l.variant_id,
        qty: Number(l.qty),
        restock: l.restock,
      }));
    if (selected.length === 0) {
      setError("Enter a return quantity for at least one item.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      await api.post(`/api/invoices/${id}/returns/`, {
        reason: returnReason.trim(),
        refund_method: returnMethod,
        items: selected,
      });
      setReturnModalOpen(false);
      await fetchInvoiceDetail();
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to process return.");
    } finally {
      setLoading(false);
    }
  };

  const handleCancelInvoice = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await api.post(`/api/invoices/${id}/cancel/`, {
        reason: cancelReason.trim(),
        restock: cancelRestock,
      });
      setCancelModalOpen(false);
      await fetchInvoiceDetail();
    } catch (err) {
      setError(err?.response?.data?.detail || "Failed to cancel invoice.");
    } finally {
      setLoading(false);
    }
  };

  const handleCollectSubsequentPayment = async ({
    amount_received,
    payment_method,
    split_payments,
    notes,
    idempotencyKey,
  }) => {
    setError("");
    setLoading(true);
    try {
      const payload = {
        amount_received,
        payment_method,
        ...(payment_method === "SPLIT" && split_payments ? { split_payments } : {}),
        ...(notes ? { notes } : {}),
      };
      const res = await collectInvoicePayment(id, payload, {
        headers: { "Idempotency-Key": idempotencyKey },
      });
      const updatedInv = res.data?.invoice;
      const newPayment = res.data?.payment || null;

      if (updatedInv) {
        setFormData((prev) => ({
          ...prev,
          ...updatedInv,
          customer_name: updatedInv.customer_name || "",
          customer_phone: updatedInv.customer_phone || "",
          customer_address: updatedInv.customer_address || "",
          subtotal: parseFloat(updatedInv.subtotal || 0),
          tax_amount: parseFloat(updatedInv.tax_amount || 0),
          cgst_amount: parseFloat(updatedInv.cgst_amount || 0),
          sgst_amount: parseFloat(updatedInv.sgst_amount || 0),
          igst_amount: parseFloat(updatedInv.igst_amount || 0),
          discount_amount: parseFloat(updatedInv.discount_amount || 0),
          total: parseFloat(updatedInv.total || 0),
          items: (updatedInv.items || []).map((it) => ({
            ...it,
            unit_price: parseFloat(it.unit_price || 0),
            gst_rate: parseFloat(it.gst_rate || 0),
            line_total: parseFloat(it.line_total || 0),
          })),
          returns: prev.returns || [],
        }));
      }

      setDetailPaymentModalOpen(false);
      setSelectedReceiptPayment(newPayment);
      setDetailReceiptModalOpen(Boolean(newPayment));
      toast?.success?.(
        newPayment?.receipt_no
          ? `Payment ${newPayment.receipt_no} recorded`
          : "Payment recorded"
      );

      const requestInvoiceId = id;
      getInvoicePayments(id)
        .then((pRes) => {
          if (!isMountedRef.current || activeInvoiceIdRef.current !== requestInvoiceId) {
            return;
          }
          if (pRes?.data) {
            setFormData((prev) => ({
              ...prev,
              payment_status: pRes.data.payment_status ?? prev.payment_status,
              total_received: pRes.data.total_received ?? prev.total_received,
              gross_received: pRes.data.gross_received ?? prev.gross_received,
              total_refunded: pRes.data.total_refunded ?? prev.total_refunded,
              total_balance_adjusted:
                pRes.data.total_balance_adjusted ?? prev.total_balance_adjusted,
              total_returned_value:
                pRes.data.total_returned_value ?? prev.total_returned_value,
              net_collected: pRes.data.net_collected ?? prev.net_collected,
              net_bill_payable: pRes.data.net_bill_payable ?? prev.net_bill_payable,
              balance_due: pRes.data.balance_due ?? prev.balance_due,
              refundable_balance:
                pRes.data.refundable_balance ?? prev.refundable_balance,
              payments: Array.isArray(pRes.data.payments)
                ? pRes.data.payments
                : prev.payments,
            }));
          }
        })
        .catch(() => {});
    } catch (err) {
      setError(extractApiErrorMessage(err, "Failed to record payment."));
      throw err;
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={`page-container ${!isEditMode ? "kn-pos-page" : ""}`}>
      <div className="page-header flex-wrap gap-3">
        <div className="flex-row gap-3">
          <Link to="/sales" className="btn btn-secondary">
            <ArrowLeft size={18} />
            <span>Back</span>
          </Link>
          <div>
            <h1>
              {isEditMode
                ? `Invoice ${formData.invoice_no || ""}`
                : "POS Counter Checkout"}
            </h1>
            {isEditMode && (
              <div className="flex flex-wrap items-center gap-2 mt-1">
                <span
                  className={`kn-pill ${
                    formData.status === "CANCELLED"
                      ? "kn-pill--danger"
                      : formData.status?.includes("RETURN")
                      ? "kn-pill--warning"
                      : "kn-pill--neutral"
                  }`}
                >
                  {formData.status}
                </span>
                {formData.payment_tracking_initialized && formData.payment_status && (
                  <StatusBadge
                    variant={
                      formData.payment_status === "PAID" ||
                      formData.payment_status === "PARTIALLY_REFUNDED"
                        ? "warning"
                        : formData.payment_status === "PARTIAL"
                        ? "info"
                        : formData.payment_status === "REFUNDED"
                        ? "danger"
                        : "neutral"
                    }
                  >
                    {`PAYMENT: ${formData.payment_status.replace(/_/g, " ")}`}
                  </StatusBadge>
                )}
              </div>
            )}
          </div>
        </div>

        {isEditMode && (
          <div className="flex flex-wrap gap-2">
            {canCreate &&
              formData.payment_tracking_initialized &&
              formData.status !== "CANCELLED" &&
              (parseCurrencyToPaise(formData.balance_due) || 0) > 0 && (
                <button
                  type="button"
                  onClick={() => setDetailPaymentModalOpen(true)}
                  className="btn btn-gold"
                >
                  <Banknote size={17} />
                  <span>Receive Additional Payment</span>
                </button>
              )}
            <button type="button" onClick={handlePrint} className="btn btn-primary">
              <Printer size={17} />
              <span>Print Receipt</span>
            </button>
            {canReturn &&
              formData.status !== "CANCELLED" &&
              formData.status !== "RETURNED" && (
                <>
                  <button
                    type="button"
                    onClick={openReturnModal}
                    className="btn btn-secondary"
                  >
                    <RotateCcw size={16} />
                    <span>Process Return</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCancelReason("");
                      setCancelModalOpen(true);
                    }}
                    className="btn btn-danger"
                  >
                    <Ban size={16} />
                    <span>Cancel Invoice</span>
                  </button>
                </>
              )}
          </div>
        )}
      </div>

      {error && <div className="kn-alert kn-alert--error">{error}</div>}

      <form id="kn-pos-checkout-form" onSubmit={handleSubmit} className="invoice-grid">
        <div className="card p-6">
          {isEditMode && (
        <>
          <PaymentHistoryCard
            invoice={formData}
            canCollectPayment={canCreate}
            onReceivePayment={() => setDetailPaymentModalOpen(true)}
            onViewReceipt={(pay) => {
              setSelectedReceiptPayment(pay);
              setDetailReceiptModalOpen(true);
            }}
          />
          <ReceivePaymentModal
            isOpen={detailPaymentModalOpen}
            onClose={() => setDetailPaymentModalOpen(false)}
            mode="subsequent"
            amountDue={formData.balance_due || "0.00"}
            invoiceNo={formData.invoice_no}
            invoiceStatus={formData.status}
            submitting={loading}
            onConfirm={handleCollectSubsequentPayment}
          />
          <ReceiptPreviewModal
            isOpen={detailReceiptModalOpen}
            onClose={() => {
              setDetailReceiptModalOpen(false);
              setSelectedReceiptPayment(null);
            }}
            invoice={formData}
            payment={selectedReceiptPayment}
            settings={storeSettings}
            mode="detail"
          />
        </>
      )}

      {!isEditMode && (
            <div className="form-group mb-4 search-input-wrapper">
              <div className="category-filters mb-3">
                <div className="flex gap-2 overflow-x-auto pb-2">
                  <button
                    type="button"
                    className={`btn btn-sm ${
                      !selectedCategory ? "btn-primary" : "btn-secondary"
                    }`}
                    onClick={() => setSelectedCategory(null)}
                  >
                    All Items
                  </button>
                  {categories.map((cat) => (
                    <button
                      key={cat.id}
                      type="button"
                      className={`btn btn-sm ${
                        selectedCategory === cat.id ? "btn-primary" : "btn-secondary"
                      }`}
                      onClick={() => setSelectedCategory(cat.id)}
                    >
                      {cat.name}
                    </button>
                  ))}
                </div>
              </div>

              <label>Scan Barcode or Search Product / SKU</label>
              <div className="kn-input-wrap">
                <Search className="kn-input-icon" size={18} />
                <input
                  type="text"
                  placeholder="Scan barcode or type name / SKU (press Enter to add)..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  onKeyDown={handleBarcodeKeyDown}
                />
              </div>

              {products.length === 0 && (
                <div className="text-sm text-gray-500 mt-2">
                  No products found.{" "}
                  <Link to="/products/new" className="text-blue-600 font-semibold">
                    Add a product
                  </Link>{" "}
                  first.
                </div>
              )}

              {searchResults.length > 0 && (
                <div className="product-search-dropdown">
                  {searchResults.map((product) => {
                    const isVariantProduct =
                      product.has_variants && product.variants?.length > 0;
                    const cartMatch = !isVariantProduct
                      ? formData.items.find(
                          (it) => it.product_id === product.id && !it.variant_id
                        )
                      : null;
                    const inCartQty = cartMatch ? Number(cartMatch.qty) : 0;

                    return (
                      <div
                        key={product.id}
                        className="dropdown-item flex justify-between items-center gap-3"
                        onClick={() => handleSelectProduct(product)}
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          {product.image_url && (
                            <img
                              src={product.image_url}
                              alt={product.name}
                              className="kn-pos-item-thumb"
                            />
                          )}
                          <div className="min-w-0">
                            <div className="font-semibold">
                              {product.name}{" "}
                              {isVariantProduct && (
                                <span className="kn-pill kn-pill--info">
                                  <Layers size={11} /> {product.variants.length} sizes
                                </span>
                              )}
                            </div>
                            <div className="text-xs text-gray-500">
                              {product.category_name ? `${product.category_name} · ` : ""}
                              Stock: {product.stock_qty}
                            </div>
                          </div>
                        </div>

                        <div
                          className="flex items-center gap-3 shrink-0"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <div className="font-bold tabular-nums">₹{product.selling_price}</div>
                          {!isVariantProduct && (
                            <QuantityStepper
                              size="sm"
                              min={0}
                              max={Math.max(0, Number(product.stock_qty) || 0)}
                              value={inCartQty}
                              label={`Cart quantity for ${product.name}`}
                              onChange={(nextQty) =>
                                setProductCartQuantity(product, null, nextQty)
                              }
                              onLimitReached={(limit) =>
                                setError(
                                  `Only ${limit} unit(s) of ${product.name} available in stock.`
                                )
                              }
                            />
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          <div className="table-responsive">
            <table className="invoice-items-table">
              <thead>
                <tr>
                  <th>Product / Variant</th>
                  <th style={{ width: "95px" }}>Price</th>
                  <th style={{ width: "140px" }}>Qty</th>
                  {formData.is_gst_enabled && <th style={{ width: "75px" }}>GST %</th>}
                  <th style={{ width: "105px" }}>Total</th>
                  {!isEditMode && <th style={{ width: "44px" }}></th>}
                </tr>
              </thead>
              <tbody>
                {formData.items.map((item, index) => {
                  const availableStock = getAvailableStock(
                    item.product_id,
                    item.variant_id || null
                  );
                  return (
                    <tr key={`${item.product_id}-${item.variant_id || index}`}>
                      <td>
                        <div className="font-semibold">{item.name}</div>
                        {item.variant_label && (
                          <div className="text-xs text-blue-600 font-medium">
                            {item.variant_label}
                          </div>
                        )}
                        <small className="text-gray-500">
                          SKU: {item.sku}
                          {Number(item.returned_qty || 0) > 0 &&
                            ` · Returned: ${item.returned_qty}`}
                        </small>
                      </td>
                      <td className="tabular-nums">₹{Number(item.unit_price).toFixed(2)}</td>
                      <td>
                        {isEditMode ? (
                          <span className="tabular-nums font-semibold">{item.qty}</span>
                        ) : (
                          <QuantityStepper
                            size="sm"
                            min={0}
                            max={availableStock}
                            value={item.qty}
                            label={`Cart quantity for ${item.name}`}
                            onChange={(nextQty) =>
                              nextQty <= 0 ? removeItem(index) : updateItemQty(index, nextQty)
                            }
                            onLimitReached={(limit) =>
                              setError(
                                `Only ${limit} unit(s) of ${item.name} available in stock.`
                              )
                            }
                          />
                        )}
                      </td>
                    {formData.is_gst_enabled && (
                      <td className="tabular-nums">{item.gst_rate}%</td>
                    )}
                    <td className="font-semibold tabular-nums">
                      ₹{Number(item.line_total || 0).toFixed(2)}
                    </td>
                      {isEditMode && (
        <>
          <PaymentHistoryCard
            invoice={formData}
            canCollectPayment={canCreate}
            onReceivePayment={() => setDetailPaymentModalOpen(true)}
            onViewReceipt={(pay) => {
              setSelectedReceiptPayment(pay);
              setDetailReceiptModalOpen(true);
            }}
          />
          <ReceivePaymentModal
            isOpen={detailPaymentModalOpen}
            onClose={() => setDetailPaymentModalOpen(false)}
            mode="subsequent"
            amountDue={formData.balance_due || "0.00"}
            invoiceNo={formData.invoice_no}
            invoiceStatus={formData.status}
            submitting={loading}
            onConfirm={handleCollectSubsequentPayment}
          />
          <ReceiptPreviewModal
            isOpen={detailReceiptModalOpen}
            onClose={() => {
              setDetailReceiptModalOpen(false);
              setSelectedReceiptPayment(null);
            }}
            invoice={formData}
            payment={selectedReceiptPayment}
            settings={storeSettings}
            mode="detail"
          />
        </>
      )}

      {!isEditMode && (
                        <td>
                          <button
                            type="button"
                            onClick={() => removeItem(index)}
                            className="btn-icon btn-icon-danger"
                          >
                            <Trash2 size={16} />
                          </button>
                        </td>
                      )}
                    </tr>
                  );
                })}
                {formData.items.length === 0 && (
                  <tr>
                    <td
                      colSpan={formData.is_gst_enabled ? 6 : 5}
                      className="text-center py-4 text-gray-500"
                    >
                      Scan or select products to build the bill
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {isEditMode && formData.returns?.length > 0 && (
            <div className="mt-6 pt-4 border-t">
              <h3 className="text-sm font-bold mb-2">Credit Notes &amp; Returns</h3>
              {formData.returns.map((ret) => (
                <div key={ret.id} className="p-3 rounded border bg-gray-50 mb-2 text-sm">
                  <div className="flex justify-between font-semibold">
                    <span>
                      {ret.return_no} ({ret.return_type})
                    </span>
                    <span className="text-red-500 tabular-nums">-₹{ret.total_refund}</span>
                  </div>
                  <div className="text-xs text-gray-600 mt-1">Reason: {ret.reason}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-col gap-4">
          <div className="card p-6">
            <h3 className="text-lg font-semibold mb-4">Customer &amp; Payment</h3>
            <div className="form-group mb-3 relative">
              <label>Customer Name</label>
              <input
                type="text"
                value={formData.customer_name}
                readOnly={isEditMode}
                onChange={(e) => {
                  setFormData({ ...formData, customer_name: e.target.value, customer_id: null });
                  setCustomerSearchTerm(e.target.value);
                }}
                placeholder="Walk-in Customer"
                autoComplete="off"
              />
              {!isEditMode && showCustomerDropdown && customerSearchResults.length > 0 && (
                <div className="absolute z-10 w-full bg-white border rounded shadow-lg max-h-48 overflow-y-auto mt-1">
                  {customerSearchResults.map((customer) => (
                    <div
                      key={customer.id}
                      className="p-2 border-b cursor-pointer"
                      onClick={() => selectCustomer(customer)}
                    >
                      <div className="font-bold text-sm">{customer.name}</div>
                      <div className="text-xs text-gray-500">{customer.phone}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="form-group mb-3">
              <label>Phone</label>
              <input
                type="text"
                value={formData.customer_phone}
                readOnly={isEditMode}
                onChange={(e) => setFormData({ ...formData, customer_phone: e.target.value })}
              />
            </div>
            <div className="form-group mb-3">
              <label>Address</label>
              <textarea
                rows="2"
                value={formData.customer_address}
                readOnly={isEditMode}
                onChange={(e) => setFormData({ ...formData, customer_address: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label>Payment Method</label>
              <select
                value={formData.payment_method}
                disabled={isEditMode}
                onChange={(e) => setFormData({ ...formData, payment_method: e.target.value })}
              >
                <option value="CASH">Cash</option>
                <option value="UPI">UPI</option>
                <option value="CARD">Card</option>
                <option value="SPLIT">Split</option>
              </select>
            </div>
          </div>

          <div className="invoice-summary">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-lg font-semibold mb-0">Bill Summary</h3>
              <span className={`kn-pill ${formData.is_gst_enabled ? "kn-pill--info" : "kn-pill--neutral"}`}>
                {formData.is_gst_enabled
                  ? formData.tax_inclusive
                    ? "GST Inclusive"
                    : "GST Exclusive"
                  : "Non-GST Bill"}
              </span>
            </div>
            <div className="summary-row">
              <span>Subtotal</span>
              <span className="tabular-nums">₹{Number(formData.subtotal || 0).toFixed(2)}</span>
            </div>
            {formData.is_gst_enabled && (
              <div className="summary-row">
                <span>Tax (GST)</span>
                <span className="tabular-nums">₹{Number(formData.tax_amount || 0).toFixed(2)}</span>
              </div>
            )}
            <div className="summary-row">
              <span>Discount</span>
              <input
                type="number"
                className="w-24 text-right tabular-nums"
                value={formData.discount_amount}
                readOnly={isEditMode}
                onChange={handleDiscountChange}
              />
            </div>
            <div className="summary-row total">
              <span>Grand Total</span>
              <span className="tabular-nums">₹{Number(formData.total || 0).toFixed(2)}</span>
            </div>

            {isEditMode && (
        <>
          <PaymentHistoryCard
            invoice={formData}
            canCollectPayment={canCreate}
            onReceivePayment={() => setDetailPaymentModalOpen(true)}
            onViewReceipt={(pay) => {
              setSelectedReceiptPayment(pay);
              setDetailReceiptModalOpen(true);
            }}
          />
          <ReceivePaymentModal
            isOpen={detailPaymentModalOpen}
            onClose={() => setDetailPaymentModalOpen(false)}
            mode="subsequent"
            amountDue={formData.balance_due || "0.00"}
            invoiceNo={formData.invoice_no}
            invoiceStatus={formData.status}
            submitting={loading}
            onConfirm={handleCollectSubsequentPayment}
          />
          <ReceiptPreviewModal
            isOpen={detailReceiptModalOpen}
            onClose={() => {
              setDetailReceiptModalOpen(false);
              setSelectedReceiptPayment(null);
            }}
            invoice={formData}
            payment={selectedReceiptPayment}
            settings={storeSettings}
            mode="detail"
          />
        </>
      )}

      {!isEditMode && (
              <button
                type="submit"
                className="btn btn-primary w-full mt-4"
                disabled={loading}
              >
                <Save size={18} />
                <span>{loading ? "Processing..." : "Complete & Issue Invoice"}</span>
              </button>
            )}
          </div>
        </div>
      </form>

      {isEditMode && (
        <>
          <PaymentHistoryCard
            invoice={formData}
            canCollectPayment={canCreate}
            onReceivePayment={() => setDetailPaymentModalOpen(true)}
            onViewReceipt={(pay) => {
              setSelectedReceiptPayment(pay);
              setDetailReceiptModalOpen(true);
            }}
          />
          <ReceivePaymentModal
            isOpen={detailPaymentModalOpen}
            onClose={() => setDetailPaymentModalOpen(false)}
            mode="subsequent"
            amountDue={formData.balance_due || "0.00"}
            invoiceNo={formData.invoice_no}
            invoiceStatus={formData.status}
            submitting={loading}
            onConfirm={handleCollectSubsequentPayment}
          />
          <ReceiptPreviewModal
            isOpen={detailReceiptModalOpen}
            onClose={() => {
              setDetailReceiptModalOpen(false);
              setSelectedReceiptPayment(null);
            }}
            invoice={formData}
            payment={selectedReceiptPayment}
            settings={storeSettings}
            mode="detail"
          />
        </>
      )}

      {!isEditMode && (
        <div className="kn-sticky-mobile-bar kn-pos-sticky-bar">
          <div className="kn-pos-sticky-meta">
            <span className="kn-pos-sticky-count">
              {formData.items.reduce((acc, it) => acc + Number(it.quantity || 0), 0)} items
            </span>
            <span className="kn-pos-sticky-total tabular-nums">
              ₹{Number(formData.total || 0).toFixed(2)}
            </span>
          </div>
          <button
            type="submit"
            form="kn-pos-checkout-form"
            className="btn btn-gold"
            disabled={loading}
          >
            <Save size={16} />
            <span>{loading ? "Processing..." : "Issue Invoice"}</span>
          </button>
        </div>
      )}

      {/* Variant Picker Modal */}
      {variantPickerProduct && (
        <div
          className="kn-modal-backdrop"
          onClick={() => setVariantPickerProduct(null)}
        >
          <div className="kn-modal" onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h2>Select Size / Colour — {variantPickerProduct.name}</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setVariantPickerProduct(null)}
              >
                <X size={16} />
              </button>
            </div>
            <div className="flex flex-col gap-2">
              {variantPickerProduct.variants.map((v) => (
                <button
                  key={v.id}
                  type="button"
                  disabled={v.stock_qty <= 0}
                  onClick={() => addResolvedItemToCart(variantPickerProduct, v)}
                  className="p-3 border rounded flex justify-between items-center bg-gray-50"
                >
                  <div className="text-left">
                    <div className="font-bold">
                      {[v.size, v.colour].filter(Boolean).join(" / ") || v.sku}
                    </div>
                    <div className="text-xs text-gray-500">
                      SKU: {v.sku} · Stock: {v.stock_qty}
                    </div>
                  </div>
                  <div className="font-bold text-blue-600 tabular-nums">
                    ₹{v.selling_price}
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Return Modal */}
      {returnModalOpen && (
        <div className="kn-modal-backdrop" onClick={() => setReturnModalOpen(false)}>
          <div className="kn-modal kn-modal--lg" onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h2>Process Return / Credit Note</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setReturnModalOpen(false)}
              >
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleProcessReturn} className="flex flex-col gap-3">
              <div className="table-responsive border rounded">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Item</th>
                      <th>Max Returnable</th>
                      <th>Return Qty</th>
                      <th>Restock</th>
                    </tr>
                  </thead>
                  <tbody>
                    {returnLines.map((line, idx) => (
                      <tr key={line.sku}>
                        <td>
                          <div className="font-semibold">{line.name}</div>
                          <div className="text-xs text-gray-500">{line.sku}</div>
                        </td>
                        <td>{line.max_qty}</td>
                        <td>
                          <input
                            type="number"
                            min="0"
                            max={line.max_qty}
                            value={line.qty}
                            onChange={(e) => {
                              const val = Math.min(
                                line.max_qty,
                                Math.max(0, parseInt(e.target.value, 10) || 0)
                              );
                              setReturnLines((prev) =>
                                prev.map((r, i) => (i === idx ? { ...r, qty: val } : r))
                              );
                            }}
                          />
                        </td>
                        <td>
                          <input
                            type="checkbox"
                            checked={line.restock}
                            onChange={(e) =>
                              setReturnLines((prev) =>
                                prev.map((r, i) =>
                                  i === idx ? { ...r, restock: e.target.checked } : r
                                )
                              )
                            }
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-sm font-semibold block mb-1">Refund Method</label>
                  <select value={returnMethod} onChange={(e) => setReturnMethod(e.target.value)}>
                    <option value="CASH">Cash</option>
                    <option value="UPI">UPI</option>
                    <option value="CARD">Card</option>
                    <option value="STORE_CREDIT">Store Credit</option>
                  </select>
                </div>
                <div>
                  <label className="text-sm font-semibold block mb-1">Return Reason *</label>
                  <input
                    type="text"
                    value={returnReason}
                    onChange={(e) => setReturnReason(e.target.value)}
                    placeholder="e.g., Size exchange or defective stitch"
                    required
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 mt-2">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setReturnModalOpen(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? "Processing..." : "Issue Credit Note"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Cancel Invoice Modal */}
      {cancelModalOpen && (
        <div className="kn-modal-backdrop" onClick={() => setCancelModalOpen(false)}>
          <div className="kn-modal" onClick={(e) => e.stopPropagation()}>
            <div className="kn-modal-header">
              <h2>Cancel Invoice {formData.invoice_no}</h2>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setCancelModalOpen(false)}
              >
                <X size={16} />
              </button>
            </div>
            <form onSubmit={handleCancelInvoice} className="flex flex-col gap-3">
              <div className="kn-alert kn-alert--warning">
                Cancelling preserves the audit record and reverses the bill with a credit note.
              </div>
              <div>
                <label className="text-sm font-semibold block mb-1">Cancellation Reason *</label>
                <input
                  type="text"
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  placeholder="e.g., Duplicate bill or customer cancelled at counter"
                  required
                />
              </div>
              <label className="flex items-center gap-2 text-sm cursor-pointer">
                <input
                  type="checkbox"
                  checked={cancelRestock}
                  onChange={(e) => setCancelRestock(e.target.checked)}
                />
                <span>Return all unreturned items back to inventory</span>
              </label>
              <div className="flex justify-end gap-2 mt-2">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setCancelModalOpen(false)}
                >
                  Back
                </button>
                <button type="submit" className="btn btn-danger" disabled={loading}>
                  {loading ? "Cancelling..." : "Confirm Cancellation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {isEditMode && (
        <>
          <PaymentHistoryCard
            invoice={formData}
            canCollectPayment={canCreate}
            onReceivePayment={() => setDetailPaymentModalOpen(true)}
            onViewReceipt={(pay) => {
              setSelectedReceiptPayment(pay);
              setDetailReceiptModalOpen(true);
            }}
          />
          <ReceivePaymentModal
            isOpen={detailPaymentModalOpen}
            onClose={() => setDetailPaymentModalOpen(false)}
            mode="subsequent"
            amountDue={formData.balance_due || "0.00"}
            invoiceNo={formData.invoice_no}
            invoiceStatus={formData.status}
            submitting={loading}
            onConfirm={handleCollectSubsequentPayment}
          />
          <ReceiptPreviewModal
            isOpen={detailReceiptModalOpen}
            onClose={() => {
              setDetailReceiptModalOpen(false);
              setSelectedReceiptPayment(null);
            }}
            invoice={formData}
            payment={selectedReceiptPayment}
            settings={storeSettings}
            mode="detail"
          />
        </>
      )}

      {!isEditMode && (
        <>
          <ReceivePaymentModal
            isOpen={paymentModalOpen}
            onClose={() => setPaymentModalOpen(false)}
            mode="initial"
            amountDue={Number(formData.total || 0).toFixed(2)}
            defaultMethod={formData.payment_method}
            submitting={loading}
            onConfirm={handleConfirmInitialPayment}
          />
          <ReceiptPreviewModal
            isOpen={receiptPreviewOpen}
            onClose={resetPosForNewSale}
            invoice={createdInvoice}
            settings={storeSettings}
            mode="initial"
            onNewSale={resetPosForNewSale}
            onViewInvoice={(inv) => {
              setReceiptPreviewOpen(false);
              if (inv?.id) navigate(`/sales/${inv.id}`);
            }}
          />
        </>
      )}

      <div style={{ display: "none" }}>
        <InvoicePrint ref={componentRef} invoice={formData} settings={storeSettings} />
      </div>
    </div>
  );
};

export default InvoiceForm;
