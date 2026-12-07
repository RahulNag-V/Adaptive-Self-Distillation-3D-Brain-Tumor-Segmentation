import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  ChatbotApiError,
  fetchAssistantReadiness,
  fetchSuggestions,
  resetChatSession,
  signoutSessions,
  streamChatMessage,
  type AuthHeadersOptions,
} from "../services/chatbotApi";
import type {
  AudienceLevel,
  ChatMessage,
  NeuroNavigationEvent,
  OperatingMode,
  ProviderName,
  ResponseLanguageCode,
  ServiceStatus,
} from "../types/chatbot";

export type WidgetViewMode = "closed" | "panel" | "fullscreen";

interface NeuroAssistantContextValue {
  enabled: boolean;
  viewMode: WidgetViewMode;
  setViewMode: (mode: WidgetViewMode) => void;
  currentRoute: string;
  isRouteExcluded: boolean;
  isMenuOpen: boolean;
  setIsMenuOpen: (open: boolean) => void;
  operatingMode: OperatingMode;
  activeCaseId: string | null;
  messages: ChatMessage[];
  suggestions: string[];
  isStreaming: boolean;
  activeProvider: ProviderName | null;
  fallbackActive: boolean;
  serviceStatus: ServiceStatus;
  responseLanguage: ResponseLanguageCode;
  setResponseLanguage: (lang: ResponseLanguageCode) => void;
  audienceLevel: AudienceLevel;
  setAudienceLevel: (level: AudienceLevel) => void;
  sendMessage: (text: string) => Promise<void>;
  stopStreaming: () => void;
  regenerateLast: () => Promise<void>;
  newChat: () => Promise<void>;
  handleNavigate: (event: NeuroNavigationEvent) => void;
}

const NeuroAssistantContext = createContext<NeuroAssistantContextValue | null>(
  null
);

interface ProviderProps {
  children: React.ReactNode;
  enabled?: boolean;
  currentRoute: string;
  excludedRoutes?: string[];
  activeCaseId?: string | null;
  auth?: AuthHeadersOptions;
  onNavigate?: (event: NeuroNavigationEvent) => void;
}

export const NeuroAssistantProvider: React.FC<ProviderProps> = ({
  children,
  enabled = import.meta.env.VITE_NEURO_ASSISTANT_ENABLED !== "false",
  currentRoute,
  excludedRoutes,
  activeCaseId = null,
  auth,
  onNavigate,
}) => {
  const [viewMode, setViewMode] = useState<WidgetViewMode>("closed");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [operatingMode, setOperatingMode] =
    useState<OperatingMode>("brain_knowledge");
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeProvider, setActiveProvider] = useState<ProviderName | null>(
    null
  );
  const [fallbackActive, setFallbackActive] = useState(false);
  const [serviceStatus, setServiceStatus] = useState<ServiceStatus>("limited");
  const [responseLanguage, setResponseLanguage] =
    useState<ResponseLanguageCode>("en");
  const [audienceLevel, setAudienceLevel] = useState<AudienceLevel>("auto");
  const [isMenuOpen, setIsMenuOpen] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const initializedKeyRef = useRef<string>("");
  const lastUserPromptRef = useRef<string>("");
  const contextEpochRef = useRef<number>(0);
  const sessionIdRef = useRef<string | null>(null);

  const resolvedExclusions = useMemo(() => {
    if (excludedRoutes) return excludedRoutes;
    const raw =
      import.meta.env.VITE_EXCLUDED_ROUTES || "overview,viewer";
    return raw
      .split(",")
      .map((r: string) => r.trim())
      .filter(Boolean);
  }, [excludedRoutes]);

  const isRouteExcluded = resolvedExclusions.includes(currentRoute);

  const authKey = auth?.userId || auth?.token || auth?.devUserId || "guest";

  // Check backend readiness on mount, when opened, and poll for recovery when unavailable
  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    const checkHealth = () => {
      fetchAssistantReadiness().then((res) => {
        if (!cancelled) {
          setServiceStatus(res.status);
        }
      });
    };
    checkHealth();
    const intervalMs = serviceStatus === "unavailable" ? 8000 : 60000;
    const timer = setInterval(checkHealth, intervalMs);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [enabled, viewMode, serviceStatus]);

  // Clear previous patient context whenever active case or auth user changes
  useEffect(() => {
    contextEpochRef.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
    const prevSessionId = sessionIdRef.current;
    sessionIdRef.current = null;
    setIsStreaming(false);
    setSessionId(null);
    setMessages([]);
    setSuggestions([]);
    setOperatingMode("brain_knowledge");
    setActiveProvider(null);
    setFallbackActive(false);
    initializedKeyRef.current = "";
    lastUserPromptRef.current = "";

    if (authKey === "guest") {
      signoutSessions(auth).catch(() => {});
    } else if (prevSessionId) {
      resetChatSession(prevSessionId, auth).catch(() => {});
    }
  }, [activeCaseId, authKey]);

  // Load context-aware first-time greeting & suggestions once per session/case when opened
  useEffect(() => {
    if (!enabled || viewMode === "closed") return;
    const contextKey = `${authKey}:${activeCaseId || "none"}`;
    if (initializedKeyRef.current === contextKey && messages.length > 0) {
      return;
    }

    let cancelled = false;
    const requestEpoch = contextEpochRef.current;
    fetchSuggestions(activeCaseId, auth)
      .then((res) => {
        if (cancelled || contextEpochRef.current !== requestEpoch) return;
        setOperatingMode(res.mode);
        setSuggestions(res.suggestions);
        if (initializedKeyRef.current !== contextKey) {
          initializedKeyRef.current = contextKey;
          setMessages((prev) => {
            const greetingId = `greeting-${contextKey}`;
            if (prev.some((m) => m.id === greetingId)) return prev;
            return [
              {
                id: greetingId,
                role: "assistant",
                content: res.greeting,
                mode: res.mode,
                suggested_followups: Array.from(new Set(res.suggestions)),
              },
            ];
          });
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ChatbotApiError && err.kind === "network_error") {
          setServiceStatus("unavailable");
        }
        const fallbackGreeting =
          "Hello! Welcome to Neuro AI Assistant. I can help you understand the human brain, brain tumors, MRI technology, and how to use Neuro Resonence AI.";
        setOperatingMode("brain_knowledge");
        if (initializedKeyRef.current !== contextKey) {
          initializedKeyRef.current = contextKey;
          setMessages((prev) => {
            const greetingId = `greeting-${contextKey}`;
            if (prev.some((m) => m.id === greetingId)) return prev;
            return [
              {
                id: greetingId,
                role: "assistant",
                content: fallbackGreeting,
                mode: "brain_knowledge",
              },
            ];
          });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [enabled, viewMode, activeCaseId, authKey, auth, messages.length]);

  const stopStreaming = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
    setMessages((prev) =>
      prev.map((m) => (m.isStreaming ? { ...m, isStreaming: false } : m))
    );
  }, []);

  const sendMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || isStreaming) return;

      lastUserPromptRef.current = trimmed;
      const userMsg: ChatMessage = {
        id: `user-${Date.now()}`,
        role: "user",
        content: trimmed,
      };
      const assistantId = `assistant-${Date.now()}`;
      const placeholderMsg: ChatMessage = {
        id: assistantId,
        role: "assistant",
        content: "",
        isStreaming: true,
      };

      setMessages((prev) => [...prev, userMsg, placeholderMsg]);
      setIsStreaming(true);

      const controller = new AbortController();
      abortRef.current = controller;
      const requestEpoch = contextEpochRef.current;

      try {
        await streamChatMessage({
          sessionId,
          caseId: activeCaseId,
          message: trimmed,
          audienceLevel,
          preferredLanguage: responseLanguage,
          auth,
          signal: controller.signal,
          onMeta: (meta) => {
            if (contextEpochRef.current !== requestEpoch) return;
            sessionIdRef.current = meta.session_id;
            setSessionId(meta.session_id);
            setOperatingMode(meta.mode);
            setActiveProvider(meta.provider as ProviderName);
            setFallbackActive(meta.fallback_active);
          },
          onToken: (chunk) => {
            if (contextEpochRef.current !== requestEpoch) return;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + chunk } : m
              )
            );
          },
          onDone: (finalResp) => {
            if (contextEpochRef.current !== requestEpoch) return;
            sessionIdRef.current = finalResp.session_id;
            setSessionId(finalResp.session_id);
            setOperatingMode(finalResp.mode);
            setActiveProvider(finalResp.provider);
            setFallbackActive(finalResp.fallback_active);
            if (finalResp.service_status) {
              setServiceStatus(finalResp.service_status);
            } else {
              setServiceStatus(
                finalResp.provider === "local_fallback" ? "limited" : "online"
              );
            }
            if (
              finalResp.language_persisted &&
              (finalResp.language === "en" ||
                finalResp.language === "kn" ||
                finalResp.language === "ta" ||
                finalResp.language === "te")
            ) {
              setResponseLanguage(finalResp.language);
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      content: finalResp.answer_markdown,
                      mode: finalResp.mode,
                      provider: finalResp.provider,
                      fallback_active: finalResp.fallback_active,
                      blocks: finalResp.blocks,
                      citations: finalResp.citations,
                      suggested_followups: finalResp.suggested_followups,
                      disclaimer: finalResp.disclaimer,
                      uncertainty_flags: finalResp.uncertainty_flags,
                      truncated: finalResp.truncated,
                      isStreaming: false,
                    }
                  : m
              )
            );
          },
        });
      } catch (err: any) {
        if (err?.name === "AbortError") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: m.content || "_Response generation stopped._",
                    isStreaming: false,
                  }
                : m
            )
          );
        } else {
          let errorText =
            "Unable to reach the Neuro AI Assistant backend. Please check your connection and try again.";
          if (err instanceof ChatbotApiError) {
            if (err.kind === "network_error") {
              setServiceStatus("unavailable");
              errorText = err.message;
            } else {
              // Backend IS reachable; do not mark service unavailable for auth/report/rate errors
              errorText = err.message;
            }
          } else {
            setServiceStatus("unavailable");
          }
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: errorText,
                    isError: true,
                    isStreaming: false,
                  }
                : m
            )
          );
        }
      } finally {
        setIsStreaming(false);
        abortRef.current = null;
      }
    },
    [isStreaming, sessionId, activeCaseId, audienceLevel, auth]
  );

  const regenerateLast = useCallback(async () => {
    if (!lastUserPromptRef.current || isStreaming) return;
    await sendMessage(lastUserPromptRef.current);
  }, [isStreaming, sendMessage]);

  const newChat = useCallback(async () => {
    stopStreaming();
    if (sessionId) {
      await resetChatSession(sessionId, activeCaseId, auth).catch(() => {});
    }
    initializedKeyRef.current = "";
    setMessages([]);
    setActiveProvider(null);
    setFallbackActive(false);
    setServiceStatus("online");
    setResponseLanguage("en");
  }, [stopStreaming, sessionId, activeCaseId, auth]);

  const handleNavigate = useCallback(
    (event: NeuroNavigationEvent) => {
      onNavigate?.(event);
    },
    [onNavigate]
  );

  const value: NeuroAssistantContextValue = {
    enabled,
    viewMode,
    setViewMode,
    currentRoute,
    isRouteExcluded,
    isMenuOpen,
    setIsMenuOpen,
    operatingMode,
    activeCaseId,
    messages,
    suggestions,
    isStreaming,
    activeProvider,
    fallbackActive,
    serviceStatus,
    responseLanguage,
    setResponseLanguage,
    audienceLevel,
    setAudienceLevel,
    sendMessage,
    stopStreaming,
    regenerateLast,
    newChat,
    handleNavigate,
  };

  return (
    <NeuroAssistantContext.Provider value={value}>
      {children}
    </NeuroAssistantContext.Provider>
  );
};

export function useNeuroAssistant(): NeuroAssistantContextValue {
  const ctx = useContext(NeuroAssistantContext);
  if (!ctx) {
    throw new Error(
      "useNeuroAssistant must be used inside NeuroAssistantProvider"
    );
  }
  return ctx;
}
