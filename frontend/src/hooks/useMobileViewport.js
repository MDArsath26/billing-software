import { useEffect, useState } from "react";

const TEXT_INPUT_TYPES = new Set([
  "text",
  "search",
  "email",
  "password",
  "number",
  "tel",
  "url",
  "date",
  "datetime-local",
  "time",
  "month",
]);

function isEditableElement(el) {
  if (!el || typeof el.tagName !== "string") return false;
  const tag = el.tagName.toUpperCase();
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") {
    const type = (el.getAttribute("type") || "text").toLowerCase();
    return TEXT_INPUT_TYPES.has(type);
  }
  return Boolean(el.isContentEditable);
}

/**
 * Tracks mobile breakpoint (< 768px) and soft-keyboard visibility so fixed
 * bottom navigation and sticky checkout bars tuck away while typing.
 */
export function useMobileViewport() {
  const [isMobile, setIsMobile] = useState(() =>
    typeof window !== "undefined" ? window.innerWidth <= 767 : false
  );
  const [isKeyboardOpen, setIsKeyboardOpen] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return undefined;

    const mediaQuery = window.matchMedia("(max-width: 767px)");
    let baselineHeight = window.innerHeight;

    const updateState = () => {
      const mobile = mediaQuery.matches;
      setIsMobile(mobile);

      if (!mobile) {
        setIsKeyboardOpen(false);
        return;
      }

      const vv = window.visualViewport;
      const viewportShrank =
        vv && baselineHeight - vv.height > 140;
      const focusedEditable = isEditableElement(document.activeElement);
      setIsKeyboardOpen(Boolean(viewportShrank || focusedEditable));
    };

    const handleResize = () => {
      if (!isEditableElement(document.activeElement)) {
        baselineHeight = Math.max(baselineHeight, window.innerHeight);
      }
      updateState();
    };

    const handleFocusChange = () => {
      window.setTimeout(updateState, 60);
    };

    updateState();
    mediaQuery.addEventListener("change", updateState);
    window.addEventListener("resize", handleResize);
    window.visualViewport?.addEventListener("resize", updateState);
    document.addEventListener("focusin", handleFocusChange);
    document.addEventListener("focusout", handleFocusChange);

    return () => {
      mediaQuery.removeEventListener("change", updateState);
      window.removeEventListener("resize", handleResize);
      window.visualViewport?.removeEventListener("resize", updateState);
      document.removeEventListener("focusin", handleFocusChange);
      document.removeEventListener("focusout", handleFocusChange);
    };
  }, []);

  useEffect(() => {
    if (typeof document === "undefined") return undefined;
    document.body.classList.toggle("kn-keyboard-open", isMobile && isKeyboardOpen);
    return () => {
      document.body.classList.remove("kn-keyboard-open");
    };
  }, [isMobile, isKeyboardOpen]);

  return { isMobile, isKeyboardOpen };
}
