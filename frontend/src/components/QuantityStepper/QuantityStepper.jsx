import React from "react";
import { Minus, Plus } from "lucide-react";
import "./QuantityStepper.css";

const QuantityStepper = ({
  id,
  value = 0,
  onChange,
  min = 0,
  max = null,
  step = 1,
  disabled = false,
  size = "md",
  label = "Quantity",
  onLimitReached,
}) => {
  const numericValue = Number.isFinite(Number(value)) ? Math.trunc(Number(value)) : min;
  const hasMax = max !== null && max !== undefined && Number.isFinite(Number(max));
  const maxVal = hasMax ? Math.max(min, Math.trunc(Number(max))) : null;

  const commit = (nextRaw) => {
    if (disabled) return;
    let next = Math.trunc(Number(nextRaw));
    if (!Number.isFinite(next)) next = min;
    if (next < min) next = min;
    if (maxVal !== null && next > maxVal) {
      next = maxVal;
      onLimitReached?.(maxVal);
    }
    onChange?.(next);
  };

  const handleDecrement = () => {
    if (disabled || numericValue <= min) return;
    commit(numericValue - step);
  };

  const handleIncrement = () => {
    if (disabled) return;
    if (maxVal !== null && numericValue >= maxVal) {
      onLimitReached?.(maxVal);
      return;
    }
    commit(numericValue + step);
  };

  const handleInputChange = (e) => {
    const raw = e.target.value.replace(/[^\d]/g, "");
    if (raw === "") {
      commit(min);
      return;
    }
    commit(parseInt(raw, 10));
  };

  const handleKeyDown = (e) => {
    if (e.key === "ArrowUp") {
      e.preventDefault();
      handleIncrement();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      handleDecrement();
    }
  };

  return (
    <div
      className={`kn-stepper kn-stepper--${size} ${disabled ? "kn-stepper--disabled" : ""}`}
      role="group"
      aria-label={label}
    >
      <button
        type="button"
        className="kn-stepper__btn"
        onClick={handleDecrement}
        disabled={disabled || numericValue <= min}
        aria-label={`Decrease ${label}`}
        title={`Decrease ${label}`}
      >
        <Minus size={size === "sm" ? 14 : 16} />
      </button>
      <input
        id={id}
        type="text"
        inputMode="numeric"
        pattern="[0-9]*"
        className="kn-stepper__input tabular-nums"
        value={numericValue}
        onChange={handleInputChange}
        onKeyDown={handleKeyDown}
        readOnly={disabled}
        disabled={disabled}
        aria-label={label}
      />
      <button
        type="button"
        className="kn-stepper__btn kn-stepper__btn--plus"
        onClick={handleIncrement}
        disabled={disabled || (maxVal !== null && numericValue >= maxVal)}
        aria-label={`Increase ${label}`}
        title={`Increase ${label}`}
      >
        <Plus size={size === "sm" ? 14 : 16} />
      </button>
    </div>
  );
};

export default QuantityStepper;
