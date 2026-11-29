import { useState, useEffect, useCallback } from 'react';
import { checkHealth, checkReady } from '../api/segmentation';

export function useServerStatus() {
  const [status, setStatus] = useState('checking'); // 'checking' | 'ready' | 'offline'
  const [modelUnavailable, setModelUnavailable] = useState(false);
  const [healthData, setHealthData] = useState(null);
  const [readyData, setReadyData] = useState(null);
  const [lastCheck, setLastCheck] = useState(null);

  const verifyHealth = useCallback(async () => {
    try {
      const [healthRes, readyRes] = await Promise.all([
        checkHealth(),
        checkReady().catch(() => null),
      ]);
      setHealthData(healthRes || null);
      setReadyData(readyRes || null);

      const isHealthy = healthRes?.status === 'ok' && healthRes?.checkpoint_loaded !== false;
      const isModelDown =
        healthRes?.status === 'model_unavailable' ||
        healthRes?.checkpoint_loaded === false ||
        readyRes?.checkpoint_available === false ||
        readyRes?.status === 'degraded';

      if (isHealthy && (!readyRes || readyRes.status === 'ready')) {
        setStatus('ready');
        setModelUnavailable(false);
      } else if (isModelDown) {
        setStatus('offline');
        setModelUnavailable(true);
      } else {
        setStatus('offline');
        setModelUnavailable(false);
      }
    } catch {
      setStatus('offline');
      setModelUnavailable(false);
      setHealthData(null);
      setReadyData(null);
    } finally {
      setLastCheck(new Date());
    }
  }, []);

  useEffect(() => {
    verifyHealth();
    const interval = setInterval(verifyHealth, 30000); // Check every 30s
    return () => clearInterval(interval);
  }, [verifyHealth]);

  return {
    status,
    modelUnavailable,
    healthData,
    readyData,
    lastCheck,
    refresh: verifyHealth,
  };
}
