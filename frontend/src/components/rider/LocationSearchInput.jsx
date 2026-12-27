/** Autocomplete location input supporting both typed search suggestions and map picking. */

import { useEffect, useRef, useState } from "react";
import { Loader2, MapPin, Search, X } from "lucide-react";
import { searchLocations } from "../../utils/geocode";
import { formatCoords } from "../../utils/geo";

export default function LocationSearchInput({
  label,
  placeholder,
  pinColorClass = "text-emerald-600",
  value,
  isActive,
  onFocusField,
  onSelect,
  onClear,
}) {
  const [query, setQuery] = useState(value?.label || "");
  const [suggestions, setSuggestions] = useState([]);
  const [searching, setSearching] = useState(false);
  const [open, setOpen] = useState(false);
  const skipNextSearchRef = useRef(false);
  const wrapperRef = useRef(null);

  // Sync external updates (e.g., map click or Demo Route button) into the input box
  useEffect(() => {
    const nextText = value?.label || (value ? formatCoords(value) : "");
    skipNextSearchRef.current = true;
    setQuery(nextText);
    setSuggestions([]);
    setOpen(false);
  }, [value?.lat, value?.lng, value?.label]);

  // Close suggestion dropdown when clicking outside
  useEffect(() => {
    function handleOutside(evt) {
      if (wrapperRef.current && !wrapperRef.current.contains(evt.target)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  // Debounced live location suggestions while typing
  useEffect(() => {
    if (skipNextSearchRef.current) {
      skipNextSearchRef.current = false;
      return undefined;
    }
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      setSearching(false);
      return undefined;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setSearching(true);
      try {
        const items = await searchLocations(trimmed, { signal: controller.signal });
        setSuggestions(items);
        setOpen(true);
      } catch (err) {
        if (err.name !== "AbortError") setSuggestions([]);
      } finally {
        setSearching(false);
      }
    }, 350);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  function handlePickSuggestion(item) {
    skipNextSearchRef.current = true;
    setQuery(item.label);
    setSuggestions([]);
    setOpen(false);
    onSelect({ lat: item.lat, lng: item.lng, label: item.label });
  }

  function handleClear() {
    skipNextSearchRef.current = true;
    setQuery("");
    setSuggestions([]);
    setOpen(false);
    onClear();
  }

  return (
    <div ref={wrapperRef} className="relative space-y-1">
      <div className="flex items-center justify-between text-[11px]">
        <span className="font-semibold text-slate-600 flex items-center gap-1">
          <MapPin className={`w-3.5 h-3.5 ${pinColorClass}`} />
          <span>{label}</span>
        </span>
        {isActive && (
          <span className="text-[10px] font-semibold text-blue-600 bg-blue-50 px-2 py-0.5 rounded-full">
            Click map or type
          </span>
        )}
      </div>

      <div className="relative">
        <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-3 pointer-events-none" />
        <input
          type="text"
          value={query}
          onFocus={() => {
            if (onFocusField) onFocusField();
            if (suggestions.length > 0) setOpen(true);
          }}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={placeholder}
          aria-label={label}
          className={`w-full pl-8 pr-8 py-2 text-xs rounded-xl border bg-slate-50 focus:bg-white focus:outline-none transition-colors ${
            isActive ? "border-blue-500 ring-1 ring-blue-100" : "border-slate-200 focus:border-blue-500"
          }`}
        />
        {searching ? (
          <Loader2 className="w-3.5 h-3.5 text-blue-600 animate-spin absolute right-3 top-3" />
        ) : query ? (
          <button
            type="button"
            onClick={handleClear}
            aria-label={`Clear ${label}`}
            className="absolute right-2.5 top-2.5 p-0.5 text-slate-400 hover:text-slate-700"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        ) : null}
      </div>

      {open && suggestions.length > 0 && (
        <ul className="absolute z-[1200] left-0 right-0 mt-1 bg-white rounded-xl border border-slate-200 shadow-lg max-h-52 overflow-y-auto divide-y divide-slate-100">
          {suggestions.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => handlePickSuggestion(item)}
                className="w-full text-left px-3 py-2 hover:bg-blue-50 transition-colors flex items-start gap-2"
              >
                <MapPin className={`w-3.5 h-3.5 mt-0.5 flex-shrink-0 ${pinColorClass}`} />
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-slate-900 truncate">{item.label}</div>
                  <div className="text-[11px] text-slate-500 truncate">{item.fullLabel}</div>
                </div>
              </button>
            </li>
          ))}
        </ul>
      )}

      {open && !searching && query.trim().length >= 2 && suggestions.length === 0 && (
        <div className="absolute z-[1200] left-0 right-0 mt-1 bg-white rounded-xl border border-slate-200 shadow-md px-3 py-2 text-xs text-slate-500">
          No locations found — try a nearby landmark or click directly on the map.
        </div>
      )}
    </div>
  );
}
