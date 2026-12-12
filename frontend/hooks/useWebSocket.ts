'use client';

import { useEffect, useRef, useCallback } from 'react';
import { useStore } from '@/lib/store';
import { getSessionToken } from '@/lib/session';
import { notifyAlert } from '@/lib/realtime';
import type { WebSocketMessage, Candle, Signal } from '@/types';

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000';

export function useWebSocket(symbol: string, style: 'swing' | 'scalp' = 'swing') {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const heartbeatIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const lastPingTimeRef = useRef<number>(Date.now());

  const {
    setWsConnected,
    setWsLatency,
    addCandle,
    setSignal,
    setCurrentPrice,
    setLastUpdate,
    addToast,
  } = useStore.getState();

  const calculateLatency = useCallback(() => {
    const now = Date.now();
    const latency = now - lastPingTimeRef.current;
    lastPingTimeRef.current = now;
    return latency;
  }, []);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    try {
      const sessionToken = getSessionToken();
      const tokenQuery = sessionToken ? `&session_token=${encodeURIComponent(sessionToken)}` : '';
      const ws = new WebSocket(`${WS_URL}/ws?symbol=${symbol}${tokenQuery}`);
      wsRef.current = ws;

      ws.onopen = () => {
        if (ws !== wsRef.current) return;
        console.log('WebSocket connected');
        setWsConnected(true);
        setWsLatency(null);

        // Start heartbeat interval
        if (heartbeatIntervalRef.current) {
          clearInterval(heartbeatIntervalRef.current);
        }
        heartbeatIntervalRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            lastPingTimeRef.current = Date.now();
            ws.send(JSON.stringify({ type: 'ping' }));
          }
        }, 30000); // Send ping every 30 seconds
      };

      ws.onmessage = (event) => {
        try {
          if (ws !== wsRef.current || useStore.getState().symbol !== symbol) return;
          const message: WebSocketMessage = JSON.parse(event.data);

          switch (message.type) {
            case 'connected':
              console.log('WebSocket connection confirmed:', message.message);
              break;

            case 'pong':
              // Calculate latency based on ping time
              const latency = calculateLatency();
              setWsLatency(latency);
              break;

            case 'heartbeat':
              // Update last update time
              setLastUpdate(Date.now());
              break;

            case 'price':
              // Handle price update
              if (message.price !== undefined) {
                setCurrentPrice(message.price, message.source);
                setLastUpdate(Date.now());
              }
              break;

            case 'candle':
              // Handle candle update
              if (message.candle && message.interval) {
                const candle: Candle = message.candle;
                addCandle(message.interval, candle);
                setLastUpdate(Date.now());
              }
              break;

            case 'signal':
              // Handle signal update
              // The stream's unqualified signal is Swing. Scalp uses the styled HTTP response.
              if (message.payload && style === 'swing') {
                const signal = message.payload as Signal;
                if (signal.symbol === symbol) {
                  setSignal(signal);
                  useStore.getState().setSignalError(null);
                }
                setLastUpdate(Date.now());
              }
              break;

            case 'alert_triggered':
              notifyAlert(message.payload);
              break;

            case 'error':
              console.error('WebSocket error:', message.message);
              addToast(message.message || 'WebSocket error', 'error');
              break;

            default:
              console.warn('Unknown WebSocket message type:', message.type);
          }
        } catch (error) {
          console.error('Error parsing WebSocket message:', error);
        }
      };

      ws.onerror = (error) => {
        if (ws !== wsRef.current) return;
        // Browser WebSocket errors do not expose useful details. Keep this as a
        // debug warning and let onclose drive reconnects to avoid toast spam while
        // the backend is starting or unavailable.
        console.warn('WebSocket connection issue:', {
          type: error.type,
          timestamp: new Date().toISOString(),
          readyState: ws.readyState,
        });
        setWsConnected(false);
      };

      ws.onclose = (event) => {
        if (ws !== wsRef.current) return;
        console.log('WebSocket disconnected:', {
          code: event.code,
          reason: event.reason || 'No reason provided',
          wasClean: event.wasClean,
          timestamp: new Date().toISOString(),
        });
        setWsConnected(false);

        // Clear heartbeat interval
        if (heartbeatIntervalRef.current) {
          clearInterval(heartbeatIntervalRef.current);
          heartbeatIntervalRef.current = null;
        }

        // Attempt to reconnect after 5 seconds (only if not intentionally closed)
        if (event.code !== 1000 && event.code !== 1001) {
          if (reconnectTimeoutRef.current) {
            clearTimeout(reconnectTimeoutRef.current);
          }
          reconnectTimeoutRef.current = setTimeout(() => {
            console.log('Attempting to reconnect...');
            connect();
          }, 5000);
        }
      };
    } catch (error) {
      console.error('Error creating WebSocket connection:', error);
      setWsConnected(false);
    }
  }, [
    symbol,
    style,
    setWsConnected,
    setWsLatency,
    addCandle,
    setCurrentPrice,
    setSignal,
    setLastUpdate,
    addToast,
    calculateLatency,
  ]);

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }

    if (heartbeatIntervalRef.current) {
      clearInterval(heartbeatIntervalRef.current);
      heartbeatIntervalRef.current = null;
    }

    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    setWsConnected(false);
  }, [setWsConnected]);

  // Connect when symbol changes
  useEffect(() => {
    const reconnect = () => {
      disconnect();
      connect();
    };
    reconnect();
    window.addEventListener('session-changed', reconnect);

    return () => {
      window.removeEventListener('session-changed', reconnect);
      disconnect();
    };
  }, [symbol, connect, disconnect]);

  return {
    connected: useStore((state) => state.wsConnected),
    latency: useStore((state) => state.wsLatency),
  };
}
