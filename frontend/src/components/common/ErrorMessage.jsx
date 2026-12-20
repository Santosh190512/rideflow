/** Reusable error alert box with optional retry button. */

import { AlertCircle, RefreshCw } from "lucide-react";

export default function ErrorMessage({ title = "Something went wrong", message, onRetry }) {
  return (
    <div className="rounded-xl border border-rose-200 bg-rose-50/80 p-4 text-rose-900 shadow-sm">
      <div className="flex items-start gap-3">
        <div className="p-1.5 bg-rose-100 rounded-lg text-rose-600 flex-shrink-0">
          <AlertCircle className="w-5 h-5" />
        </div>
        <div className="flex-1">
          <h3 className="font-semibold text-rose-950 text-sm">{title}</h3>
          <p className="mt-0.5 text-xs text-rose-800 leading-relaxed">
            {message || "An unexpected error occurred while communicating with the server."}
          </p>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="mt-3 inline-flex items-center gap-1.5 px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Retry Request
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
