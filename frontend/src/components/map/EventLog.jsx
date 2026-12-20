/** Compact live WebSocket event feed shared by Rider and Driver dashboards. */

import { Activity } from "lucide-react";

export default function EventLog({ title = "Live WebSocket Events", subtitle = "", events, emptyText }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Activity className="w-4 h-4 text-blue-600" />
          <span>{title}</span>
        </h3>
        {subtitle && (
          <span className="text-xs font-medium text-slate-500 bg-slate-100 px-2 py-0.5 rounded-full">
            {subtitle}
          </span>
        )}
      </div>

      <div className="max-h-40 overflow-y-auto space-y-1.5 text-xs">
        {events.length === 0 ? (
          <p className="text-slate-500 py-2">{emptyText}</p>
        ) : (
          events.map((line, idx) => (
            <div key={idx} className="px-2.5 py-1.5 rounded-lg bg-slate-50 border border-slate-100 text-slate-700 font-mono">
              {line}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
