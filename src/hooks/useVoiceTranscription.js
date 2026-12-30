import { useCallback, useEffect, useRef, useState } from 'react';

function getSpeechRecognitionCtor() {
  if (typeof window === 'undefined') return null;
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

/**
 * Browser-native Web Speech API hook with honest capability detection, permission
 * status reporting, interim vs final transcript separation, pause/resume/stop,
 * and automatic cleanup on unmount. Never fabricates live transcription text.
 */
export function useVoiceTranscription({ languageCode = 'en-US' } = {}) {
  const [supported] = useState(() => Boolean(getSpeechRecognitionCtor()));
  const [permissionState, setPermissionState] = useState('prompt'); // prompt | granted | denied | unsupported | unknown
  const [status, setStatus] = useState('idle'); // idle | recording | paused | error
  const [finalTranscript, setFinalTranscript] = useState('');
  const [interimTranscript, setInterimTranscript] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const recognitionRef = useRef(null);
  const timerRef = useRef(null);
  const statusRef = useRef('idle');
  statusRef.current = status;

  const stopTimer = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const startTimer = useCallback(() => {
    stopTimer();
    timerRef.current = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
  }, [stopTimer]);

  // Query browser microphone permission when Permissions API supports it
  useEffect(() => {
    if (!supported) {
      setPermissionState('unsupported');
      return undefined;
    }
    let permObj = null;
    let cancelled = false;
    const handleChange = () => {
      if (!cancelled && permObj) {
        setPermissionState(permObj.state || 'unknown');
      }
    };
    if (typeof navigator !== 'undefined' && navigator.permissions?.query) {
      navigator.permissions
        .query({ name: 'microphone' })
        .then((res) => {
          if (cancelled) return;
          permObj = res;
          setPermissionState(res.state || 'prompt');
          if (typeof res.addEventListener === 'function') {
            res.addEventListener('change', handleChange);
          }
        })
        .catch(() => {
          if (!cancelled) setPermissionState('unknown');
        });
    } else {
      setPermissionState('unknown');
    }
    return () => {
      cancelled = true;
      if (permObj && typeof permObj.removeEventListener === 'function') {
        permObj.removeEventListener('change', handleChange);
      }
    };
  }, [supported]);

  const destroyRecognition = useCallback(() => {
    const instance = recognitionRef.current;
    if (instance) {
      try {
        instance.onresult = null;
        instance.onerror = null;
        instance.onend = null;
        instance.stop();
      } catch {
        // Ignore already-stopped SpeechRecognition error
      }
      recognitionRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      stopTimer();
      destroyRecognition();
    };
  }, [stopTimer, destroyRecognition]);

  const startRecording = useCallback(
    ({ resume = false } = {}) => {
      const Ctor = getSpeechRecognitionCtor();
      if (!Ctor) {
        setPermissionState('unsupported');
        setStatus('error');
        setErrorMessage(
          'Browser speech recognition (Web Speech API) is not supported here. Paste or type your transcript below.',
        );
        return false;
      }

      destroyRecognition();
      setErrorMessage('');
      setInterimTranscript('');
      if (!resume) {
        setElapsedSeconds(0);
      }

      try {
        const recognition = new Ctor();
        recognition.lang = languageCode || 'en-US';
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.maxAlternatives = 1;

        recognition.onstart = () => {
          setPermissionState('granted');
          setStatus('recording');
          startTimer();
        };

        recognition.onresult = (event) => {
          let addedFinal = '';
          let liveInterim = '';
          for (let i = event.resultIndex; i < event.results.length; i += 1) {
            const res = event.results[i];
            const piece = res?.[0]?.transcript || '';
            if (res.isFinal) {
              addedFinal += piece;
            } else {
              liveInterim += piece;
            }
          }
          if (addedFinal.trim()) {
            setFinalTranscript((prev) => {
              const trimmedPrev = prev.trim();
              const trimmedNew = addedFinal.trim();
              return trimmedPrev ? `${trimmedPrev} ${trimmedNew}` : trimmedNew;
            });
          }
          setInterimTranscript(liveInterim.trim());
        };

        recognition.onerror = (event) => {
          const code = event?.error || 'unknown';
          stopTimer();
          setInterimTranscript('');
          if (code === 'not-allowed' || code === 'service-not-allowed') {
            setPermissionState('denied');
            setStatus('error');
            setErrorMessage(
              'Microphone permission was denied. Enable microphone access in your browser settings or type/paste your transcript manually.',
            );
          } else if (code === 'audio-capture') {
            setStatus('error');
            setErrorMessage('No microphone was detected. Connect a microphone or enter your transcript manually.');
          } else if (code === 'no-speech') {
            setStatus('idle');
            setErrorMessage('No speech was detected. Try speaking closer to the microphone and retry.');
          } else if (code === 'language-not-supported') {
            setStatus('error');
            setErrorMessage(
              `Your browser speech engine does not support '${languageCode}'. Try English or type your transcript manually.`,
            );
          } else if (code === 'aborted') {
            setStatus('idle');
          } else {
            setStatus('error');
            setErrorMessage(`Speech recognition encountered an error (${code}). You can retry or edit manually.`);
          }
        };

        recognition.onend = () => {
          stopTimer();
          setInterimTranscript('');
          if (statusRef.current === 'recording') {
            setStatus('idle');
          }
        };

        recognitionRef.current = recognition;
        recognition.start();
        setStatus('recording');
        startTimer();
        return true;
      } catch (err) {
        stopTimer();
        setStatus('error');
        setErrorMessage(err?.message || 'Unable to start browser speech recognition.');
        return false;
      }
    },
    [destroyRecognition, languageCode, startTimer, stopTimer],
  );

  const pauseRecording = useCallback(() => {
    stopTimer();
    setStatus('paused');
    setInterimTranscript('');
    destroyRecognition();
  }, [destroyRecognition, stopTimer]);

  const stopRecording = useCallback(() => {
    stopTimer();
    setStatus('idle');
    setInterimTranscript('');
    destroyRecognition();
  }, [destroyRecognition, stopTimer]);

  const clearTranscript = useCallback(() => {
    setFinalTranscript('');
    setInterimTranscript('');
    setErrorMessage('');
    setElapsedSeconds(0);
  }, []);

  return {
    supported,
    permissionState,
    status,
    isRecording: status === 'recording',
    isPaused: status === 'paused',
    transcript: finalTranscript,
    interimTranscript,
    errorMessage,
    elapsedSeconds,
    setTranscript: setFinalTranscript,
    startRecording,
    pauseRecording,
    resumeRecording: () => startRecording({ resume: true }),
    stopRecording,
    clearTranscript,
    clearError: () => setErrorMessage(''),
  };
}
