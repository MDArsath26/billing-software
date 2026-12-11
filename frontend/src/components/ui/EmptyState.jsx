import React from "react";
import "./ui.css";

const EmptyState = ({
  icon: Icon = null,
  title = "No items found",
  description = "",
  action = null,
  compact = false,
}) => {
  return (
    <div className={`kn-empty-state ${compact ? "kn-empty-state--compact" : ""}`}>
      {Icon && (
        <div className="kn-empty-state__icon" aria-hidden="true">
          <Icon size={22} />
        </div>
      )}
      <h3 className="kn-empty-state__title">{title}</h3>
      {description && <p className="kn-empty-state__desc">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
};

export default EmptyState;
