import React from "react";
import EmptyState from "./EmptyState";
import LoadingSkeleton from "./LoadingSkeleton";

const DataTable = ({
  columns = [],
  rows = [],
  rowKey = (row, idx) => row.id || idx,
  loading = false,
  emptyTitle = "No records found",
  emptyDescription = "",
  emptyIcon = null,
  tableClassName = "data-table",
  children,
}) => {
  if (loading) {
    return <LoadingSkeleton variant="table" count={5} />;
  }

  if (children) {
    return <div className="table-responsive">{children}</div>;
  }

  if (!rows || rows.length === 0) {
    return <EmptyState icon={emptyIcon} title={emptyTitle} description={emptyDescription} />;
  }

  return (
    <div className="table-responsive">
      <table className={tableClassName}>
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} className={col.headerClassName || ""}>
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr key={rowKey(row, idx)}>
              {columns.map((col) => (
                <td key={col.key} className={col.cellClassName || ""}>
                  {col.render ? col.render(row, idx) : row[col.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default DataTable;
