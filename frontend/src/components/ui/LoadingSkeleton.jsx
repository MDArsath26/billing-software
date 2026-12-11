import React from "react";
import "./ui.css";

const LoadingSkeleton = ({ variant = "cards", count = 4 }) => {
  if (variant === "table") {
    return (
      <div className="p-4 flex flex-col gap-3" aria-busy="true" aria-label="Loading table">
        {Array.from({ length: count }).map((_, idx) => (
          <span
            key={idx}
            className="kn-skeleton"
            style={{ height: idx === 0 ? "18px" : "36px", width: idx === 0 ? "45%" : "100%" }}
          />
        ))}
      </div>
    );
  }

  if (variant === "lines") {
    return (
      <div className="flex flex-col gap-2" aria-busy="true" aria-label="Loading content">
        {Array.from({ length: count }).map((_, idx) => (
          <span
            key={idx}
            className="kn-skeleton"
            style={{ height: "16px", width: idx === count - 1 ? "65%" : "100%" }}
          />
        ))}
      </div>
    );
  }

  return (
    <div className="kn-skeleton-grid" aria-busy="true" aria-label="Loading cards">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="kn-skeleton-card">
          <span className="kn-skeleton" style={{ height: "14px", width: "42%" }} />
          <span className="kn-skeleton" style={{ height: "26px", width: "68%" }} />
          <span className="kn-skeleton" style={{ height: "12px", width: "55%" }} />
        </div>
      ))}
    </div>
  );
};

export default LoadingSkeleton;
