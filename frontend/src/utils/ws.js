/** Lightweight WebSocket helper with automatic JSON parsing and ping keep-alive. */

const PING_INTERVAL_MS = 25000;

/** Open a WebSocket with 25s ping keep-alive and return a cleanup function. */
export function connectSocket(url, { onOpen, onClose, onEvent }) {
  const ws = new WebSocket(url);

  const pingTimer = setInterval(() => {
    if (ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "ping" }));
    }
  }, PING_INTERVAL_MS);

  ws.onopen = () => {
    if (onOpen) onOpen();
  };

  ws.onclose = () => {
    clearInterval(pingTimer);
    if (onClose) onClose();
  };

  ws.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data);
      if (msg.event === "pong") return;
      if (onEvent) onEvent(msg);
    } catch {
      // Ignore malformed frames
    }
  };

  return () => {
    clearInterval(pingTimer);
    ws.close();
  };
}
