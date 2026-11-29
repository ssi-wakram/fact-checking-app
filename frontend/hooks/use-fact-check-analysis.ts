"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  analysisEventsUrl,
  fetchAnalysisState,
} from "@/lib/api";
import type { BackendAnalysisState, BackendWorkflowEvent } from "@/lib/api-types";
import { analysisFromState } from "@/lib/map-backend";
import { loadArticleFromSession } from "@/lib/session";

const MAX_RECONNECT_ATTEMPTS = 12;
const RECONNECT_BASE_MS = 1200;
const TERMINAL = new Set(["completed", "failed", "no_claims"]);

export function useFactCheckAnalysis(executionId: string | null) {
  const [state, setState] = useState<BackendAnalysisState | null>(null);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [connection, setConnection] = useState<"idle" | "live" | "reconnecting" | "closed">(
    "idle",
  );
  const seenSeq = useRef(new Set<number>());
  const esRef = useRef<EventSource | null>(null);
  const reconnects = useRef(0);
  const statusRef = useRef<string>("queued");
  const article = loadArticleFromSession();

  const mergeEvent = useCallback((ev: BackendWorkflowEvent) => {
    if (seenSeq.current.has(ev.seq)) return;
    seenSeq.current.add(ev.seq);
    setState((prev) => {
      if (!prev) return prev;
      const claims = (ev.payload.claims as BackendAnalysisState["claims"]) ?? prev.claims;
      const batch = ev.payload.research_batch as BackendAnalysisState["research"];
      const research = batch ? [...prev.research, ...batch] : prev.research;
      const skeptic =
        (ev.payload.skeptic_results as BackendAnalysisState["skeptic_results"]) ??
        prev.skeptic_results;
      const verifications =
        (ev.payload.verifications as BackendAnalysisState["verifications"]) ?? prev.verifications;
      const research_round =
        typeof ev.payload.research_round === "number"
          ? ev.payload.research_round
          : prev.research_round;
      return {
        ...prev,
        claims: claims.length ? claims : prev.claims,
        research,
        skeptic_results: skeptic,
        verifications,
        research_round,
        claim_count: claims.length || prev.claim_count,
        events: [...prev.events, ev],
      };
    });
  }, []);

  const refreshState = useCallback(async () => {
    if (!executionId) return;
    try {
      const remote = await fetchAnalysisState(executionId);
      statusRef.current = remote.status;
      setState((prev) => {
        const mergedEvents = prev ? [...prev.events] : [];
        for (const ev of remote.events) {
          if (!seenSeq.current.has(ev.seq)) {
            seenSeq.current.add(ev.seq);
            mergedEvents.push(ev);
          }
        }
        mergedEvents.sort((a, b) => a.seq - b.seq);
        return { ...remote, events: mergedEvents };
      });
      setStreamError(null);
    } catch (err) {
      setStreamError(err instanceof Error ? err.message : "Failed to load analysis state");
    }
  }, [executionId]);

  const closeStream = useCallback(() => {
    esRef.current?.close();
    esRef.current = null;
  }, []);

  const connectStream = useCallback(() => {
    if (!executionId) return;
    closeStream();
    setConnection(reconnects.current > 0 ? "reconnecting" : "live");

    const es = new EventSource(analysisEventsUrl(executionId));
    esRef.current = es;

    es.addEventListener("agent.progress", (event) => {
      reconnects.current = 0;
      setConnection("live");
      try {
        mergeEvent(JSON.parse((event as MessageEvent).data) as BackendWorkflowEvent);
      } catch {
        /* skip */
      }
    });

    es.addEventListener("run.completed", () => {
      statusRef.current = "completed";
      void refreshState();
      closeStream();
      setConnection("closed");
    });

    es.addEventListener("heartbeat", () => setConnection("live"));

    es.onerror = () => {
      closeStream();
      if (TERMINAL.has(statusRef.current)) {
        setConnection("closed");
        return;
      }
      if (reconnects.current >= MAX_RECONNECT_ATTEMPTS) {
        setStreamError("Live stream disconnected. Showing last known state.");
        setConnection("closed");
        return;
      }
      reconnects.current += 1;
      setConnection("reconnecting");
      const delay = Math.min(15_000, RECONNECT_BASE_MS * reconnects.current);
      window.setTimeout(() => {
        void refreshState().then(connectStream);
      }, delay);
    };
  }, [closeStream, executionId, mergeEvent, refreshState]);

  useEffect(() => {
    if (!executionId) return;
    seenSeq.current.clear();
    reconnects.current = 0;
    let cancelled = false;

    (async () => {
      await refreshState();
      if (!cancelled) connectStream();
    })();

    return () => {
      cancelled = true;
      closeStream();
      setConnection("closed");
    };
  }, [executionId, refreshState, connectStream, closeStream]);

  useEffect(() => {
    if (!executionId || !state) return;
    statusRef.current = state.status;
    if (state.status === "running" && state.has_report) {
      void refreshState();
    }
  }, [executionId, refreshState, state]);

  const live = state ? analysisFromState(state) : null;

  return {
    executionId,
    article: {
      title: state?.article_title ?? article?.title ?? "Article",
      body: state?.article_text ?? article?.body ?? "",
    },
    state,
    live,
    streamError,
    connection,
    errors: state?.errors ?? [],
    refreshState,
  };
}