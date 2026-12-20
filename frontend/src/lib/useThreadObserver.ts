"use client";

import { useEffect, useRef } from "react";
import { ApiError, type ChatResponse, fetchThread, observeThread } from "@/lib/api";

export interface ThreadObserverHandlers {
  onSnapshot?: (data: ChatResponse) => void;
  onStatus?: (label: string) => void;
  onToken?: (token: string, messageId?: string) => void;
  onError?: (detail: string) => void;
  /** Minimum spacing between fallback polls when the SSE connection is down. */
  fallbackIntervalMs?: number;
}

const HEARTBEAT_STALE_MS = 40_000;
const CONNECT_TIMEOUT_MS = 20_000;
const HEARTBEAT_CHECK_MS = 5_000;

/**
 * Subscribes to one thread's SSE feed with reconnect/backoff, a heartbeat watchdog,
 * and a visibility-aware polling fallback. When the stream is healthy no polling
 * requests are made at all.
 */
export function useThreadObserver(threadId: string | null, options: ThreadObserverHandlers & { enabled?: boolean }): void {
  const handlersRef = useRef<ThreadObserverHandlers>(options);
  useEffect(() => {
    handlersRef.current = options;
  });

  const enabled = options.enabled ?? true;
  const fallbackIntervalMs = options.fallbackIntervalMs ?? 5000;

  useEffect(() => {
    if (!threadId || !enabled) return;
    const id = threadId;
    const handlers = handlersRef;
    let cancelled = false;
    let connected = false;
    let fallbackInFlight = false;
    let sseDisabled = false;
    let fallbackDisabled = false;
    let attempt = 0;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | null = null;
    let hiddenSince = 0;
    let retryDelay = 1000;
    let lastActivity = Date.now();

    function scheduleRetry(delay: number) {
      if (cancelled || sseDisabled) return;
      clearTimeout(retry);
      retry = setTimeout(() => {
        void connect();
      }, delay);
    }

    async function connect() {
      if (cancelled || sseDisabled) return;
      const myAttempt = ++attempt;
      clearTimeout(retry);
      controller?.abort();
      const myController = new AbortController();
      controller = myController;
      connected = false;
      lastActivity = Date.now();
      const connectTimer = setTimeout(() => {
        if (!connected && myController === controller) myController.abort();
      }, CONNECT_TIMEOUT_MS);
      const markActivity = () => {
        lastActivity = Date.now();
        clearTimeout(connectTimer);
      };
      try {
        await observeThread(
          id,
          {
            onActivity: () => {
              markActivity();
              connected = true;
            },
            onSnapshot: (data) => {
              if (cancelled || myAttempt !== attempt) return;
              markActivity();
              connected = true;
              retryDelay = 1000;
              handlers.current.onSnapshot?.(data);
            },
            onStatus: (label) => {
              if (!cancelled && myAttempt === attempt) handlers.current.onStatus?.(label);
            },
            onToken: (token, messageId) => {
              if (!cancelled && myAttempt === attempt) handlers.current.onToken?.(token, messageId);
            },
            onDone: () => {
              // The server follows every done event with a durable snapshot; avoid a duplicate refresh.
              if (!cancelled && myAttempt === attempt) {
                connected = true;
                markActivity();
              }
            },
            onError: (detail) => {
              if (!cancelled && myAttempt === attempt) handlers.current.onError?.(detail);
            },
          },
          myController.signal
        );
      } catch (error) {
        if (!cancelled && myAttempt === attempt && !myController.signal.aborted) {
          if (error instanceof ApiError && (error.status === 401 || error.status === 403 || error.status === 404)) {
            sseDisabled = true;
            if (error.status === 401 || error.status === 403) fallbackDisabled = true;
          }
        }
      } finally {
        clearTimeout(connectTimer);
      }
      if (cancelled || myAttempt !== attempt) return;
      controller = null;
      connected = false;
      scheduleRetry(retryDelay);
      retryDelay = Math.min(retryDelay * 2, 10_000);
    }

    async function fallbackPoll() {
      if (fallbackDisabled || connected || fallbackInFlight || cancelled) return;
      if (typeof document !== "undefined" && document.hidden) return;
      fallbackInFlight = true;
      try {
        const data = await fetchThread(id);
        if (!cancelled && !connected) handlers.current.onSnapshot?.(data);
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403 || error.status === 404)) {
          fallbackDisabled = true;
        }
        // Keep the last known conversation if a fallback request fails.
      } finally {
        fallbackInFlight = false;
      }
    }

    function reconnectNow() {
      if (cancelled || sseDisabled) return;
      retryDelay = 1000;
      void connect();
    }

    function handleVisibility() {
      if (typeof document === "undefined") return;
      if (document.hidden) {
        hiddenSince = Date.now();
        return;
      }
      const hiddenFor = hiddenSince ? Date.now() - hiddenSince : 0;
      hiddenSince = 0;
      if (!sseDisabled && (!connected || hiddenFor > CONNECT_TIMEOUT_MS || Date.now() - lastActivity > HEARTBEAT_STALE_MS)) {
        reconnectNow();
      }
      void fallbackPoll();
    }

    void connect();
    const pollTimer = setInterval(() => {
      void fallbackPoll();
    }, fallbackIntervalMs);
    const heartbeatTimer = setInterval(() => {
      if (cancelled || !connected) return;
      if (Date.now() - lastActivity > HEARTBEAT_STALE_MS) reconnectNow();
    }, HEARTBEAT_CHECK_MS);
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", handleVisibility);
    }
    return () => {
      cancelled = true;
      controller?.abort();
      clearInterval(pollTimer);
      clearInterval(heartbeatTimer);
      clearTimeout(retry);
      if (typeof document !== "undefined") {
        document.removeEventListener("visibilitychange", handleVisibility);
      }
    };
  }, [threadId, enabled, fallbackIntervalMs]);
}
