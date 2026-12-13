/**
 * Format a Date or ISO timestamp as YYYY-MM-DD in the user's local timezone
 * (avoids UTC day shifts caused by toISOString().split("T")[0]).
 */
export const formatLocalYyyyMmDd = (input = new Date()) => {
  const d = input instanceof Date ? input : new Date(input);
  if (Number.isNaN(d.getTime())) return "";
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};
