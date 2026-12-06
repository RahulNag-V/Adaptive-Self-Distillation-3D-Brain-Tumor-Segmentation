import { useCallback, useEffect, useRef, useState } from "react";

export type VoiceErrorCode =
  | "unsupported"
  | "permission_denied"
  | "no_microphone"
  | "network"
  | "recognition_error"
  | null;

export interface SpeechLanguageOption {
  code: string;
  label: string;
}

export const SPEECH_LANGUAGES: SpeechLanguageOption[] = [
  { code: "en-US", label: "English" },
  { code: "kn-IN", label: "ಕನ್ನಡ (Kannada)" },
  { code: "hi-IN", label: "हिन्दी (Hindi)" },
  { code: "ta-IN", label: "தமிழ் (Tamil)" },
  { code: "te-IN", label: "తెలుగు (Telugu)" },
];

interface UseVoiceDictationOptions {
  language: string;
  onTranscriptUpdate: (fullText: string) => void;
}

export interface UseVoiceDictationResult {
  isSupported: boolean;
  isListening: boolean;
  durationSeconds: number;
  audioLevels: number[];
  error: VoiceErrorCode;
  errorMessage: string | null;
  startListening: (initialText: string) => Promise<void>;
  stopListening: () => void;
  cancelListening: () => void;
  clearError: () => void;
}

function getSpeechRecognitionCtor(): any {
  if (typeof window === "undefined") return null;
  return (
    (window as any).SpeechRecognition ||
    (window as any).webkitSpeechRecognition ||
    null
  );
}

const DEFAULT_LEVELS = [0.15, 0.2, 0.15, 0.2, 0.15];

export function useVoiceDictation({
  language,
  onTranscriptUpdate,
}: UseVoiceDictationOptions): UseVoiceDictationResult {
  const isSupported = Boolean(getSpeechRecognitionCtor());
  const [isListening, setIsListening] = useState(false);
  const [durationSeconds, setDurationSeconds] = useState(0);
  const [audioLevels, setAudioLevels] = useState<number[]>(DEFAULT_LEVELS);
  const [error, setError] = useState<VoiceErrorCode>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const recognitionRef = useRef<any>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);
  const baseTextRef = useRef<string>("");
  const finalTranscriptRef = useRef<string>("");
  const cancelledRef = useRef<boolean>(false);

  const cleanupResources = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onresult = null;
        recognitionRef.current.onerror = null;
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
      } catch {
        // Ignore stop errors if already ended
      }
      recognitionRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setAudioLevels(DEFAULT_LEVELS);
    setIsListening(false);
  }, []);

  useEffect(() => {
    return () => {
      cleanupResources();
    };
  }, [cleanupResources]);

  const clearError = useCallback(() => {
    setError(null);
    setErrorMessage(null);
  }, []);

  const stopListening = useCallback(() => {
    cancelledRef.current = false;
    cleanupResources();
  }, [cleanupResources]);

  const cancelListening = useCallback(() => {
    cancelledRef.current = true;
    onTranscriptUpdate(baseTextRef.current);
    cleanupResources();
  }, [cleanupResources, onTranscriptUpdate]);

  const startListening = useCallback(
    async (initialText: string) => {
      clearError();
      const SpeechRecognitionCtor = getSpeechRecognitionCtor();
      if (!SpeechRecognitionCtor) {
        setError("unsupported");
        setErrorMessage(
          "Voice dictation is not supported in this browser. You can continue typing normally."
        );
        return;
      }

      cancelledRef.current = false;
      baseTextRef.current = initialText.trim();
      finalTranscriptRef.current = "";
      setDurationSeconds(0);

      // 1. Explicitly request microphone permission & capture real audio levels
      if (navigator.mediaDevices?.getUserMedia) {
        try {
          const stream = await navigator.mediaDevices.getUserMedia({
            audio: true,
          });
          streamRef.current = stream;

          const AudioCtx =
            window.AudioContext || (window as any).webkitAudioContext;
          if (AudioCtx) {
            const ctx = new AudioCtx();
            audioCtxRef.current = ctx;
            const source = ctx.createMediaStreamSource(stream);
            const analyser = ctx.createAnalyser();
            analyser.fftSize = 32;
            source.connect(analyser);
            const data = new Uint8Array(analyser.frequencyBinCount);

            const sampleLevels = () => {
              analyser.getByteFrequencyData(data);
              const bars = [1, 2, 3, 4, 5].map((idx) => {
                const raw = data[idx] ?? 0;
                return Math.max(0.15, Math.min(1, raw / 180));
              });
              setAudioLevels(bars);
              rafRef.current = requestAnimationFrame(sampleLevels);
            };
            rafRef.current = requestAnimationFrame(sampleLevels);
          }
        } catch (err: any) {
          const name = err?.name || "";
          if (name === "NotAllowedError" || name === "PermissionDeniedError") {
            setError("permission_denied");
            setErrorMessage(
              "Microphone permission was denied. Please allow microphone access in your browser settings or type your message."
            );
          } else if (name === "NotFoundError" || name === "DevicesNotFoundError") {
            setError("no_microphone");
            setErrorMessage(
              "No microphone device was detected. Please connect a microphone or type your message."
            );
          } else {
            setError("recognition_error");
            setErrorMessage(
              "Unable to access the microphone. You can continue typing normally."
            );
          }
          cleanupResources();
          return;
        }
      }

      // 2. Start SpeechRecognition only after permission is granted
      try {
        const recognition = new SpeechRecognitionCtor();
        recognition.lang = language || "en-US";
        recognition.continuous = true;
        recognition.interimResults = true;

        recognition.onresult = (event: any) => {
          if (cancelledRef.current) return;
          let interim = "";
          let finals = finalTranscriptRef.current;

          for (let i = event.resultIndex; i < event.results.length; i++) {
            const result = event.results[i];
            const transcript = result[0]?.transcript || "";
            if (result.isFinal) {
              finals = finals ? `${finals} ${transcript.trim()}` : transcript.trim();
            } else {
              interim += transcript;
            }
          }
          finalTranscriptRef.current = finals;

          const combined = [baseTextRef.current, finals, interim.trim()]
            .filter(Boolean)
            .join(" ");
          onTranscriptUpdate(combined);
        };

        recognition.onerror = (event: any) => {
          const code = event?.error || "";
          if (code === "not-allowed" || code === "service-not-allowed") {
            setError("permission_denied");
            setErrorMessage(
              "Microphone permission denied. Please enable microphone access or type your message."
            );
          } else if (code === "audio-capture") {
            setError("no_microphone");
            setErrorMessage("No working microphone found.");
          } else if (code === "network") {
            setError("network");
            setErrorMessage(
              "Speech recognition network error. Please check your connection or type your message."
            );
          } else if (code !== "aborted") {
            setError("recognition_error");
            setErrorMessage(
              "Could not transcribe speech clearly. Please try again or type your message."
            );
          }
          cleanupResources();
        };

        recognition.onend = () => {
          cleanupResources();
        };

        recognitionRef.current = recognition;
        recognition.start();
        setIsListening(true);

        timerRef.current = window.setInterval(() => {
          setDurationSeconds((prev) => prev + 1);
        }, 1000);
      } catch {
        setError("recognition_error");
        setErrorMessage("Failed to start speech recognition.");
        cleanupResources();
      }
    },
    [clearError, cleanupResources, language, onTranscriptUpdate]
  );

  return {
    isSupported,
    isListening,
    durationSeconds,
    audioLevels,
    error,
    errorMessage,
    startListening,
    stopListening,
    cancelListening,
    clearError,
  };
}
