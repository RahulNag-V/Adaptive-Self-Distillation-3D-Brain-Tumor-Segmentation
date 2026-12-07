import React, { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Activity,
  ArrowDown,
  Brain,
  Check,
  Copy,
  Globe,
  Maximize2,
  Mic,
  Minimize2,
  Plus,
  RefreshCw,
  Send,
  Square,
  X,
} from "lucide-react";
import { useNeuroAssistant } from "../../context/NeuroAssistantContext";
import {
  SPEECH_LANGUAGES,
  useVoiceDictation,
} from "../../hooks/useVoiceDictation";
import type { AudienceLevel, ResponseLanguageCode } from "../../types/chatbot";
import chatbotLauncherIcon from "../../assets/chatbot-launcher-icon.png";
import { RichBlocks } from "./RichBlocks";

export const NeuroChatbot: React.FC = () => {
  const {
    enabled,
    viewMode,
    setViewMode,
    isRouteExcluded,
    isMenuOpen,
    operatingMode,
    activeCaseId,
    messages,
    suggestions,
    isStreaming,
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
  } = useNeuroAssistant();

  const [input, setInput] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [speechLang, setSpeechLang] = useState("en-US");
  const [showVoiceNotice, setShowVoiceNotice] = useState(false);
  const [showScrollToBottom, setShowScrollToBottom] = useState(false);
  const [isLauncherExpanded, setIsLauncherExpanded] = useState(false);
  const isTouchInputRef = useRef(false);
  const prefersReducedMotion = useReducedMotion();
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const contentRef = useRef<HTMLDivElement | null>(null);
  const panelRef = useRef<HTMLElement | null>(null);
  const savedScrollTopRef = useRef<number>(0);
  const openedAtRef = useRef<number>(0);
  const prevViewModeRef = useRef(viewMode);
  const messageRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const lastScrolledUserMsgIdRef = useRef<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);

  const updateScrollButtonVisibility = useCallback(() => {
    const el = scrollContainerRef.current;
    if (!el) {
      setShowScrollToBottom(false);
      return;
    }
    const remaining = el.scrollHeight - el.scrollTop - el.clientHeight;
    setShowScrollToBottom(remaining > 30);
  }, []);

  const scrollToBottom = useCallback(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    const behavior: ScrollBehavior = prefersReduced ? "auto" : "smooth";
    if (typeof el.scrollTo === "function") {
      el.scrollTo({ top: el.scrollHeight, behavior });
    } else {
      el.scrollTop = el.scrollHeight;
    }
    // Re-evaluate immediately (and after smooth scroll settles)
    requestAnimationFrame(updateScrollButtonVisibility);
  }, [updateScrollButtonVisibility]);

  const voice = useVoiceDictation({
    language: speechLang,
    onTranscriptUpdate: (fullText) => setInput(fullText),
  });

  // Scroll ONLY when a new user question is submitted, positioning the question
  // (and the start of the assistant's reply) near the top of the visible area.
  // Never force-scroll during streaming tokens or upon stream completion.
  useEffect(() => {
    const lastUserMsg = [...messages].reverse().find((m) => m.role === "user");
    if (!lastUserMsg || lastUserMsg.id === lastScrolledUserMsgIdRef.current) {
      return;
    }
    lastScrolledUserMsgIdRef.current = lastUserMsg.id;

    const container = scrollContainerRef.current;
    const msgEl = messageRefs.current[lastUserMsg.id];
    if (container && msgEl) {
      const targetTop = Math.max(0, msgEl.offsetTop - container.offsetTop - 12);
      if (typeof container.scrollTo === "function") {
        container.scrollTo({ top: targetTop, behavior: "smooth" });
      } else {
        container.scrollTop = targetTop;
      }
    }
  }, [messages]);

  // Keep scroll-to-bottom button visibility accurate across streaming, resizes, and mode switches
  useEffect(() => {
    if (viewMode === "closed") {
      setShowScrollToBottom(false);
      return;
    }
    const rafId = requestAnimationFrame(updateScrollButtonVisibility);
    const container = scrollContainerRef.current;
    const content = contentRef.current;

    let observer: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined" && (container || content)) {
      observer = new ResizeObserver(() => {
        updateScrollButtonVisibility();
      });
      if (container) observer.observe(container);
      if (content) observer.observe(content);
    }

    window.addEventListener("resize", updateScrollButtonVisibility);
    return () => {
      cancelAnimationFrame(rafId);
      observer?.disconnect();
      window.removeEventListener("resize", updateScrollButtonVisibility);
    };
  }, [messages, isStreaming, viewMode, updateScrollButtonVisibility]);

  useEffect(() => {
    const wasClosed = prevViewModeRef.current === "closed";
    prevViewModeRef.current = viewMode;
    if (viewMode !== "closed") {
      if (wasClosed) {
        openedAtRef.current = Date.now();
        requestAnimationFrame(() => {
          if (scrollContainerRef.current && savedScrollTopRef.current > 0) {
            scrollContainerRef.current.scrollTop = savedScrollTopRef.current;
          }
          updateScrollButtonVisibility();
        });
      }
      setTimeout(() => inputRef.current?.focus(), 120);
    } else if (voice.isListening) {
      voice.stopListening();
    }
  }, [viewMode]);

  useEffect(() => {
    if (viewMode === "closed") return;

    const handleOutsideEvent = (event: Event) => {
      if (Date.now() - openedAtRef.current < 80) return;
      const target = event.target;
      if (!(target instanceof Node)) return;
      if (panelRef.current?.contains(target)) return;
      if (
        target instanceof Element &&
        target.closest(
          "[data-chatbot-portal], [role='listbox'], [role='menu'], [data-radix-popper-content-wrapper]"
        )
      ) {
        return;
      }
      if (scrollContainerRef.current) {
        savedScrollTopRef.current = scrollContainerRef.current.scrollTop;
      }
      if (voice.isListening) {
        voice.stopListening();
      }
      setViewMode("closed");
    };

    document.addEventListener("pointerdown", handleOutsideEvent, true);
    document.addEventListener("mousedown", handleOutsideEvent, true);
    document.addEventListener("touchstart", handleOutsideEvent, true);
    return () => {
      document.removeEventListener("pointerdown", handleOutsideEvent, true);
      document.removeEventListener("mousedown", handleOutsideEvent, true);
      document.removeEventListener("touchstart", handleOutsideEvent, true);
    };
  }, [viewMode, setViewMode, voice.isListening, voice.stopListening]);

  useEffect(() => {
    if ((isRouteExcluded || isMenuOpen) && voice.isListening) {
      voice.stopListening();
    }
  }, [isRouteExcluded, isMenuOpen]);

  // Auto-resize textarea cleanly without showing vertical scrollbar arrows on single-line input
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    const nextHeight = Math.min(el.scrollHeight, 112);
    el.style.height = `${nextHeight}px`;
    el.style.overflowY = el.scrollHeight > 112 ? "auto" : "hidden";
  }, [input, viewMode]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && viewMode !== "closed") {
        const active = document.activeElement;
        if (
          active instanceof Element &&
          active.closest("[data-chatbot-portal], [role='listbox'], [role='menu']")
        ) {
          return;
        }
        if (scrollContainerRef.current) {
          savedScrollTopRef.current = scrollContainerRef.current.scrollTop;
        }
        setViewMode(viewMode === "fullscreen" ? "panel" : "closed");
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [viewMode, setViewMode]);

  if (!enabled || isRouteExcluded || isMenuOpen) {
    return null;
  }

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!input.trim() || isStreaming) return;
    if (voice.isListening) {
      voice.stopListening();
    }
    const text = input;
    setInput("");
    await sendMessage(text);
  };

  const handleToggleMic = async () => {
    if (voice.isListening) {
      voice.stopListening();
      inputRef.current?.focus();
    } else {
      setShowVoiceNotice(true);
      await voice.startListening(input);
    }
  };

  const formatDuration = (secs: number) => {
    const m = Math.floor(secs / 60)
      .toString()
      .padStart(2, "0");
    const s = (secs % 60).toString().padStart(2, "0");
    return `${m}:${s}`;
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Clipboard API unavailable
    }
  };

  const isReportMode = operatingMode === "patient_report";

  return (
    <>
      {/* 1. Floating Bottom-Right Launcher */}
      {viewMode === "closed" && (
        <button
          type="button"
          aria-label="Open Neuro AI Assistant"
          data-expanded={isLauncherExpanded ? "true" : "false"}
          onPointerDown={(e) => {
            isTouchInputRef.current = e.pointerType === "touch";
          }}
          onTouchStart={() => {
            isTouchInputRef.current = true;
          }}
          onPointerMove={(e) => {
            if (e.pointerType === "mouse") isTouchInputRef.current = false;
          }}
          onMouseEnter={() => {
            if (!isTouchInputRef.current) setIsLauncherExpanded(true);
          }}
          onMouseLeave={() => {
            setIsLauncherExpanded(false);
          }}
          onFocus={() => {
            if (!isTouchInputRef.current) setIsLauncherExpanded(true);
          }}
          onBlur={() => {
            setIsLauncherExpanded(false);
          }}
          onClick={() => {
            setIsLauncherExpanded(false);
            setViewMode("panel");
          }}
          className={`print:hidden fixed right-6 bottom-[73px] z-50 flex h-[52px] items-center overflow-hidden rounded-full border border-[#148F84]/30 bg-[#0F766E] text-sm font-semibold text-white shadow-[0_6px_18px_rgba(15,118,110,0.22)] transition-[width,background-color,box-shadow] duration-[450ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none hover:bg-[#0B5D56] focus:outline-none focus:ring-2 focus:ring-[#0F766E] focus:ring-offset-2 ${
            isLauncherExpanded ? "w-[210px]" : "w-[52px]"
          }`}
        >
          <span className="flex h-[52px] w-[52px] shrink-0 items-center justify-center p-2">
            <img
              src={chatbotLauncherIcon}
              alt=""
              aria-hidden="true"
              className="pointer-events-none h-7 w-7 select-none object-contain"
            />
          </span>
          <span
            aria-hidden={!isLauncherExpanded}
            className={`shrink-0 whitespace-nowrap pr-4 transition-[opacity,transform] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none ${
              isLauncherExpanded
                ? "translate-x-0 opacity-100 duration-300 delay-100"
                : "translate-x-2 opacity-0 duration-200 delay-0"
            }`}
          >
            Neuro AI Assistant
          </span>
        </button>
      )}

      {/* 2 & 3. Expandable Panel or Full-Screen Modal */}
      <AnimatePresence>
        {viewMode !== "closed" && (
          <motion.section
            ref={panelRef}
            role="dialog"
            aria-label="Neuro AI Assistant Chat"
            initial={{ opacity: 0, y: 12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.96 }}
            transition={
              prefersReducedMotion
                ? { duration: 0 }
                : { duration: 0.35, ease: [0.22, 1, 0.36, 1] }
            }
            className={
              viewMode === "fullscreen"
                ? "print:hidden fixed inset-3 z-50 flex flex-col overflow-hidden rounded-2xl border border-[#CBE6DF] bg-white shadow-2xl sm:inset-6"
                : "print:hidden fixed right-3 bottom-3 z-50 flex h-[min(640px,85vh)] w-[min(430px,calc(100vw-24px))] flex-col overflow-hidden rounded-2xl border border-[#CBE6DF] bg-white shadow-2xl sm:right-5 sm:bottom-5"
            }
          >
            {/* Header */}
            <header className="flex items-center justify-between border-b border-[#D9EDE7] bg-[#F4FBF8] px-4 py-3">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F766E]/10 border border-[#0F766E]/25 p-1">
                  <img
                    src="/nrai-logo.png"
                    alt="Neuro Resonence AI"
                    className="h-7 w-7 object-contain"
                  />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-sm font-bold text-[#0B1F2A]">
                      Neuro AI Assistant
                    </h2>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        isReportMode
                          ? "bg-[#DCF3EC] text-[#0B4F4A]"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {isReportMode ? "Patient Report Mode" : "Brain Knowledge Mode"}
                    </span>
                  </div>
                  <div className="mt-0.5 flex items-center gap-2 text-[11px] text-slate-500">
                    {activeCaseId ? (
                      <span>Active Case: {activeCaseId}</span>
                    ) : (
                      <span>General Neuroscience &amp; MRI Education</span>
                    )}
                    <span
                      data-testid="service-status-badge"
                      className={`inline-flex items-center gap-1 rounded px-1.5 py-0.2 text-[10px] font-medium ${
                        serviceStatus === "online"
                          ? "bg-emerald-50 text-emerald-700"
                          : serviceStatus === "limited"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-rose-100 text-rose-800"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          serviceStatus === "online"
                            ? "bg-emerald-500"
                            : serviceStatus === "limited"
                            ? "bg-amber-500"
                            : "bg-rose-500"
                        }`}
                      />
                      {serviceStatus === "online"
                        ? "Online"
                        : serviceStatus === "limited"
                        ? "Limited Mode"
                        : "Temporarily Unavailable"}
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1">
                <button
                  type="button"
                  title="New Chat"
                  aria-label="New Chat"
                  onClick={newChat}
                  className="rounded-lg p-1.5 text-slate-600 transition hover:bg-[#E1F3EE] hover:text-[#0B4F4A]"
                >
                  <Plus className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  title={
                    viewMode === "fullscreen" ? "Exit Full Screen" : "Maximize"
                  }
                  aria-label={
                    viewMode === "fullscreen" ? "Exit Full Screen" : "Maximize"
                  }
                  onClick={() =>
                    setViewMode(
                      viewMode === "fullscreen" ? "panel" : "fullscreen"
                    )
                  }
                  className="rounded-lg p-1.5 text-slate-600 transition hover:bg-[#E1F3EE] hover:text-[#0B4F4A]"
                >
                  {viewMode === "fullscreen" ? (
                    <Minimize2 className="h-4 w-4" />
                  ) : (
                    <Maximize2 className="h-4 w-4" />
                  )}
                </button>
                <button
                  type="button"
                  title="Minimize"
                  aria-label="Minimize Chatbot"
                  onClick={() => setViewMode("closed")}
                  className="rounded-lg p-1.5 text-slate-600 transition hover:bg-[#E1F3EE] hover:text-[#0B4F4A]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </header>

            {/* Audience Level & 4-Language Response Selector Bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EDF6F3] bg-white px-4 py-1.5 text-[11px] text-slate-600">
              <div className="flex items-center gap-1.5">
                <Activity className="h-3.5 w-3.5 text-[#0F766E]" />
                <select
                  aria-label="Explanation style"
                  value={audienceLevel}
                  onChange={(e) =>
                    setAudienceLevel(e.target.value as AudienceLevel)
                  }
                  className="rounded-md border border-[#CBE6DF] bg-[#F4FBF8] px-2 py-0.5 text-[11px] font-medium text-[#0B1F2A] focus:outline-none"
                >
                  <option value="auto">Adaptive (Auto)</option>
                  <option value="simple">Simple Language</option>
                  <option value="educational">Student / Educational</option>
                  <option value="technical">Research / Technical</option>
                  <option value="clinical_terminology">
                    Detailed Terminology
                  </option>
                </select>
              </div>
              <div className="flex items-center gap-1.5">
                <Globe className="h-3.5 w-3.5 text-[#0F766E]" />
                <select
                  aria-label="Response language"
                  value={responseLanguage}
                  onChange={(e) =>
                    setResponseLanguage(e.target.value as ResponseLanguageCode)
                  }
                  className="rounded-md border border-[#CBE6DF] bg-[#F4FBF8] px-2 py-0.5 text-[11px] font-medium text-[#0B1F2A] focus:outline-none"
                >
                  <option value="en">English</option>
                  <option value="kn">ಕನ್ನಡ — Kannada</option>
                  <option value="ta">தமிழ் — Tamil</option>
                  <option value="te">తెలుగు — Telugu</option>
                </select>
              </div>
            </div>

            {/* Messages Area Wrapper (keeps floating scroll button outside scroll clipping) */}
            <div className="relative flex min-h-0 flex-1 flex-col">
              <div
                ref={scrollContainerRef}
                onScroll={() => {
                  if (scrollContainerRef.current) {
                    savedScrollTopRef.current = scrollContainerRef.current.scrollTop;
                  }
                  updateScrollButtonVisibility();
                }}
                data-testid="chat-scroll-container"
                style={{ overflowAnchor: "none" }}
                className="neuro-scrollbar flex-1 overflow-y-auto px-4 py-4"
              >
                <div ref={contentRef} className="space-y-4">
                  {messages.map((msg, index) => {
                    const isUser = msg.role === "user";
                    const isLastAssistant =
                      !isUser && index === messages.length - 1 && index > 0;
                    return (
                      <div
                        key={msg.id}
                        ref={(el) => {
                          messageRefs.current[msg.id] = el;
                        }}
                        data-msg-id={msg.id}
                        className={`flex flex-col ${
                          isUser ? "items-end" : "items-start"
                        }`}
                      >
                    <div
                      className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                        isUser
                          ? "bg-[#0F766E] text-white"
                          : msg.isError
                          ? "border border-red-200 bg-red-50 text-red-900"
                          : "border border-[#E1F0EB] bg-[#F9FCFB] text-[#0B1F2A]"
                      }`}
                    >
                      {msg.isStreaming && !msg.content ? (
                        <div className="flex items-center gap-1.5 py-1 text-xs text-[#0F766E]">
                          <span className="h-2 w-2 animate-bounce rounded-full bg-[#0F766E]" />
                          <span
                            className="h-2 w-2 animate-bounce rounded-full bg-[#0F766E]"
                            style={{ animationDelay: "120ms" }}
                          />
                          <span
                            className="h-2 w-2 animate-bounce rounded-full bg-[#0F766E]"
                            style={{ animationDelay: "240ms" }}
                          />
                          <span className="ml-1">Analyzing safely...</span>
                        </div>
                      ) : isUser ? (
                        <p className="whitespace-pre-wrap">{msg.content}</p>
                      ) : (
                        <div className="prose prose-sm max-w-none prose-headings:text-[#0B1F2A] prose-p:my-1.5 prose-ul:my-1.5 prose-li:my-0.5">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {msg.content}
                          </ReactMarkdown>
                        </div>
                      )}

                      {!isUser && (
                        <RichBlocks
                          blocks={msg.blocks}
                          citations={msg.citations}
                          onNavigate={handleNavigate}
                        />
                      )}

                      {!isUser && msg.disclaimer && (
                        <p className="mt-2.5 border-t border-[#E1F0EB] pt-2 text-[11px] text-slate-500">
                          {msg.disclaimer}
                        </p>
                      )}
                    </div>

                    {/* Message Action Bar */}
                    {!isUser && !msg.isStreaming && msg.content && (
                      <div className="mt-1 flex items-center gap-2 px-1 text-[11px] text-slate-400">
                        <button
                          type="button"
                          onClick={() => handleCopy(msg.id, msg.content)}
                          className="inline-flex items-center gap-1 hover:text-[#0F766E]"
                        >
                          {copiedId === msg.id ? (
                            <>
                              <Check className="h-3 w-3 text-emerald-600" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3 w-3" />
                              Copy
                            </>
                          )}
                        </button>
                        {isLastAssistant && (
                          <button
                            type="button"
                            onClick={regenerateLast}
                            className="inline-flex items-center gap-1 hover:text-[#0F766E]"
                          >
                            <RefreshCw className="h-3 w-3" />
                            {msg.isError ? "Retry" : "Regenerate"}
                          </button>
                        )}
                        {isLastAssistant && msg.truncated && !msg.isStreaming && (
                          <button
                            type="button"
                            onClick={() =>
                              sendMessage(
                                "Continue generating from where you stopped."
                              )
                            }
                            className="inline-flex items-center gap-1 rounded-md border border-[#CBE6DF] bg-[#F4FBF8] px-2 py-0.5 font-medium text-[#0F766E] hover:bg-[#DCF3EC]"
                          >
                            Continue generating
                          </button>
                        )}
                      </div>
                    )}

                    {/* Suggested Follow-ups */}
                    {!isUser &&
                      !msg.isStreaming &&
                      index === messages.length - 1 &&
                      (msg.suggested_followups?.length || suggestions.length) >
                        0 && (
                        <div className="mt-2.5 flex flex-wrap gap-1.5">
                          {(
                            msg.suggested_followups ||
                            suggestions
                          )
                            .slice(0, 4)
                            .map((q) => (
                              <button
                                key={q}
                                type="button"
                                onClick={() => sendMessage(q)}
                                className="rounded-full border border-[#C6E6DD] bg-[#F4FBF8] px-2.5 py-1 text-left text-[11px] font-medium text-[#0B4F4A] transition hover:bg-[#DCF3EC]"
                              >
                                {q}
                              </button>
                            ))}
                        </div>
                      )}
                  </div>
                );
              })}
                </div>
              </div>

              {/* Floating Scroll-to-Bottom Button */}
              <AnimatePresence>
                {showScrollToBottom && (
                  <motion.button
                    type="button"
                    aria-label="Jump to latest message"
                    title="Jump to latest message"
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 6 }}
                    transition={{ duration: 0.15 }}
                    onClick={scrollToBottom}
                    className="absolute bottom-4 left-1/2 z-20 flex h-9 w-9 -translate-x-1/2 items-center justify-center rounded-full border border-[#CBE6DF] bg-white/95 text-[#0F766E] shadow-md backdrop-blur-xs transition hover:bg-[#E6F6F2] hover:text-[#0B4F4A] active:scale-95 focus:outline-none focus:ring-2 focus:ring-[#0F766E]/40"
                  >
                    <ArrowDown className="h-[18px] w-[18px]" />
                  </motion.button>
                )}
              </AnimatePresence>
            </div>

            {/* Input Footer */}
            <form
              onSubmit={handleSubmit}
              className="border-t border-[#D9EDE7] bg-white p-3"
            >
              {/* Active Recording Status Bar */}
              {voice.isListening && (
                <div
                  role="status"
                  aria-live="polite"
                  className="mb-2 flex items-center justify-between rounded-xl border border-[#B8E2D6] bg-[#EBF8F4] px-3 py-1.5 text-xs text-[#0B4F4A]"
                >
                  <div className="flex items-center gap-2">
                    <span className="h-2 w-2 animate-pulse rounded-full bg-rose-500" />
                    <span className="font-semibold">Listening...</span>
                    <span className="font-mono text-[11px] text-slate-600">
                      {formatDuration(voice.durationSeconds)}
                    </span>
                    {/* Real-audio-level waveform */}
                    <div
                      aria-hidden="true"
                      className="flex h-4 items-center gap-0.5 pl-1"
                    >
                      {voice.audioLevels.map((lvl, i) => (
                        <span
                          key={i}
                          className="w-1 rounded-full bg-[#0F766E] transition-all duration-75"
                          style={{ height: `${Math.round(lvl * 16)}px` }}
                        />
                      ))}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={voice.stopListening}
                      className="rounded-md bg-[#0F766E] px-2 py-0.5 text-[11px] font-medium text-white hover:bg-[#0B5D56]"
                    >
                      Stop
                    </button>
                    <button
                      type="button"
                      aria-label="Cancel voice recording"
                      onClick={voice.cancelListening}
                      className="rounded-md border border-[#CBE6DF] bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {/* Voice Error Message */}
              {voice.errorMessage && (
                <div
                  role="alert"
                  className="mb-2 flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-900"
                >
                  <span>{voice.errorMessage}</span>
                  <button
                    type="button"
                    aria-label="Dismiss voice error"
                    onClick={voice.clearError}
                    className="shrink-0 text-amber-700 hover:text-amber-950"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}

              {/* Privacy Disclosure when Dictation Used */}
              {showVoiceNotice && !voice.errorMessage && (
                <p className="mb-1.5 text-[10px] leading-snug text-slate-500">
                  Dictation uses your browser&apos;s speech service (audio is not stored or sent to Gemini/Groq). Avoid dictating confidential patient identifiers.
                </p>
              )}

              {/* Composer Box */}
              <div className="flex items-end gap-1.5 rounded-xl border border-[#CBE6DF] bg-[#F9FCFB] px-3 py-2 focus-within:border-[#0F766E] focus-within:ring-1 focus-within:ring-[#0F766E]">
                <textarea
                  ref={inputRef}
                  rows={1}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleSubmit();
                    }
                  }}
                  placeholder={
                    voice.isListening
                      ? "Listening... speak clearly, then edit or send"
                      : isReportMode
                      ? "Ask about your MRI report, measurements, or brain anatomy..."
                      : "Ask about brain anatomy, tumors, MRI sequences..."
                  }
                  className="max-h-28 flex-1 resize-none overflow-hidden bg-transparent text-sm leading-5 text-[#0B1F2A] placeholder:text-slate-400 focus:outline-none"
                />

                <div className="flex shrink-0 items-center gap-1">
                  <button
                    type="button"
                    aria-label={
                      voice.isListening
                        ? "Stop voice dictation"
                        : "Start voice dictation"
                    }
                    title={
                      voice.isSupported
                        ? voice.isListening
                          ? "Stop voice dictation"
                          : "Voice dictation"
                        : "Voice dictation unavailable in this browser"
                    }
                    onClick={handleToggleMic}
                    disabled={isStreaming}
                    className={`relative flex h-8 w-8 items-center justify-center rounded-lg transition focus:outline-none focus:ring-2 focus:ring-[#0F766E]/40 ${
                      voice.isListening
                        ? "bg-rose-50 text-rose-600 ring-2 ring-rose-300"
                        : "text-[#0F766E] hover:bg-[#E1F3EE]"
                    } disabled:cursor-not-allowed disabled:opacity-40`}
                  >
                    {voice.isListening && (
                      <span className="absolute inset-0 animate-ping rounded-lg bg-rose-400/25" />
                    )}
                    <Mic className="relative h-4 w-4" />
                  </button>

                  {isStreaming ? (
                    <button
                      type="button"
                      aria-label="Stop response generation"
                      onClick={stopStreaming}
                      className="flex h-8 w-8 items-center justify-center rounded-lg bg-rose-600 text-white transition hover:bg-rose-700"
                    >
                      <Square className="h-3.5 w-3.5 fill-current" />
                    </button>
                  ) : (
                    input.trim().length > 0 && (
                      <button
                        type="submit"
                        aria-label="Send message"
                        className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0F766E] text-white transition hover:bg-[#0B5D56]"
                      >
                        <Send className="h-3.5 w-3.5" />
                      </button>
                    )
                  )}
                </div>
              </div>

              {/* Footer Meta + Speech Language Selector */}
              <div className="mt-1.5 flex items-center justify-between gap-2 text-[10px] text-slate-400">
                <span>
                  Read-only educational &amp; report explanation assistant.
                </span>
                <div className="flex items-center gap-1.5">
                  <Globe className="h-3 w-3 text-[#0F766E]" />
                  <select
                    aria-label="Voice dictation language"
                    value={speechLang}
                    disabled={voice.isListening}
                    onChange={(e) => setSpeechLang(e.target.value)}
                    className="rounded border border-[#D4EBE4] bg-[#F4FBF8] px-1.5 py-0.5 text-[10px] font-medium text-[#0B4F4A] focus:outline-none disabled:opacity-50"
                  >
                    {SPEECH_LANGUAGES.map((l) => (
                      <option key={l.code} value={l.code}>
                        {l.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </form>
          </motion.section>
        )}
      </AnimatePresence>
    </>
  );
};
