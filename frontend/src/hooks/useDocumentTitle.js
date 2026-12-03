import { useEffect } from "react";

/**
 * Sets the browser document title for the active route.
 */
export function useDocumentTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} | ResuMate` : "ResuMate — AI Resume Assistant";
  }, [title]);
}
