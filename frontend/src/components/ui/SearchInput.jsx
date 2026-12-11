import React from "react";
import { Search, X } from "lucide-react";
import "./ui.css";

const SearchInput = ({
  value = "",
  onChange,
  placeholder = "Search...",
  onClear,
  onKeyDown,
  ariaLabel,
  className = "",
  ...rest
}) => {
  const handleClear = () => {
    if (onClear) {
      onClear();
    } else if (onChange) {
      onChange({ target: { value: "" } });
    }
  };

  return (
    <div className={`kn-search-wrap ${className}`}>
      <Search size={18} className="kn-search-icon" aria-hidden="true" />
      <input
        type="text"
        className="kn-search-input"
        value={value}
        onChange={onChange}
        onKeyDown={onKeyDown}
        placeholder={placeholder}
        aria-label={ariaLabel || placeholder}
        {...rest}
      />
      {value && (
        <button
          type="button"
          className="kn-search-clear"
          onClick={handleClear}
          aria-label="Clear search"
          title="Clear search"
        >
          <X size={15} />
        </button>
      )}
    </div>
  );
};

export default SearchInput;
