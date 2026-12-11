const SPLIT_KEYS = ["CASH", "UPI", "CARD"];
const VALID_DECIMAL_RE = /^\d+(?:\.\d{1,2})?$/;

/**
 * Parse a decimal currency string/number into integer paise (1 INR = 100 paise)
 * to avoid IEEE-754 floating-point rounding drift.
 * Returns null if invalid, negative, non-finite, or has > 2 decimal places.
 */
export const parseCurrencyToPaise = (raw) => {
  if (raw === null || raw === undefined) return null;
  const str = String(raw).trim();
  if (!str) return null;
  if (!VALID_DECIMAL_RE.test(str)) return null;
  const [wholePart, fracPart = ""] = str.split(".");
  const whole = Number.parseInt(wholePart, 10);
  const frac = Number.parseInt(fracPart.padEnd(2, "0"), 10);
  if (!Number.isSafeInteger(whole) || !Number.isSafeInteger(frac)) return null;
  const paise = whole * 100 + frac;
  return Number.isSafeInteger(paise) ? paise : null;
};

export const formatPaise = (paise) => {
  const safe = Number.isFinite(paise) ? Math.max(0, Math.round(paise)) : 0;
  const whole = Math.floor(safe / 100);
  const frac = String(safe % 100).padStart(2, "0");
  return `${whole}.${frac}`;
};

export const formatINR = (paise) => `₹${formatPaise(paise)}`;

export const extractApiErrorMessage = (
  err,
  fallback = "Failed to process request. Please try again."
) => {
  const data = err?.response?.data;
  if (!data) return err?.message || fallback;
  if (typeof data === "string") return data;
  if (typeof data.error === "string") return data.error;
  if (typeof data.detail === "string") return data.detail;
  if (typeof data === "object") {
    for (const val of Object.values(data)) {
      if (Array.isArray(val) && val.length > 0) return String(val[0]);
      if (typeof val === "string") return val;
    }
  }
  return fallback;
};

export const validatePaymentInput = ({
  mode,
  invoiceStatus,
  duePaise,
  paymentMethod,
  amountReceivedStr,
  splitValues,
}) => {
  if (mode === "subsequent") {
    if (String(invoiceStatus || "").toUpperCase() === "CANCELLED") {
      return { valid: false, error: "Cannot collect payment on a cancelled invoice." };
    }
    if (duePaise <= 0) {
      return { valid: false, error: "This invoice has no remaining balance due." };
    }
  }

  const method = (paymentMethod || "CASH").toUpperCase();
  const tenderedPaise = parseCurrencyToPaise(amountReceivedStr);

  if (tenderedPaise === null) {
    return {
      valid: false,
      error: "Enter a valid non-negative amount with at most 2 decimal places.",
    };
  }

  if (mode === "subsequent" && tenderedPaise <= 0) {
    return {
      valid: false,
      error: "Additional payment amount must be greater than ₹0.00.",
    };
  }

  if (method === "CASH") {
    const appliedPaise = Math.min(tenderedPaise, duePaise);
    const changePaise = Math.max(0, tenderedPaise - duePaise);
    return {
      valid: true,
      error: null,
      tenderedPaise,
      appliedPaise,
      changePaise,
      balanceAfterPaise: Math.max(0, duePaise - appliedPaise),
      normalizedSplit: undefined,
    };
  }

  if (tenderedPaise > duePaise) {
    return {
      valid: false,
      error: `${method} payment (${formatINR(tenderedPaise)}) cannot exceed balance due (${formatINR(duePaise)}).`,
    };
  }

  if (method === "SPLIT") {
    if (tenderedPaise <= 0) {
      return {
        valid: false,
        error: "Split payment requires an amount received greater than ₹0.00.",
      };
    }

    const normalizedSplit = {};
    let splitSumPaise = 0;

    for (const key of SPLIT_KEYS) {
      const rawLeg = splitValues?.[key];
      const trimmed = rawLeg === undefined || rawLeg === null ? "" : String(rawLeg).trim();
      if (!trimmed) continue;
      const legPaise = parseCurrencyToPaise(trimmed);
      if (legPaise === null) {
        return {
          valid: false,
          error: `Enter a valid non-negative ${key} split amount with at most 2 decimal places.`,
        };
      }
      if (legPaise > 0) {
        normalizedSplit[key] = formatPaise(legPaise);
        splitSumPaise += legPaise;
      }
    }

    if (splitSumPaise <= 0) {
      return {
        valid: false,
        error: "Split payment amounts must be greater than ₹0.00.",
      };
    }

    if (splitSumPaise !== tenderedPaise) {
      return {
        valid: false,
        error: `Split payments total (${formatINR(splitSumPaise)}) must equal amount received (${formatINR(tenderedPaise)}).`,
      };
    }

    return {
      valid: true,
      error: null,
      tenderedPaise,
      appliedPaise: tenderedPaise,
      changePaise: 0,
      balanceAfterPaise: Math.max(0, duePaise - tenderedPaise),
      normalizedSplit,
    };
  }

  return {
    valid: true,
    error: null,
    tenderedPaise,
    appliedPaise: tenderedPaise,
    changePaise: 0,
    balanceAfterPaise: Math.max(0, duePaise - tenderedPaise),
    normalizedSplit: undefined,
  };
};
