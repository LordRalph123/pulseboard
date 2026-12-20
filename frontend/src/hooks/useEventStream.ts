import { useEffect, useState } from "react";

export type StreamConnectionState = "connecting" | "live" | "reconnecting";

interface UseEventStreamOptions {
  url: string;
  enabled?: boolean;
  onEvent: (eventType: string, payload: unknown) => void;
}

const STREAM_EVENTS = [
  "service.created",
  "service.updated",
  "service.deleted",
  "incident.created",
  "incident.updated",
] as const;

/**
 * Subscribes to the backend Server-Sent Events (SSE) stream and surfaces
 * connection health without forcing components to manage EventSource lifecycles.
 */
export function useEventStream({
  url,
  enabled = true,
  onEvent,
}: UseEventStreamOptions): StreamConnectionState {
  const [connectionState, setConnectionState] =
    useState<StreamConnectionState>("connecting");

  useEffect(() => {
    if (!enabled || typeof EventSource === "undefined") {
      return;
    }

    const source = new EventSource(url);

    const handleConnected = () => {
      setConnectionState("live");
    };

    const handleError = () => {
      setConnectionState("reconnecting");
    };

    source.addEventListener("connected", handleConnected);
    source.addEventListener("error", handleError);

    const listeners = STREAM_EVENTS.map((eventName) => {
      const handler = (event: Event) => {
        const messageEvent = event as MessageEvent<string>;
        try {
          const parsed = JSON.parse(messageEvent.data) as unknown;
          onEvent(eventName, parsed);
        } catch {
          // Ignore malformed event payloads
        }
      };
      source.addEventListener(eventName, handler);
      return { eventName, handler };
    });

    return () => {
      source.removeEventListener("connected", handleConnected);
      source.removeEventListener("error", handleError);
      for (const { eventName, handler } of listeners) {
        source.removeEventListener(eventName, handler);
      }
      source.close();
    };
  }, [url, enabled, onEvent]);

  return connectionState;
}
